"""Lamai Karaoke: เซิร์ฟเวอร์บน Mac

ค้นหาเพลงจาก YouTube -> ดึงเสียง -> แยกเป็น 6 ส่วนล่วงหน้าทีละช่วง -> หน้าเว็บเล่นและผสมเสียงเอง
"""
from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Literal

from ipaddress import ip_address, ip_network

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .engine import CHUNK_SEC, PROFILES, SR, STEMS, Engine, Song, pipeline_of, profile_of

ROOT = Path(__file__).resolve().parent.parent
LIBRARY = ROOT / "library"
STATIC = ROOT / "static"
LIBRARY.mkdir(exist_ok=True)
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"

app = FastAPI(title="Lamai Karaoke")
try:  # โมเดลที่ผู้ใช้เลือกไว้ครั้งก่อน (ไม่เคยเลือก = KARAOKE_PROFILE หรือ RoFormer + แยกคอรัส)
    _saved_model = json.loads((LIBRARY / "settings.json").read_text("utf-8")).get("model")
except Exception:  # noqa: BLE001
    _saved_model = None
engine = Engine(_saved_model)

# เปิดรับทุก interface (เพื่อใช้จากมือถือผ่าน Tailscale) แต่ตอบเฉพาะ:
#   - เครื่องนี้เอง (loopback)
#   - การเชื่อมต่อที่เข้ามาทาง IP Tailscale ของเครื่องนี้ จากอุปกรณ์ที่มี IP ใน tailnet
#     (เช็กทั้งสองฝั่ง: ช่วง 100.64.0.0/10 อย่างเดียวไม่พอ เพราะ Wi-Fi โรงแรม/ผู้ให้บริการบางที่ก็แจก IP ช่วงนี้)
#   - Wi-Fi บ้าน ถ้าเลือกรีโมตแบบ Wi-Fi ในหน้า QR (หรือตั้ง KARAOKE_ALLOW_LAN=1 ให้เปิดตลอด)
LOOPBACK = [ip_network("127.0.0.0/8"), ip_network("::1/128")]
TAILNET = [ip_network("100.64.0.0/10"), ip_network("fd7a:115c:a1e0::/48")]
LAN = [ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fe80::/10")]
LAN_FORCED = os.environ.get("KARAOKE_ALLOW_LAN") == "1"
try:
    _lan_saved = json.loads((LIBRARY / "settings.json").read_text("utf-8")).get("remote") == "wifi"
except Exception:  # noqa: BLE001
    _lan_saved = False
remote_state = {"lan": LAN_FORCED or _lan_saved}  # เปลี่ยนได้จาก PUT /api/settings {remote}
TS_BIN = shutil.which("tailscale") or "/Applications/Tailscale.app/Contents/MacOS/Tailscale"
_ts_cache: dict = {"ips": frozenset(), "at": 0.0}


def tailscale_ips() -> frozenset:
    """IP Tailscale ของเครื่องนี้ (เก็บไว้ 60 วิ)"""
    if time.time() - _ts_cache["at"] < (60 if _ts_cache["ips"] else 5):  # ยังไม่เจอ: ลองใหม่เร็ว ๆ เผื่อเพิ่งเปิด Tailscale
        return _ts_cache["ips"]
    ips = set()
    try:
        # TAILSCALE_BE_CLI: ตัวแอป Tailscale จาก App Store จะทำตัวเป็นคำสั่งเฉพาะตอนรันจาก Terminal
        # ถ้าโปรแกรมเปิดจาก Dock (ไม่มีตัวแปร Terminal) มันจะพยายามเปิดหน้าต่างแอปแทนและไม่คืน IP
        out = subprocess.run([TS_BIN, "ip"], capture_output=True, text=True, timeout=3,
                             env={**os.environ, "TAILSCALE_BE_CLI": "1"}).stdout
        for line in out.split():
            try:
                ips.add(ip_address(line.strip()))
            except ValueError:
                pass
    except Exception:  # noqa: BLE001  (ไม่มี Tailscale / ปิดอยู่)
        pass
    _ts_cache.update(ips=frozenset(ips), at=time.time())
    return _ts_cache["ips"]


def in_nets(ip, nets) -> bool:
    return any(ip in n for n in nets)


async def is_trusted(scope) -> bool:
    try:
        client = ip_address(scope["client"][0] if scope.get("client") else "")
        server = scope.get("server")
        local = ip_address(server[0]) if server else None
    except ValueError:
        return False
    if in_nets(client, LOOPBACK):
        return True
    if remote_state["lan"] and in_nets(client, LAN):
        return True
    if local is not None and in_nets(client, TAILNET):
        return local in await asyncio.to_thread(tailscale_ips)
    return False


@app.middleware("http")
async def only_trusted_clients(request: Request, call_next):
    if not await is_trusted(request.scope):
        return PlainTextResponse("ใช้ได้เฉพาะเครื่องนี้และอุปกรณ์ใน Tailscale\nNur für dieses Gerät und Geräte im Tailscale-Netz", status_code=403)
    return await call_next(request)


# ---------------------------------------------------------------- remote control
# จอหลัก (player) = เครื่องที่ต่อลำโพง เล่นเสียงจริง
# รีโมต (remote) = มือถือ สั่งเลือกเพลง เล่น/หยุด เลื่อน ปรับมิกเซอร์ และเห็นสถานะของจอหลัก
# เซิร์ฟเวอร์แค่ส่งต่อ: คำสั่งจากรีโมต -> จอหลัก, สถานะจากจอหลัก -> รีโมตทุกเครื่อง


class Hub:
    def __init__(self) -> None:
        self.players: list[WebSocket] = []  # ตัวท้ายสุด = จอหลัก
        self.remotes: set[WebSocket] = set()
        self.state: dict | None = None

    @property
    def main(self) -> WebSocket | None:
        return self.players[-1] if self.players else None

    async def send(self, ws: WebSocket, msg: dict) -> None:
        try:
            await ws.send_json(msg)
        except Exception:  # noqa: BLE001  (หลุดไปแล้ว จะถูกลบตอน disconnect)
            pass

    async def presence(self) -> None:
        info = {"type": "presence", "players": len(self.players), "remotes": len(self.remotes),
                "has_main": self.main is not None}
        for ws in list(self.players):
            await self.send(ws, {**info, "is_main": ws is self.main})
        for ws in list(self.remotes):
            await self.send(ws, info)


hub = Hub()


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    if not await is_trusted(ws.scope):  # middleware ข้างบนไม่ครอบ websocket ต้องเช็กเอง
        await ws.close(code=4403)
        return
    await ws.accept()
    role = None
    try:
        while True:
            msg = await ws.receive_json()
            kind = msg.get("type")
            if kind == "hello":
                role = "player" if msg.get("role") == "player" else "remote"
                if role == "player":
                    hub.players.append(ws)  # เครื่องที่เปิดล่าสุดเป็นจอหลัก
                else:
                    hub.remotes.add(ws)
                    if hub.state:
                        await hub.send(ws, {"type": "state", "state": hub.state})
                await hub.presence()
            elif kind == "claim" and role == "player":
                if ws in hub.players:
                    hub.players.remove(ws)
                hub.players.append(ws)
                await hub.presence()
            elif kind == "state" and role == "player" and ws is hub.main:
                hub.state = msg.get("state")
                for r in list(hub.remotes):
                    await hub.send(r, {"type": "state", "state": hub.state})
            elif kind == "cmd" and role == "remote":
                if hub.main:
                    await hub.send(hub.main, {"type": "cmd", "cmd": msg.get("cmd"), "args": msg.get("args") or {}})
                else:
                    await hub.send(ws, {"type": "error", "message": "ยังไม่มีจอหลักเปิดอยู่"})
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001  (ข้อความเสีย ฯลฯ)
        pass
    finally:
        was_main = ws is hub.main
        if ws in hub.players:
            hub.players.remove(ws)
        hub.remotes.discard(ws)
        if was_main:
            hub.state = None
            for r in list(hub.remotes):
                await hub.send(r, {"type": "state", "state": None})
        await hub.presence()
VID_RE = re.compile(r"[A-Za-z0-9_-]{11}")


def check_vid(vid: str) -> str:
    if not VID_RE.fullmatch(vid):
        raise HTTPException(400, "รหัสวิดีโอไม่ถูกต้อง")
    return vid


def read_meta(d: Path) -> dict | None:
    try:
        return json.loads((d / "meta.json").read_text("utf-8"))
    except Exception:  # noqa: BLE001
        return None


def write_meta(d: Path, meta: dict) -> None:
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), "utf-8")


