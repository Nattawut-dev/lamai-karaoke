"""เครื่องแยกเสียงแบบ "วิเคราะห์ล่วงหน้า"

ตัดเพลงเป็นช่วงละ CHUNK_SEC วินาที แล้วแยกทีละช่วง (เร็วกว่าเวลาเล่นจริงหลายเท่า)
หน้าเว็บเริ่มเล่นได้ตั้งแต่ช่วงแรกเสร็จ ช่วงถัดไปจะเสร็จก่อนถึงเวลาเล่น

แยก 3 ขั้น ได้ 7 ส่วน (ทุกช่องรวมกันยังเท่าเพลงเดิม):
  1. Mel-RoFormer (Kim) แยกเสียงร้องทั้งหมดออกจากดนตรี (สะอาดกว่า Demucs มาก)
  2. Mel-RoFormer Karaoke (becruily) แบ่งเสียงร้องเป็น นักร้องหลัก / คอรัส-เสียงประสาน
  3. htdemucs_6s แยก "ดนตรีที่เหลือ" -> กลอง เบส กีตาร์ เปียโน อื่น ๆ
     เศษเสียงร้องที่ 6s ยังเจอในดนตรี รวมเข้าช่องนักร้องหลัก (ปิดช่องนี้แล้วไม่เหลือเงาเสียงร้อง)

ความเร็ว: ให้ RoFormer ทำงานรอบเดียวต่อช่วง (ขนาดหน้าต่างของโมเดล = 13 วิ เท่าช่วงที่ป้อน) + autocast
ได้ ~1.7 เท่าของเวลาจริงบน M5 (ถ้าใช้ค่าเริ่มต้นของ audio-separator จะช้ากว่าเวลาจริง)

รอยต่อระหว่างช่วง:
  - ปิดการสุ่มเลื่อนเวลา (shifts=0) ผลแยกของช่วงติดกันจึงสอดคล้องกัน
  - แต่ละช่วงได้บริบทเพิ่มก่อน/หลัง XFADE_SEC + CTX_SEC
  - เฟดข้ามกัน XFADE_SEC ตรงรอยต่อ ทำได้ทั้งตอนแยกตามลำดับ และตอนผู้ใช้กระโดดข้ามแล้วแยกย้อนหลัง
"""
from __future__ import annotations

import contextlib
import json
import logging
import os
import re
import sys
import tempfile
import types
import threading
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
os.environ.setdefault("TQDM_DISABLE", "1")  # audio-separator พิมพ์ progress bar ทุกช่วง

SR = 44100
CHUNK_SEC = 10
XFADE_SEC = 1.0  # ความยาวเฟดตรงรอยต่อ
CTX_SEC = 0.5    # บริบทเพิ่มนอกช่วงเฟด (ช่วงละ 10 + 2×1.5 = 13 วิ = 2 segment ของโมเดลพอดี)
MODEL_DIR = Path(__file__).resolve().parent.parent / "models"
STEM_MODEL = "htdemucs_6s"  # แยกดนตรีที่เหลือเป็น กลอง เบส กีตาร์ เปียโน อื่น ๆ (ทุกโปรไฟล์ใช้ตัวนี้)
# โมเดลที่ผู้ใช้เลือกได้: เปลี่ยนแค่ขั้นแยกเสียงร้อง ("vocal") และขั้นแยกคอรัส ("chorus", "" = ไม่แยก)
# โมเดลที่ลงท้าย .ckpt โหลดผ่าน audio-separator นอกนั้นเป็นของ Demucs
PROFILES = {
    "roformer_chorus": {
        "name": "RoFormer + แยกคอรัส", "speed": 1.5,
        "desc": "เสียงร้องสะอาดที่สุด และแยกคอรัสเป็นอีกช่อง (คาราโอเกะยังมีเสียงประสาน)",
        "vocal": "vocals_mel_band_roformer.ckpt", "chorus": "mel_band_roformer_karaoke_becruily.ckpt",
    },
    "roformer": {
        "name": "RoFormer", "speed": 2.7,
        "desc": "เสียงร้องสะอาดเท่ากัน ไม่แยกคอรัส (เสียงประสานอยู่ในช่องเสียงร้อง) เร็วที่สุด",
        "vocal": "vocals_mel_band_roformer.ckpt", "chorus": "",
    },
    "demucs": {
        "name": "Demucs (โมเดลเดิม)", "speed": 2.0,
        "desc": "ชุดเดิมก่อนอัปเกรด เสียงร้องมีเสียงดนตรีติดมาบ้าง ไม่แยกคอรัส เก็บไว้ฟังเทียบ",
        "vocal": "htdemucs_ft", "chorus": "",
    },
}
DEFAULT_PROFILE = os.environ.get("KARAOKE_PROFILE", "roformer_chorus")

# ฟังเสียงร้องที่แยกแล้วด้วย Whisper เพื่อจับเวลาเนื้อเพลงทีละบรรทัด (ทำตอนว่างเท่านั้น ไม่แย่งเวลาแยกเสียง)
WHISPER_MODEL = os.environ.get("KARAOKE_WHISPER", "mlx-community/whisper-large-v3-turbo")  # "" = ปิด
TX_WIN, TX_HOP = 30.0, 27.0  # ฟังทีละ 30 วิ (เท่าหน้าต่างของ Whisper) ซ้อนกัน 3 วิ (แยกเสียงเพลงใหม่แทรกได้ระหว่างช่วง)
TX_SR = 16000
IDLE_UNLOAD = float(os.environ.get("KARAOKE_IDLE_UNLOAD", "600"))  # ไม่มีงานนานเท่านี้ (วิ) ปลดโมเดลคืนหน่วยความจำ, 0 = ไม่ปลด


# คำที่เจอบ่อยมากในเนื้อเพลงแต่ละภาษา ใช้บอกว่าเพลงตัวอักษรละตินเป็นเยอรมันหรืออังกฤษ
_DE_WORDS = set("""ich du er sie es wir ihr und oder nicht nein ja ist bin bist sind war mein dein meine deine mich dich
mir dir uns euch der die das den dem des ein eine einen einem wie was wo wenn dann noch nur auch mit von für auf aus bei
nach zu im am um so hab habe hast hat haben kein keine alles immer wieder heute nacht liebe herz""".split())
_EN_WORDS = set("""i you he she it we they and or not no yes is am are was my your me him her us them the a an how what
where when then just only also with from for on out at to in so have has had all always again tonight love heart
baby don't can't i'm you're it's this that""".split())


def pipeline_of(profile: str) -> str:
    """ชื่อวิธีแยกที่บันทึกไว้กับเพลง ถ้าไม่ตรงกับโมเดลที่เลือกอยู่ เพลงจะถูกแยกใหม่ตอนเปิด"""
    p = PROFILES[profile]
    return f"v3:{p['vocal']}+{p['chorus'] or '-'}+{STEM_MODEL}:x{XFADE_SEC}"


def profile_of(pipeline: str | None) -> str | None:
    return next((k for k in PROFILES if pipeline_of(k) == pipeline), None)

# "vocals" = นักร้องหลัก (คงชื่อเดิมไว้ ค่ามิกเซอร์ที่ผู้ใช้ตั้งไว้จะได้ใช้ต่อได้), "chorus" = คอรัส/เสียงประสาน
STEMS = ["vocals", "chorus", "drums", "bass", "guitar", "piano", "other"]
ROFORMER_SEGMENT = int((CHUNK_SEC + 2 * (XFADE_SEC + CTX_SEC)) * SR / 441) + 1  # หน้าต่างโมเดล = ช่วงที่ป้อน


@dataclass
class Song:
    vid: str
    dir: Path
    stage: str = "queued"  # queued | downloading | separating | done | error
    error: str = ""
    duration: float = 0.0
    n_chunks: int = 0
    done: set[int] = field(default_factory=set)
    want: int = 0  # ช่วงที่ผู้ใช้กำลังจะฟัง
    wav: object = None  # numpy (2, T) เสียงต้นฉบับ
    ref_mean: float = 0.0
    ref_std: float = 1.0
    # ผลแยกส่วนเกินของแต่ละช่วง ไว้เฟดกับช่วงข้างเคียง (stems, 2, xf)
    tail_after: dict[int, np.ndarray] = field(default_factory=dict)   # [e, e+xf] ของช่วง i
    head_before: dict[int, np.ndarray] = field(default_factory=dict)  # [s-xf, s] ของช่วง i
    last_touch: float = field(default_factory=time.time)
    pipelines: set[str] = field(default_factory=set)  # วิธีที่ใช้แยกช่วงต่าง ๆ ของเพลงนี้ (เปลี่ยนโมเดลกลางเพลงได้)

    def chunk_path(self, i: int, stem: str) -> Path:
        return self.dir / "chunks" / f"{i:03d}_{stem}.flac"