def dir_size(d: Path) -> int:
    total = 0
    for f in d.rglob("*"):
        try:
            if f.is_file():
                total += f.stat().st_size
        except FileNotFoundError:  # ถูกลบระหว่างนับ
            pass
    return total


# ---------------------------------------------------------------- search


@app.get("/api/search")
def search(q: str, limit: int = 15):
    import yt_dlp

    q = q.strip()
    if not q:
        return []
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([A-Za-z0-9_-]{11})", q)
    query = f"https://www.youtube.com/watch?v={m.group(1)}" if m else f"ytsearch{max(1, min(limit, 30))}:{q}"
    opts = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist", "skip_download": True}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(query, download=False)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"ค้นหาไม่สำเร็จ: {str(e)[-200:]}") from e
    entries = info.get("entries") if "entries" in info else [info]
    out = []
    for it in entries or []:
        vid = it.get("id")
        if not vid or not VID_RE.fullmatch(vid):
            continue
        out.append({
            "id": vid,
            "title": it.get("title") or vid,
            "channel": it.get("channel") or it.get("uploader") or "",
            "duration": it.get("duration") or 0,
            "thumbnail": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
            "cached": bool((meta := read_meta(LIBRARY / vid)) and meta.get("complete")),
        })
    return out


_related_cache: dict[str, tuple[float, list]] = {}


@app.get("/api/related/{vid}")
def related(vid: str):
    """เพลงแนวเดียวกันจาก YouTube Mix ของเพลงนี้ (ใช้สุ่มเพลงต่อเมื่อคิวหมด) เก็บไว้ 1 ชั่วโมง"""
    import yt_dlp

    check_vid(vid)
    hit = _related_cache.get(vid)
    if hit and time.time() - hit[0] < 3600:
        items = hit[1]
    else:
        opts = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist", "skip_download": True, "playlistend": 40}
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(f"https://www.youtube.com/watch?v={vid}&list=RD{vid}", download=False)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(502, f"หาเพลงแนวเดียวกันไม่สำเร็จ: {str(e)[-200:]}") from e
        items = []
        for it in info.get("entries") or []:
            v, dur = it.get("id"), it.get("duration") or 0
            # ตัดคลิปสั้น/ยาวผิดปกติ (ไลฟ์ รวมเพลง) ออก
            if not v or not VID_RE.fullmatch(v) or v == vid or not 90 <= dur <= 480:
                continue
            items.append({"id": v, "title": it.get("title") or v,
                          "channel": it.get("channel") or it.get("uploader") or "", "duration": dur,
                          "thumbnail": f"https://i.ytimg.com/vi/{v}/mqdefault.jpg"})
        _related_cache[vid] = (time.time(), items)
    return [{**it, "cached": bool((m := read_meta(LIBRARY / it["id"])) and m.get("complete"))} for it in items]


@app.get("/api/suggest")
def suggest(q: str, hl: str = "th"):
    """คำแนะนำระหว่างพิมพ์: เพลงในคลังที่ชื่อตรงก่อน แล้วตามด้วยคำค้นยอดนิยมจาก YouTube"""
    q = q.strip()
    if not q or len(q) > 120:
        return {"library": [], "queries": []}
    ql = q.lower()
    lib = []
    if LIBRARY.exists():
        for d in LIBRARY.iterdir():
            meta = read_meta(d)
            if meta and ql in (meta.get("title", "") + " " + meta.get("channel", "")).lower():
                lib.append({"id": d.name, "title": meta.get("title") or d.name, "channel": meta.get("channel", ""),
                            "duration": meta.get("duration", 0), "thumbnail": meta.get("thumbnail") or f"https://i.ytimg.com/vi/{d.name}/mqdefault.jpg",
                            "cached": bool(meta.get("complete"))})
    queries = []
    url = "https://suggestqueries.google.com/complete/search?" + urllib.parse.urlencode(
        {"client": "firefox", "ds": "yt", "ie": "utf8", "oe": "utf8", "hl": hl if hl in ("th", "de") else "th", "q": q})
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=4) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        queries = [x for x in data[1] if isinstance(x, str)][:8]
    except Exception:  # noqa: BLE001  ออฟไลน์/ถูกบล็อก ก็แค่ไม่มีคำแนะนำ
        pass
    return {"library": lib[:4], "queries": queries}


# ---------------------------------------------------------------- prepare


def download_and_attach(song: Song) -> None:
    import yt_dlp

    d = song.dir
    try:
        src = d / "source.wav"
        if not src.exists():
            song.stage = "downloading"
            opts = {"format": "bestaudio/best", "outtmpl": str(d / "dl.%(ext)s"),
                    "noplaylist": True, "quiet": True, "no_warnings": True}
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(f"https://www.youtube.com/watch?v={song.vid}", download=True)
                dl = Path(ydl.prepare_filename(info))
            meta = read_meta(d) or {}
            meta.update({
                "id": song.vid,
                "title": info.get("title") or song.vid,
                "channel": info.get("channel") or info.get("uploader") or "",
                "artist": info.get("artist") or "",
                "track": info.get("track") or "",
                "duration": info.get("duration") or 0,
                "thumbnail": f"https://i.ytimg.com/vi/{song.vid}/mqdefault.jpg",
                "added": time.time(),
                "complete": False,
            })
            write_meta(d, meta)
            tmp = d / "source.tmp.wav"
            p = subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(dl),
                                "-ac", "2", "-ar", str(SR), str(tmp)], capture_output=True, text=True)
            dl.unlink(missing_ok=True)
            if p.returncode != 0:
                raise RuntimeError(p.stderr[-400:])
            tmp.replace(src)
        engine.attach_audio(song, src)
    except Exception as e:  # noqa: BLE001
        song.stage, song.error = "error", str(e)[-500:]


# ---------------------------------------------------------------- video (สำรอง)
# บางวิดีโอ (ส่วนใหญ่ Vevo/ค่ายเพลง) เจ้าของปิดการเล่นนอก YouTube ตัวเล่นของ YouTube ในหน้าเราจึงขึ้น error
# กรณีนั้นดึงเฉพาะภาพ (ไม่เอาเสียง ≤480p ~15–30 MB) มาเก็บในโฟลเดอร์เพลง แล้วหน้าเว็บเล่นเองตามเวลาเสียง
VIDEO_FMT = ("bestvideo[height<=480][vcodec^=avc1]/bestvideo[height<=480][ext=mp4]"
             "/bestvideo[height<=480]/best[height<=480]")
VIDEO_TYPES = {".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime"}
video_jobs: dict[str, dict] = {}  # vid -> {"state": "downloading"|"error", "error": str}
video_lock = threading.Lock()


def video_file(vid: str) -> Path | None:
    for ext in VIDEO_TYPES:
        f = LIBRARY / vid / f"video{ext}"
        if f.exists():
            return f
    return None


def video_info(vid: str) -> dict:
    if video_file(vid):
        return {"state": "ready"}
    job = video_jobs.get(vid)
    return dict(job) if job else {"state": "none"}


def fetch_video(vid: str) -> None:
    import yt_dlp

    d = LIBRARY / vid
    try:
        d.mkdir(parents=True, exist_ok=True)
        opts = {"format": VIDEO_FMT, "outtmpl": str(d / "video.part.%(ext)s"), "noplaylist": True,
                "quiet": True, "no_warnings": True, "noprogress": True, "retries": 5, "fragment_retries": 5}
        for attempt in range(3):  # YouTube ตอบ 403 แบบสุ่มเป็นบางครั้ง ขอลิงก์ใหม่แล้วลองอีกทีมักได้
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(f"https://www.youtube.com/watch?v={vid}", download=True)
                    got = Path(ydl.prepare_filename(info))
                break
            except Exception:  # noqa: BLE001
                for f in d.glob("video.part.*"):
                    f.unlink(missing_ok=True)
                if attempt == 2:
                    raise
                time.sleep(1 + attempt)
        ext = got.suffix.lower() if got.suffix.lower() in VIDEO_TYPES else ".mp4"
        got.replace(d / f"video{ext}")
        video_jobs.pop(vid, None)
    except Exception as e:  # noqa: BLE001
        for f in d.glob("video.part.*"):
            f.unlink(missing_ok=True)
        video_jobs[vid] = {"state": "error", "error": str(e)[-300:]}


@app.get("/api/songs/{vid}/video/state")
def get_video_state(vid: str):
    return video_info(check_vid(vid))


@app.post("/api/songs/{vid}/video")
def start_video(vid: str):
    """เริ่มดึงภาพวิดีโอมาเก็บในเครื่อง (เรียกซ้ำได้ ถ้ามีอยู่แล้ว/กำลังดึงอยู่ก็แค่บอกสถานะ)"""
    vid = check_vid(vid)
    with video_lock:
        info = video_info(vid)
        if info["state"] in ("none", "error"):
            video_jobs[vid] = {"state": "downloading"}
            threading.Thread(target=fetch_video, args=(vid,), daemon=True).start()
            info = {"state": "downloading"}
    return info