@dataclass
class Transcribe:
    """งานฟังเสียงร้องของเพลงหนึ่ง เก็บผลเป็นคำ + เวลา ใน transcript.json"""
    vid: str
    dir: Path
    n_chunks: int
    state: str = "queued"  # queued | running | done | error
    error: str = ""
    audio: object = None   # numpy mono 16 kHz
    pos: float = 0.0       # ฟังถึงวินาทีที่เท่าไรแล้ว
    lang: str | None = None
    words: list = field(default_factory=list)

    @property
    def progress(self) -> float:
        if self.state == "done":
            return 1.0
        if self.audio is None:
            return 0.0
        return min(1.0, self.pos / max(1.0, len(self.audio) / TX_SR))


class Engine:
    def __init__(self, profile: str | None = None) -> None:
        self.songs: dict[str, Song] = {}
        self.cv = threading.Condition()
        self.active: str | None = None
        self.profile = ""       # โปรไฟล์ที่โหลดโมเดลไว้แล้ว
        # โปรไฟล์ที่ผู้ใช้เลือก
        self.target = next(k for k in (profile, DEFAULT_PROFILE, "roformer_chorus") if k in PROFILES)
        self.loaded: dict[str, object] = {}  # ชื่อไฟล์โมเดล -> โมเดลที่โหลดแล้ว
        self.stem_model = None
        self.device = "cpu"
        self.model_error = ""
        self.stats: list[float] = []  # วินาทีที่ใช้ต่อช่วง
        self.on_finish = None  # callback(song) เมื่อแยกครบทั้งเพลง
        self.tx: dict[str, Transcribe] = {}  # งานฟังเสียงร้อง
        self.sleeping = False   # ปลดโมเดลแยกเสียงออกแล้วเพราะว่างนาน (โหลดกลับเองเมื่อมีงาน)
        self.last_work = time.time()
        threading.Thread(target=self._worker, daemon=True, name="separator").start()

    # ------------------------------------------------------------ model

    @property
    def pipeline(self) -> str:
        """วิธีแยกของโมเดลที่ผู้ใช้เลือก (ใช้กับเพลงที่เปิดต่อจากนี้)"""
        return pipeline_of(self.target)

    @property
    def loading(self) -> bool:
        return self.profile != self.target and not self.model_error and not self.sleeping

    def set_profile(self, key: str) -> None:
        if key not in PROFILES:
            raise KeyError(key)
        with self.cv:
            self.target = key
            if self.sleeping:
                self.profile = key  # ยังไม่ต้องโหลด ตื่นมาแล้วค่อยโหลดโมเดลชุดนี้
            self.model_error = ""
            self.cv.notify_all()

    def _setup(self) -> None:
        import torch

        # torchaudio เลิกออกรุ่นใหม่แล้ว (ใช้กับ torch 2.13+ ไม่ได้) แต่ openunmix ที่ demucs ใช้ import ไว้เฉย ๆ
        # ส่วนที่เราเรียก (wiener filter) ไม่ได้ใช้ torchaudio จึงใส่โมดูลว่างแทน
        try:
            import torchaudio  # noqa: F401
        except Exception:  # noqa: BLE001
            sys.modules["torchaudio"] = types.ModuleType("torchaudio")
        from demucs.pretrained import get_model

        self.device = "mps" if torch.backends.mps.is_available() else "cpu"
        self.stem_model = get_model(STEM_MODEL)
        self.stem_model.eval()

    def _load(self, name: str):
        if name in self.loaded:
            return self.loaded[name]
        if name.endswith(".ckpt"):
            from audio_separator.separator import Separator

            MODEL_DIR.mkdir(exist_ok=True)
            sep = Separator(log_level=logging.WARNING, model_file_dir=str(MODEL_DIR), output_dir=tempfile.gettempdir(),
                            use_autocast=self.device != "cpu",
                            mdxc_params={"segment_size": ROFORMER_SEGMENT, "override_model_segment_size": True,
                                         "batch_size": 1, "overlap": 1, "pitch_shift": 0})
            sep.load_model(model_filename=name)  # ดาวน์โหลดเองครั้งแรกถ้ายังไม่มี
            model = sep.model_instance
        else:
            from demucs.pretrained import get_model

            model = get_model(name)
            model.eval()
        self.loaded[name] = model
        return model

    def _free_gpu_cache(self) -> None:
        """PyTorch เก็บหน่วยความจำ GPU ที่ใช้แยกเสียงไว้ใช้ซ้ำ (~4 GB) แต่ไม่คืนเอง: คืนหลังแยกเสร็จแต่ละช่วง
        ทดสอบแล้วไม่ทำให้ช้าลง"""
        if self.device == "mps":
            import torch

            torch.mps.empty_cache()

    def _sleep(self) -> None:
        """ว่างนาน: ปลดโมเดลแยกเสียงคืนหน่วยความจำ (เหลือแค่ htdemucs_6s ตัวเล็ก) มีงานใหม่จะโหลดกลับเอง"""
        import gc

        self.loaded.clear()
        self.sleeping = True
        gc.collect()
        self._free_gpu_cache()
        print("[engine] ว่างนาน ปลดโมเดลคืนหน่วยความจำแล้ว", flush=True)

    def _switch(self, key: str) -> None:
        """โหลดโมเดลของโปรไฟล์ที่เลือก ปล่อยโมเดลที่ไม่ใช้แล้วคืนหน่วยความจำ GPU"""
        p = PROFILES[key]
        need = [n for n in (p["vocal"], p["chorus"]) if n]
        for n in list(self.loaded):
            if n not in need:
                del self.loaded[n]
        if self.device == "mps":
            import torch

            torch.mps.empty_cache()
        for n in need:
            self._load(n)
        self.profile = key
        self.stats = []  # ความเร็วของโมเดลเดิมใช้กับโมเดลใหม่ไม่ได้
        import gc

        gc.collect()  # สำเนาน้ำหนักโมเดลบน CPU ที่ใช้ตอนโหลด (~1 GB)
        self._free_gpu_cache()

    @staticmethod
    def _sources(model) -> list[str]:
        return list(model.sources)

    def _autocast(self):
        import torch

        return torch.autocast(self.device) if self.device != "cpu" else contextlib.nullcontext()

    def _primary(self, sep, x: np.ndarray, mean: float, std: float) -> np.ndarray:
        """แยกเอาส่วนหลักของโมเดล (เสียงร้อง / นักร้องหลัก) ขนาดเท่าอินพุต"""
        if not hasattr(sep, "demix"):  # Demucs: ต้อง normalize ด้วยค่าของทั้งเพลง
            import torch

            # Demucs ใช้ autocast ไม่ได้ (ช่วงสุดท้ายที่สั้นกว่าปกติจะพังตอนเติมขอบ) ให้รันแบบ float32 เหมือนขั้นแยกดนตรี
            with torch.autocast(self.device, enabled=False) if self.device != "cpu" else contextlib.nullcontext():
                r = self._run(sep, (torch.from_numpy(x) - mean) / std).cpu().numpy() * std
            return r[list(sep.sources).index("vocals")].astype(np.float32)
        out = sep.demix(x)
        y = out[sep.primary_stem_name] if isinstance(out, dict) else out
        y = np.asarray(y, dtype=np.float32)
        if y.shape[1] != x.shape[1]:
            y = y[:, : x.shape[1]] if y.shape[1] > x.shape[1] else np.pad(y, ((0, 0), (0, x.shape[1] - y.shape[1])))
        return y

    # ------------------------------------------------------------ songs

    def get(self, vid: str) -> Song | None:
        return self.songs.get(vid)

    def ready_list(self, song: Song) -> list[int]:
        with self.cv:
            return sorted(song.done)

    def register(self, song: Song) -> None:
        with self.cv:
            self.songs[song.vid] = song
            self.active = song.vid
            self.cv.notify_all()

    def touch(self, vid: str, want_chunk: int | None = None) -> None:
        with self.cv:
            s = self.songs.get(vid)
            if not s:
                return
            self.active = vid
            s.last_touch = time.time()
            if want_chunk is not None:
                s.want = max(0, min(want_chunk, max(0, s.n_chunks - 1)))
            self.cv.notify_all()

    def attach_audio(self, song: Song, wav_path: Path) -> None:
        """โหลดไฟล์ wav (44.1kHz สเตอริโอ) เตรียมแยก"""
        import torch

        data, sr = sf.read(str(wav_path), dtype="float32", always_2d=True)
        if sr != SR:
            raise RuntimeError(f"sample rate {sr} ไม่ใช่ {SR}")
        if data.shape[1] == 1:
            data = np.repeat(data, 2, axis=1)
        wav = np.ascontiguousarray(data[:, :2].T)
        ref = wav.mean(0)
        song.ref_mean = float(ref.mean())
        song.ref_std = float(ref.std()) or 1.0
        song.duration = wav.shape[1] / SR
        song.n_chunks = int(np.ceil(wav.shape[1] / (CHUNK_SEC * SR)))
        chunks = song.dir / "chunks"
        chunks.mkdir(exist_ok=True)
        # ช่วงที่แยกค้างไว้จากรอบก่อน ใช้ต่อได้เฉพาะถ้าแยกด้วยโมเดลที่เลือกอยู่
        mark = chunks / "pipeline.txt"
        old = mark.read_text().strip() if mark.exists() else ""
        if old != self.pipeline:
            for f in chunks.glob("*.flac"):
                f.unlink(missing_ok=True)
            mark.unlink(missing_ok=True)
        else:
            song.pipelines.add(old)
        done = {i for i in range(song.n_chunks)
                if all(song.chunk_path(i, st).exists() for st in STEMS)}
        with self.cv:
            song.done = done
            song.wav = wav
            song.stage = "separating" if len(done) < song.n_chunks else "done"
            if song.stage == "done":
                self._finish(song)
            self.cv.notify_all()

    # ------------------------------------------------------------ worker

    def _pick(self) -> tuple[Song, int] | None:
        order = []
        if self.active in self.songs:
            order.append(self.songs[self.active])
        order += sorted((s for s in self.songs.values() if s.vid != self.active),
                        key=lambda s: -s.last_touch)
        for s in order:
            if s.stage != "separating" or s.wav is None:
                continue
            for i in list(range(s.want, s.n_chunks)) + list(range(0, s.want)):
                if i not in s.done:
                    return s, i
        return None

    def _worker(self) -> None:
        try:
            self._setup()
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self.model_error = f"โหลดโมเดลไม่สำเร็จ: {e}"
            return
        while True:
            job = None
            with self.cv:
                task = None
                while task is None:
                    if self.loading:
                        break
                    task = self._pick() if self.profile else None
                    if task is None:
                        job = self._pick_tx()
                        if job:
                            break
                        if IDLE_UNLOAD and not self.sleeping and self.loaded and time.time() - self.last_work > IDLE_UNLOAD:
                            self._sleep()
                        self.cv.wait(timeout=5)
            if task is not None and self.sleeping:  # มีเพลงให้แยกแล้ว: โหลดโมเดลกลับมา (ไม่กี่วินาที)
                try:
                    self._switch(self.target)
                    self.sleeping = False
                except Exception as e:  # noqa: BLE001
                    traceback.print_exc()
                    self.model_error = f"โหลดโมเดลไม่สำเร็จ: {e}"
                    continue
            if task is None and not self.loading and job:  # ว่าง: ฟังเสียงร้องต่ออีกหนึ่งช่วง
                self._tx_step(job)
                continue
            if task is None:  # ผู้ใช้เลือกโมเดลใหม่: โหลดก่อนแยกช่วงถัดไป
                key = self.target
                try:
                    self._switch(key)
                except Exception as e:  # noqa: BLE001
                    traceback.print_exc()
                    with self.cv:
                        self.profile = ""  # โมเดลชุดเดิมอาจถูกปล่อยไปแล้ว รอผู้ใช้เลือกใหม่
                        if self.target == key:
                            self.model_error = f"โหลดโมเดล {PROFILES[key]['name']} ไม่สำเร็จ: {e}"
                continue
            song, i = task
            try:
                t0 = time.time()
                self._separate_chunk(song, i)
                self.stats = (self.stats + [time.time() - t0])[-20:]
                self.last_work = time.time()
                self._free_gpu_cache()
            except Exception as e:  # noqa: BLE001
                traceback.print_exc()
                with self.cv:
                    song.stage, song.error = "error", f"แยกเสียงช่วงที่ {i + 1} ไม่สำเร็จ: {e}"
                continue
            with self.cv:
                song.done.add(i)
                if len(song.done) >= song.n_chunks:
                    self._finish(song)
                self.cv.notify_all()

    def _run(self, model, x):
        import torch
        from demucs.apply import apply_model

        with torch.no_grad():
            return apply_model(model, x[None], device=self.device, shifts=0,
                               split=True, overlap=0.25, progress=False)[0]

    def _separate(self, x: np.ndarray, mean: float, std: float) -> np.ndarray:
        """x: (2, T) เสียงต้นฉบับ -> (7, 2, T) ตามลำดับ STEMS"""
        import torch

        p = PROFILES[self.profile]
        out = np.zeros((len(STEMS), *x.shape), dtype=np.float32)
        with self._autocast():
            v = self._primary(self.loaded[p["vocal"]], x, mean, std)                            # เสียงร้องทั้งหมด
            lead = self._primary(self.loaded[p["chorus"]], v, mean, std) if p["chorus"] else v  # นักร้องหลัก
        # Demucs ต้องการเสียงที่ normalize ด้วยค่าของทั้งเพลง
        rest = (torch.from_numpy(x - v) - mean) / std
        r = self._run(self.stem_model, rest).cpu().numpy() * std
        src = self._sources(self.stem_model)
        for k, stem in enumerate(STEMS):
            if stem in src:
                out[k] = r[src.index(stem)]
        out[STEMS.index("vocals")] += lead       # นักร้องหลัก + เศษเสียงร้องที่ 6s ยังเจอในดนตรี
        out[STEMS.index("chorus")] = v - lead    # คอรัส/เสียงประสาน
        return out

    def _separate_chunk(self, song: Song, i: int) -> None:
        total = song.wav.shape[1]
        c, ctx, xf = CHUNK_SEC * SR, int(CTX_SEC * SR), int(XFADE_SEC * SR)
        s, e = i * c, min((i + 1) * c, total)
        # ป้อนเกินช่วงไปข้างละ (เฟด + บริบท) เพื่อให้มีผลแยกของบริเวณรอยต่อทั้งสองฝั่ง
        a, b = max(0, s - xf - ctx), min(total, e + xf + ctx)
        pl = pipeline_of(self.profile)
        if pl not in song.pipelines:
            song.pipelines.add(pl)
            self._mark(song)
        out = self._separate(song.wav[:, a:b], song.ref_mean, song.ref_std)  # (stems, 2, T)

        body = out[:, :, s - a: e - a].copy()
        n_body = body.shape[2]

        with self.cv:
            # หัว: เฟดจากผลของช่วงก่อนหน้า (ส่วนเกินหลังจบช่วง i-1) มาเป็นของเรา
            prev = song.tail_after.pop(i - 1, None)
            # ท้าย: ถ้าช่วงถัดไปแยกไปก่อนแล้ว (ผู้ใช้กระโดดข้าม) เฟดจากของเราไปหาผลของช่วงนั้น
            nxt = song.head_before.pop(i + 1, None)
            if (i + 1) not in song.done and e + xf <= total:
                song.tail_after[i] = out[:, :, e - a: e - a + xf].copy()
            if (i - 1) not in song.done and s - xf >= 0:
                song.head_before[i] = out[:, :, s - xf - a: s - a].copy()

        if prev is not None:
            n = min(prev.shape[2], n_body)
            ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
            body[:, :, :n] = prev[:, :, :n] * (1 - ramp) + body[:, :, :n] * ramp
        if nxt is not None:
            n = min(nxt.shape[2], n_body)
            ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
            body[:, :, -n:] = body[:, :, -n:] * (1 - ramp) + nxt[:, :, -n:] * ramp

        for k, stem in enumerate(STEMS):
            path = song.chunk_path(i, stem)
            tmp = path.with_name(path.stem + ".tmp.flac")
            sf.write(str(tmp), np.clip(body[k].T, -1, 1), SR, subtype="PCM_16", format="FLAC")
            tmp.replace(path)

    @staticmethod
    def _mark(song: Song) -> str:
        """บันทึกว่าช่วงเสียงของเพลงนี้แยกด้วยวิธีไหน เปลี่ยนโมเดลกลางเพลง = "mixed" (เปิดครั้งหน้าจะแยกใหม่ทั้งเพลง)"""
        pl = next(iter(song.pipelines)) if len(song.pipelines) == 1 else "mixed"
        with contextlib.suppress(OSError):
            (song.dir / "chunks" / "pipeline.txt").write_text(pl)
        return pl

    def _finish(self, song: Song) -> None:
        song.stage = "done"
        song.wav = None
        song.tail_after.clear()
        song.head_before.clear()
        (song.dir / "source.wav").unlink(missing_ok=True)
        meta_f = song.dir / "meta.json"
        if meta_f.exists():
            meta = json.loads(meta_f.read_text("utf-8"))
            # เปลี่ยนโมเดลกลางเพลง = ได้ผลสองแบบปนกัน บันทึกเป็น "mixed" ให้แยกใหม่ทั้งเพลงตอนเปิดครั้งหน้า
            meta.update(complete=True, n_chunks=song.n_chunks, duration=song.duration,
                        chunk_sec=CHUNK_SEC, pipeline=self._mark(song))
            meta_f.write_text(json.dumps(meta, ensure_ascii=False, indent=2), "utf-8")
        self.want_transcript(song.vid, song.dir, song.n_chunks)
        if self.on_finish:
            self.on_finish(song)

    # ------------------------------------------------------------ transcribe (Whisper)

    def want_transcript(self, vid: str, d: Path, n_chunks: int) -> Transcribe | None:
        """ขอให้ฟังเสียงร้องของเพลงที่แยกครบแล้ว (ถ้ายังไม่เคยฟัง)"""
        if not WHISPER_MODEL or not n_chunks:
            return None
        with self.cv:
            job = self.tx.get(vid)
            if job and job.state != "error":
                return job
            if (d / "transcript.json").exists():
                job = Transcribe(vid, d, n_chunks, state="done")
            else:
                job = Transcribe(vid, d, n_chunks, lang=self._guess_lang(d))
            self.tx[vid] = job
            self.cv.notify_all()
            return job

    @staticmethod
    def _guess_lang(d: Path) -> str | None:
        """ภาษาของเพลงจากเนื้อเพลง (หรือชื่อเพลง) ให้ Whisper ไม่ต้องเดาเอง
        (เดาเองจากช่วงต้น MV ที่ไม่มีคนร้องมักได้ภาษาผิด แล้วฟังเป็นภาษาอื่นทั้งเพลง)"""
        text = ""
        for name, key in (("lyrics.json", "lrc"), ("meta.json", "title")):
            try:
                text = json.loads((d / name).read_text("utf-8")).get(key) or ""
            except Exception:  # noqa: BLE001
                continue
            if text:
                break
        letters = [c for c in text if c.isalpha()]
        if not letters:
            return None
        thai = sum("\u0e00" <= c <= "\u0e7f" for c in letters) / len(letters)
        if thai > 0.3:
            return "th"
        if sum(c.isascii() or c in "äöüßÄÖÜ" for c in letters) / len(letters) <= 0.8:
            return None
        # ตัวอักษรละตินเหมือนกัน: แยกเยอรมัน/อังกฤษจากคำพื้นฐานที่เจอบ่อย (และ ä ö ü ß)
        words = re.findall(r"[a-zäöüß]+", text.lower())
        de = sum(w in _DE_WORDS for w in words) + 2 * sum(c in "äöüß" for c in text.lower())
        en = sum(w in _EN_WORDS for w in words)
        return "de" if de > en else "en"

    def _pick_tx(self) -> Transcribe | None:
        jobs = [j for j in self.tx.values() if j.state in ("queued", "running")]
        if not jobs:
            return None
        # เพลงที่กำลังเปิดอยู่ก่อน แล้วค่อยเพลงที่เพิ่งเปิด
        order = {self.active: 2}
        return max(jobs, key=lambda j: (order.get(j.vid, 0),
                                        self.songs[j.vid].last_touch if j.vid in self.songs else 0))

    def _tx_step(self, job: Transcribe) -> None:
        try:
            if job.audio is None:
                job.audio = self._tx_audio(job)
                job.state = "running"
            a, n = job.pos, len(job.audio) / TX_SR
            b = min(n, a + TX_WIN)
            x = job.audio[int(a * TX_SR): int(b * TX_SR)]
            # ช่วงที่ไม่มีเสียงร้องข้ามไปเลย (เร็วขึ้น และ Whisper ไม่มโนคำขึ้นมาเอง)
            if len(x) and float(np.sqrt(np.mean(x ** 2))) > 0.004:
                import mlx_whisper

                r = mlx_whisper.transcribe(x, path_or_hf_repo=WHISPER_MODEL, language=job.lang, word_timestamps=True,
                                           condition_on_previous_text=False, verbose=None)
                job.lang = job.lang or r.get("language")
                import mlx.core as mx

                mx.clear_cache()  # MLX เก็บแคชไว้ ~1 GB ต่อช่วง
                lo = a + (1.5 if a > 0 else 0)          # ครึ่งหนึ่งของช่วงที่ซ้อนกัน เป็นของช่วงก่อนหน้า
                hi = b - (1.5 if b < n else -1)
                for seg in r.get("segments", []):
                    for w in seg.get("words", []):
                        st = a + w["start"]
                        if lo <= st < hi and w["word"].strip():
                            job.words.append({"w": w["word"].strip(), "s": round(st, 2), "e": round(a + w["end"], 2)})
            job.pos = b if b >= n else a + TX_HOP
            if b >= n:
                out = {"model": WHISPER_MODEL, "lang": job.lang, "words": job.words}
                tmp = job.dir / "transcript.tmp.json"
                tmp.write_text(json.dumps(out, ensure_ascii=False), "utf-8")
                tmp.replace(job.dir / "transcript.json")
                job.state, job.audio = "done", None
            self.last_work = time.time()
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            job.state, job.error, job.audio = "error", str(e)[-300:], None
        if job.state in ("done", "error") and not any(j.state in ("queued", "running") for j in self.tx.values()):
            self._unload_whisper()

    @staticmethod
    def _unload_whisper() -> None:
        """ไม่มีเพลงรอฟังแล้ว: ปลดโมเดล Whisper (~1.6 GB) โหลดใหม่ครั้งหน้าใช้ไม่กี่วินาที"""
        try:
            import gc

            import mlx.core as mx
            from mlx_whisper.transcribe import ModelHolder

            if ModelHolder.model is not None:
                ModelHolder.model = None
                ModelHolder.model_path = None
                gc.collect()
                mx.clear_cache()
        except Exception:  # noqa: BLE001
            pass

    @staticmethod
    def _tx_audio(job: Transcribe) -> np.ndarray:
        """เสียงร้องทั้งเพลง (นักร้องหลัก + คอรัส) โมโน 16 kHz จากช่วงที่แยกไว้"""
        from scipy.signal import resample_poly

        parts = []
        for i in range(job.n_chunks):
            x = 0
            for st in ("vocals", "chorus"):
                f = job.dir / "chunks" / f"{i:03d}_{st}.flac"
                if f.exists():
                    x = x + sf.read(str(f), dtype="float32", always_2d=True)[0].mean(axis=1)
            parts.append(np.asarray(x, dtype=np.float32))
        y = np.concatenate(parts) if parts else np.zeros(0, np.float32)
        return resample_poly(y, 160, 441).astype(np.float32)

    # ------------------------------------------------------------ info

    def speed(self) -> float | None:
        """เร็วกว่าเวลาจริงกี่เท่า"""
        if not self.stats:
            return None
        return CHUNK_SEC / (sum(self.stats) / len(self.stats))