@app.get("/api/songs/{vid}/video")
def get_video(vid: str):
    f = video_file(check_vid(vid))
    if not f:
        raise HTTPException(404, "ยังไม่มีภาพวิดีโอของเพลงนี้")
    in_use[vid] = time.time()
    return FileResponse(f, media_type=VIDEO_TYPES[f.suffix])  # รองรับ Range (เลื่อนตำแหน่งได้)


def song_state(vid: str) -> Song:
    """คืนสถานะเพลง สร้างงานใหม่ถ้ายังไม่มี"""
    s = engine.get(vid)
    d = LIBRARY / vid
    meta = read_meta(d)
    stale = bool(meta and meta.get("complete") and meta.get("pipeline") != engine.pipeline)
    if s and s.stage != "error" and not (s.stage == "done" and stale):
        return s
    d.mkdir(exist_ok=True)
    s = Song(vid=vid, dir=d)
    if stale:
        # แยกด้วยโมเดลอื่น (หรือวิธีเก่า): ลบช่วงเสียงเดิมแล้วแยกใหม่ด้วยโมเดลที่เลือกอยู่
        shutil.rmtree(d / "chunks", ignore_errors=True)
        (d / "vocal_activity.json").unlink(missing_ok=True)
        meta["complete"] = False
        write_meta(d, meta)
    if meta and meta.get("complete"):
        s.stage = "done"
        s.n_chunks = meta["n_chunks"]
        s.duration = meta["duration"]
        s.done = set(range(s.n_chunks))
        engine.register(s)
        return s
    engine.register(s)
    threading.Thread(target=download_and_attach, args=(s,), daemon=True).start()
    return s


def status_dict(s: Song) -> dict:
    meta = read_meta(s.dir) or {}
    # เพลงที่แยกเสร็จแล้วใช้วิธีที่บันทึกไว้ เพลงที่กำลังแยกใช้โมเดลที่เลือกอยู่
    pipeline = meta.get("pipeline") if s.stage == "done" and meta.get("pipeline") else engine.pipeline
    return {
        "id": s.vid,
        "stage": s.stage,
        "error": s.error,
        "duration": s.duration,
        "chunk_sec": CHUNK_SEC,
        "n_chunks": s.n_chunks,
        "ready": engine.ready_list(s),
        "stems": STEMS,
        "meta": meta,
        "pipeline": pipeline,
        "has_chorus": bool(PROFILES.get(profile_of(pipeline) or "", {}).get("chorus")),
        "speed": engine.speed(),
        "device": engine.device,
        "model_error": engine.model_error,
        "model": model_info(),
    }


def model_info() -> dict:
    return {"current": engine.target, "pipeline": engine.pipeline, "loading": engine.loading, "error": engine.model_error,
            "profiles": [{"id": k, "name": p["name"], "desc": p["desc"], "speed": p["speed"], "pipeline": pipeline_of(k),
                          "chorus": bool(p["chorus"])} for k, p in PROFILES.items()]}


@app.post("/api/songs/{vid}/prepare")
def prepare(vid: str):
    s = song_state(check_vid(vid))
    engine.touch(vid)  # เพลงที่มีอยู่แล้วไม่ผ่าน register ต้องตั้งเป็นเพลงปัจจุบันเอง
    mark_played(s.dir)
    in_use[vid] = time.time()
    threading.Thread(target=enforce_limit, daemon=True).start()
    return status_dict(s)


@app.get("/api/songs/{vid}/status")
def status(vid: str, want: int | None = None):
    s = engine.get(check_vid(vid))
    if not s:
        raise HTTPException(404, "ยังไม่ได้เริ่มเตรียมเพลงนี้")
    engine.touch(vid, want)
    return status_dict(s)


@app.get("/api/songs/{vid}/chunks/{i}/{stem}.flac")
def chunk(vid: str, i: int, stem: str):
    if stem not in STEMS:
        raise HTTPException(404)
    p = LIBRARY / check_vid(vid) / "chunks" / f"{i:03d}_{stem}.flac"
    in_use[vid] = time.time()  # มีอุปกรณ์กำลังเล่นเพลงนี้อยู่ (โหลดช่วงถัดไปทุก ~10 วิ)
    if not p.exists():
        raise HTTPException(404, "ช่วงนี้ยังแยกไม่เสร็จ")
    return FileResponse(p, media_type="audio/flac", headers={"Cache-Control": "max-age=31536000"})


# ---------------------------------------------------------------- library


SETTINGS_F = LIBRARY / "settings.json"
DEFAULT_MAX_GB = float(os.environ.get("KARAOKE_MAX_GB", "5"))
evict_lock = threading.Lock()
# เพลงที่อุปกรณ์ใดก็ตามเพิ่งเปิด/โหลดเสียง: vid -> เวลา; ห้ามลบระหว่างนี้
in_use: dict[str, float] = {}
IN_USE_SEC = 15 * 60


def read_settings() -> dict:
    try:
        return json.loads(SETTINGS_F.read_text("utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def get_max_gb() -> float:
    """เพดานขนาดคลัง (GB), 0 = ไม่จำกัด"""
    try:
        return float(read_settings()["max_gb"])
    except Exception:  # noqa: BLE001
        return DEFAULT_MAX_GB



def mark_played(d: Path) -> None:
    # เก็บเวลาที่เปิดล่าสุดเป็นไฟล์แยก ไม่ต้องเขียนทับ meta.json ที่ thread อื่นเขียนอยู่
    if d.exists():
        (d / ".played").touch()


def last_played(d: Path) -> float:
    p = d / ".played"
    return p.stat().st_mtime if p.exists() else d.stat().st_mtime


# ---------------------------------------------------------------- เพลงโปรด + ประวัติการร้อง
# เก็บแยกจากโฟลเดอร์เพลง: {"fav": {vid: เวลาที่กด}, "plays": {vid: {"n": ครั้ง, "last": เวลา}}}
USER_F = LIBRARY / "user.json"
user_lock = threading.Lock()


def read_user() -> dict:
    try:
        u = json.loads(USER_F.read_text("utf-8"))
    except Exception:  # noqa: BLE001
        u = {}
    u.setdefault("fav", {})
    u.setdefault("plays", {})
    return u


def write_user(u: dict) -> None:
    tmp = USER_F.with_suffix(".tmp")
    tmp.write_text(json.dumps(u, ensure_ascii=False), "utf-8")
    tmp.replace(USER_F)


def enforce_limit() -> list[str]:
    """ถ้าคลังเกินเพดาน ลบเพลงที่ไม่ได้เปิดนานที่สุดจนกว่าจะไม่เกิน
    ไม่แตะเพลงที่กำลังเตรียม หรือมีอุปกรณ์ไหนเปิด/เล่นอยู่ใน 15 นาทีที่ผ่านมา
    (ถ้าทุกเพลงกำลังใช้อยู่ คลังอาจเกินเพดานชั่วคราว)"""
    max_gb = get_max_gb()
    if max_gb <= 0:
        return []
    favs = read_user()["fav"]  # เพลงโปรดไม่ถูกลบอัตโนมัติ
    with evict_lock:
        entries = [(last_played(d), dir_size(d), d) for d in LIBRARY.iterdir() if d.is_dir()]
        total = sum(size for _, size, _ in entries)
        removed = []
        for _, size, d in sorted(entries, key=lambda e: e[0]):
            if total <= max_gb * 1e9:
                break
            s = engine.get(d.name)
            busy = s and s.stage not in ("done", "error")
            recent = time.time() - in_use.get(d.name, 0) < IN_USE_SEC
            if d.name == engine.active or busy or recent or d.name in favs:
                continue
            engine.songs.pop(d.name, None)
            shutil.rmtree(d, ignore_errors=True)
            total -= size
            removed.append(d.name)
        if removed:
            print(f"[คลังเพลง] เกิน {max_gb:g} GB ลบเพลงที่ไม่ได้เปิดนานที่สุด: {removed}")
        return removed


# เพลงแยกเสร็จแล้วขนาดโตขึ้น เช็กเพดานอีกครั้ง
engine.on_finish = lambda song: threading.Thread(target=enforce_limit, daemon=True).start()


@app.get("/api/library")
def library():
    songs, u = [], read_user()
    for d in LIBRARY.iterdir():
        if d.is_dir() and (m := read_meta(d)):
            m["fav"] = d.name in u["fav"]
            pl = u["plays"].get(d.name) or {}
            m["plays"], m["sung_at"] = pl.get("n", 0), pl.get("last", 0)
            m["size_mb"] = round(dir_size(d) / 1e6, 1)
            m["played"] = last_played(d)
            m["model_name"] = PROFILES.get(profile_of(m.get("pipeline")) or "", {}).get("name", "วิธีเก่า")
            songs.append(m)
    songs.sort(key=lambda m: m["played"], reverse=True)
    return {"songs": songs, "total_mb": round(sum(s["size_mb"] for s in songs), 1), "max_gb": get_max_gb(),
            "model": model_info()}


class Fav(BaseModel):
    on: bool


@app.put("/api/songs/{vid}/fav")
def set_fav(vid: str, body: Fav):
    check_vid(vid)
    with user_lock:
        u = read_user()
        if body.on:
            u["fav"][vid] = time.time()
        else:
            u["fav"].pop(vid, None)
        write_user(u)
    return {"fav": body.on}


@app.post("/api/songs/{vid}/sung")
def mark_sung(vid: str):
    """จอหลักเรียกเมื่อเพลงเล่นไปแล้วพอสมควร (นับเป็นร้องหนึ่งครั้ง)"""
    check_vid(vid)
    with user_lock:
        u = read_user()
        pl = u["plays"].setdefault(vid, {"n": 0, "last": 0})
        pl["n"] += 1
        pl["last"] = time.time()
        write_user(u)
    return pl


class Settings(BaseModel):
    max_gb: float | None = None
    model: str | None = None


@app.put("/api/settings")
def save_settings(body: Settings):
    settings = read_settings()
    if body.model is not None:
        if body.model not in PROFILES:
            raise HTTPException(400, "ไม่รู้จักโมเดลนี้")
        engine.set_profile(body.model)
        settings["model"] = body.model
    if body.max_gb is not None:
        settings["max_gb"] = max(0.0, min(1000.0, body.max_gb))
    SETTINGS_F.write_text(json.dumps(settings), "utf-8")
    removed = enforce_limit() if body.max_gb is not None else []
    return {"max_gb": get_max_gb(), "removed": removed, "model": model_info()}


class RemoteVia(BaseModel):
    via: Literal["tailscale", "wifi"]


@app.put("/api/remote")
async def set_remote(body: RemoteVia):
    """เลือกวิธีต่อรีโมต: tailscale (ใช้ได้ทุกที่ เฉพาะเครื่องในบัญชี) หรือ wifi (ทุกเครื่องใน Wi-Fi เดียวกัน)"""
    settings = read_settings()
    settings["remote"] = body.via
    SETTINGS_F.write_text(json.dumps(settings), "utf-8")
    remote_state["lan"] = LAN_FORCED or body.via == "wifi"
    if not remote_state["lan"]:  # ตัดรีโมตที่ต่อผ่าน Wi-Fi อยู่ทันที ไม่ต้องรอให้หลุดเอง
        for ws in [*hub.players, *hub.remotes]:
            if not await is_trusted(ws.scope):
                with contextlib.suppress(Exception):
                    await ws.close(code=1008)
    return {"via": body.via, "lan": remote_state["lan"]}


def lan_ip() -> str | None:
    """IP ของเครื่องนี้ใน Wi-Fi บ้าน (เชื่อมต่อแบบ UDP ไม่ได้ส่งข้อมูลออกไปจริง)"""
    import socket

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sk:
            sk.connect(("10.255.255.255", 1))
            return sk.getsockname()[0]
    except OSError:
        return None


@app.get("/api/remote-link")
def remote_link(request: Request):
    """ลิงก์รีโมตสำหรับมือถือ + QR (SVG) ให้สแกนจากจอหลัก"""
    import segno

    port = request.url.port or 80

    def link(host: str | None):
        if not host:
            return None
        url = f"http://{host}:{port}/#remote"
        svg = segno.make(url, error="m").svg_data_uri(scale=6, border=2, dark="#111", light="#fff")
        return {"url": url, "svg": svg}

    ts = next((str(ip) for ip in tailscale_ips() if ip.version == 4), None)
    via = read_settings().get("remote") or ("wifi" if LAN_FORCED else "tailscale")
    return {"via": via, "forced": LAN_FORCED, "tailscale": link(ts), "wifi": link(lan_ip())}


@app.get("/api/model")
def get_model_info():
    return model_info()


@app.delete("/api/songs/{vid}")
def delete_song(vid: str):
    s = engine.get(check_vid(vid))
    if s and s.stage not in ("done", "error"):
        raise HTTPException(409, "เพลงนี้กำลังเตรียมอยู่ ลบไม่ได้ตอนนี้")
    engine.songs.pop(vid, None)
    in_use.pop(vid, None)
    shutil.rmtree(LIBRARY / vid, ignore_errors=True)
    return {"ok": True}


# ---------------------------------------------------------------- lyrics (LRCLIB)


def clean_title(t: str) -> str:
    t = re.sub(r"[\(\[【「].*?[\)\]】」]", " ", t)
    t = re.sub(r"(?i)\b(official|music video|mv|lyrics?|audio|video|karaoke|hd|4k|m/v|visualizer)\b", " ", t)
    return re.sub(r"\s+", " ", t).strip(" -|·")


def lrclib_search(q: str) -> list:
    url = "https://lrclib.net/api/search?" + urllib.parse.urlencode({"q": q})
    req = urllib.request.Request(url, headers={"User-Agent": "lamai-karaoke/0.1"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode("utf-8"))


def lrclib_get(lid: int) -> dict:
    req = urllib.request.Request(f"https://lrclib.net/api/get/{lid}", headers={"User-Agent": "lamai-karaoke/0.1"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode("utf-8"))


def default_queries(meta: dict) -> list[str]:
    """คำค้นเนื้อเพลงที่เดาจากข้อมูลวิดีโอ เรียงจากน่าจะตรงที่สุด"""
    qs = []
    if meta.get("track") and meta.get("artist"):
        qs.append(f"{meta['artist']} {meta['track']}")
    title = clean_title(meta.get("title", ""))
    qs.append(title)
    # "ชื่อเพลง - ศิลปิน" / "ศิลปิน - ชื่อเพลง": ลองแต่ละส่วน (ชื่อเพลงอย่างเดียวมักเจอมากกว่า)
    parts = [x.strip() for x in re.split(r"\s[-–|]\s", title) if len(x.strip()) > 1]
    if len(parts) > 1:
        qs += parts
    # ตัด "feat. ..." ออก (LRCLIB มักเก็บแค่ศิลปินหลัก)
    qs += [re.sub(r"(?i)\s+(feat\.?|ft\.?)\s.*$", "", x) for x in qs]
    return list(dict.fromkeys(x for x in qs if x))


@app.get("/api/songs/{vid}/lyrics/candidates")
def lyrics_candidates(vid: str, q: str | None = None):
    """เนื้อเพลงที่มีเวลากำกับซึ่งน่าจะตรงกับเพลงนี้ ให้ผู้ใช้เลือกเอง (เรียงตามความยาวเพลงที่ใกล้ที่สุด)"""
    meta = read_meta(LIBRARY / check_vid(vid))
    if not meta:
        raise HTTPException(404)
    queries = [q.strip()] if q and q.strip() else default_queries(meta)
    dur = meta.get("duration") or 0
    seen, items = set(), []
    for query in queries[:6]:
        try:
            found = lrclib_search(query)
        except Exception:  # noqa: BLE001
            continue
        for r in found:
            if not r.get("syncedLyrics") or r.get("id") in seen:
                continue
            seen.add(r["id"])
            first = next((ln.split("]", 1)[-1].strip() for ln in r["syncedLyrics"].splitlines()
                          if ln.split("]", 1)[-1].strip()), "")
            items.append({"id": r["id"], "track": r.get("trackName", ""), "artist": r.get("artistName", ""),
                          "duration": r.get("duration") or 0, "first": first[:60]})
    if dur:
        items.sort(key=lambda it: abs(it["duration"] - dur))
    return {"query": queries[0] if queries else "", "duration": dur, "items": items[:10]}


@app.get("/api/songs/{vid}/lyrics")
def lyrics(vid: str, q: str | None = None, id: int | None = None):  # noqa: A002
    d = LIBRARY / check_vid(vid)
    meta = read_meta(d)
    if not meta:
        raise HTTPException(404)
    cache = d / "lyrics.json"
    old = json.loads(cache.read_text("utf-8")) if cache.exists() else {}
    if old and not q and id is None:
        return old
    queries = [q] if q else default_queries(meta)
    dur = meta.get("duration") or 0
    best = None
    if id is not None:  # ผู้ใช้เลือกเนื้อเพลงจากรายการแนะนำ
        try:
            best = lrclib_get(id)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(502, f"โหลดเนื้อเพลงไม่สำเร็จ: {e}") from e
        queries = []
    for query in filter(None, queries):
        try:
            synced = [r for r in lrclib_search(query) if r.get("syncedLyrics")]
        except Exception:  # noqa: BLE001
            continue
        if not synced:
            continue
        if dur:
            synced.sort(key=lambda r: abs((r.get("duration") or 0) - dur))
        if q or not dur or abs((synced[0].get("duration") or 0) - dur) < 15:
            best = synced[0]
            break
    result = {
        "found": bool(best),
        "title": (best or {}).get("trackName", ""),
        "artist": (best or {}).get("artistName", ""),
        "lrc": (best or {}).get("syncedLyrics", ""),
        # เนื้อเพลงชุดใหม่: ค่าเลื่อนเวลาของชุดเดิมใช้ไม่ได้ (หน้าเว็บจะจับจังหวะใหม่เองจากเสียงร้อง)
        "offset": 0 if id is not None or q else old.get("offset", 0),
        "shift": None if id is not None or q else old.get("shift"),
    }
    cache.write_text(json.dumps(result, ensure_ascii=False), "utf-8")
    return result


ACT_FPS = 20


@app.get("/api/songs/{vid}/vocal-activity")
def vocal_activity(vid: str):
    """ความดังของเสียงร้อง (จากช่องเสียงร้องที่แยกแล้ว) 20 ค่าต่อวินาที, 0 = เงียบ, 1 = ร้องเต็มเสียง
    ใช้ย้อมสีเนื้อเพลงตามจังหวะที่ร้องจริง และจับเวลาเนื้อเพลงให้ตรงอัตโนมัติ
    ช่วงที่ยังแยกไม่เสร็จเป็น null"""
    import numpy as np
    import soundfile as sf

    d = LIBRARY / check_vid(vid)
    cache = d / "vocal_activity.json"
    if cache.exists():
        return json.loads(cache.read_text("utf-8"))
    meta = read_meta(d) or {}
    s = engine.get(vid)
    n = (s.n_chunks if s and s.n_chunks else 0) or meta.get("n_chunks") or 0
    if not n:
        raise HTTPException(404, "ยังไม่มีข้อมูลเสียงร้อง")
    hop = SR // ACT_FPS
    per_chunk = CHUNK_SEC * ACT_FPS
    db, missing = [], False
    for i in range(n):
        # นักร้องหลัก + คอรัส (ท่อนร้องหมู่ก็เป็นเนื้อเพลงเหมือนกัน)
        paths = [d / "chunks" / f"{i:03d}_{st}.flac" for st in ("vocals", "chorus") if st in STEMS]
        if not all(p.exists() for p in paths):
            db += [None] * per_chunk
            missing = True
            continue
        x = sum(sf.read(str(p), dtype="float32", always_2d=True)[0].mean(axis=1) for p in paths)
        frames = len(x) // hop
        rms = np.sqrt((x[: frames * hop].reshape(frames, hop) ** 2).mean(axis=1) + 1e-12)
        db += list(20 * np.log10(rms))
    known = np.array([v for v in db if v is not None])
    if not len(known):
        raise HTTPException(404, "ยังไม่มีข้อมูลเสียงร้อง")
    # เทียบกับช่วงที่ร้องดังของเพลงนี้เอง: ต่ำกว่าระดับดัง 24 dB ถือว่าไม่ได้ร้อง
    loud = float(np.percentile(known, 95))
    act = [None if v is None else round(float(np.clip((v - (loud - 24)) / 12, 0, 1)), 2) for v in db]
    result = {"fps": ACT_FPS, "activity": act, "complete": not missing}
    if not missing:
        cache.write_text(json.dumps(result), "utf-8")
    return result


# ---------------------------------------------------------------- lyric sync (Whisper)
# จับคู่ข้อความที่ Whisper ได้ยินจากเสียงร้อง กับเนื้อเพลงทีละตัวอักษร (semi-global alignment)
# ได้เวลาเริ่ม-จบจริงของแต่ละบรรทัด ทนต่อการได้ยินผิดบางคำ บทพูดในต้น MV และท่อนที่ร้องไม่ตรงเนื้อ

_TH_DROP = set("่้๊๋์ํ็ฺ") | set(".,!?-'\"()[]{}:;…“”‘’~♪")


def _chars(s: str) -> list[str]:
    return [c for c in s.lower() if c not in _TH_DROP and not c.isspace()]


def parse_lrc(lrc: str) -> list[tuple[float, str]]:
    out = []
    for raw in lrc.splitlines():
        text = re.sub(r"\[[^\]]*\]", "", raw).strip()
        for m, sec in re.findall(r"\[(\d+):(\d+(?:\.\d+)?)\]", raw):
            if text:
                out.append((int(m) * 60 + float(sec), text))
    return sorted(out)


def sync_lines(lines: list[tuple[float, str]], words: list[dict]) -> dict | None:
    import numpy as np

    T, TT = [], []
    for w in words:
        cs = _chars(w["w"])
        for k, c in enumerate(cs):
            T.append(ord(c)); TT.append(w["s"] + (w["e"] - w["s"]) * (k + 0.5) / len(cs))
    L, LI = [], []
    for i, (_, txt) in enumerate(lines):
        for c in _chars(txt):
            L.append(ord(c)); LI.append(i)
    n, m = len(L), len(T)
    if n < 10 or m < 10:
        return None
    MATCH, MIS, GAP_L, GAP_T = 2.0, -1.0, -1.0, -0.4  # ข้ามคำที่ Whisper ได้ยินแต่ไม่มีในเนื้อ (บทพูด ad-lib) ถูกกว่า
    Tarr = np.array(T)
    B = np.zeros((n + 1, m + 1), np.int8)
    prev = np.zeros(m + 1, np.float32)  # ข้ามต้นทรานสคริปต์ได้ฟรี
    for i in range(1, n + 1):
        diag = prev[:-1] + np.where(Tarr == L[i - 1], MATCH, MIS)
        up = prev[1:] + GAP_L
        best = np.maximum(diag, up)
        bt = np.where(diag >= up, 1, 2).astype(np.int8)
        cur = np.empty(m + 1, np.float32)
        cur[0] = prev[0] + GAP_L
        bb = B[i]
        c = cur[0]
        for j in range(1, m + 1):  # ทางซ้าย (ข้ามตัวอักษรของทรานสคริปต์) ต้องคิดต่อเนื่อง
            left = c + GAP_T
            if best[j - 1] >= left:
                c = best[j - 1]; bb[j] = bt[j - 1]
            else:
                c = left; bb[j] = 3
            cur[j] = c
        prev = cur
    i, j = n, int(np.argmax(prev))  # ท้ายทรานสคริปต์ข้ามได้ฟรี
    hits: dict[int, list[float]] = {}
    while i > 0 and j > 0:
        b = B[i, j]
        if b == 1:
            if L[i - 1] == T[j - 1]:
                hits.setdefault(LI[i - 1], []).append(TT[j - 1])
            i -= 1; j -= 1
        elif b == 2:
            i -= 1
        else:
            j -= 1
    # เวลาเริ่ม-จบของบรรทัดที่จับคู่ได้มากพอ
    raw = []
    for k, (t, txt) in enumerate(lines):
        ts = sorted(hits.get(k, [])); nc = len(_chars(txt))
        raw.append((ts[0], ts[-1]) if nc and len(ts) >= max(2, 0.4 * nc) else None)
    d = [r[0] - lines[k][0] if r else None for k, r in enumerate(raw)]
    good = [x for x in d if x is not None]
    if len(good) < max(4, 0.3 * len(lines)):
        return None
    # ตัดบรรทัดที่ระยะเลื่อนต่างจากบรรทัดรอบ ๆ มาก (จับคู่ผิดที่) แล้วเติมจากบรรทัดข้างเคียง
    out_d = []
    for k in range(len(lines)):
        near = [x for x in d[max(0, k - 4): k + 5] if x is not None]
        med = float(np.median(near)) if near else float(np.median(good))
        out_d.append(d[k] if d[k] is not None and abs(d[k] - med) <= 1.5 else None)
    known = [k for k, x in enumerate(out_d) if x is not None]
    if not known:
        return None
    starts, ends = [], []
    for k, (t, _) in enumerate(lines):
        if out_d[k] is None:  # ใช้ระยะเลื่อนของบรรทัดที่ใกล้ที่สุดสองฝั่ง
            lo = max((x for x in known if x < k), default=None)
            hi = min((x for x in known if x > k), default=None)
            dd = [out_d[x] for x in (lo, hi) if x is not None]
            starts.append(round(t + sum(dd) / len(dd), 2)); ends.append(None)
        else:
            starts.append(round(raw[k][0], 2)); ends.append(round(raw[k][1], 2))
    for k in range(1, len(starts)):  # ลำดับต้องไม่สลับ
        starts[k] = max(starts[k], starts[k - 1] + 0.1)
    return {"starts": starts, "ends": ends, "matched": len(known), "lines": len(lines)}


@app.get("/api/songs/{vid}/lyrics/sync")
def lyrics_sync(vid: str):
    """เวลาจริงของแต่ละบรรทัดจากการฟังเสียงร้อง (Whisper) ถ้ายังไม่พร้อมบอกสถานะ"""
    d = LIBRARY / check_vid(vid)
    meta = read_meta(d) or {}
    cache = d / "lyrics.json"
    lyr = json.loads(cache.read_text("utf-8")) if cache.exists() else {}
    if not lyr.get("lrc"):
        return {"state": "nolyrics"}
    tx_f = d / "transcript.json"
    if not tx_f.exists():
        if not meta.get("complete"):
            return {"state": "waiting"}  # รอแยกเสียงให้ครบก่อน
        job = engine.want_transcript(vid, d, meta.get("n_chunks") or 0)
        if not job:
            return {"state": "off"}
        if job.state == "error":
            return {"state": "error", "error": job.error}
        return {"state": job.state, "progress": round(job.progress, 2)}
    key = f"{hashlib.md5(lyr['lrc'].encode()).hexdigest()[:10]}:{int(tx_f.stat().st_mtime)}"
    if lyr.get("sync", {}).get("key") == key:
        return {"state": "done", **lyr["sync"]}
    words = json.loads(tx_f.read_text("utf-8")).get("words", [])
    res = sync_lines(parse_lrc(lyr["lrc"]), words)
    sync = {"key": key, **(res or {"starts": None})}
    lyr["sync"] = sync
    cache.write_text(json.dumps(lyr, ensure_ascii=False), "utf-8")
    return {"state": "done", **sync}


class Offset(BaseModel):
    offset: float
    shift: float | None = None  # ระยะเลื่อนของผลจับจังหวะอัตโนมัติตอนที่ผู้ใช้ปรับ (0/ไม่มี = เลื่อนจากเวลาใน LRC ตรง ๆ)


@app.put("/api/songs/{vid}/lyrics/offset")
def lyrics_offset(vid: str, body: Offset):
    cache = LIBRARY / check_vid(vid) / "lyrics.json"
    if not cache.exists():
        raise HTTPException(404)
    data = json.loads(cache.read_text("utf-8"))
    data["offset"] = max(-60.0, min(60.0, round(body.offset, 2)))
    if body.shift is not None:
        data["shift"] = round(body.shift, 2)
    cache.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
    return data


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
