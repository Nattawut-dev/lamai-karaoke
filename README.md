# Lamai Karaoke

Personal karaoke app for macOS. Search a song on YouTube, and an AI model separates it into stems
(lead vocals, backing vocals, drums, bass, guitar, piano, other) so you can adjust each one live —
sing karaoke, keep a guide vocal, or practice an instrument. Lyrics are synced automatically.

คาราโอเกะส่วนตัวบน Mac: ค้นเพลงจาก YouTube แล้วใช้ AI แยกเสียงร้องและเครื่องดนตรีออกเป็นช่อง ๆ ปรับระดับได้ระหว่างเล่น

## Requirements

- macOS on Apple Silicon
- [uv](https://docs.astral.sh/uv/) and [ffmpeg](https://ffmpeg.org/): `brew install uv ffmpeg`
- Internet connection (YouTube, lyrics, first-time model download)

## Hardware limitations / ข้อจำกัดด้านอุปกรณ์

Stem separation runs AI models locally on the Mac's GPU, so it is heavy.

| | Requirement | Notes |
|---|---|---|
| Chip | **Apple Silicon (M1 or newer)** | Uses the GPU via PyTorch MPS. Intel Macs fall back to CPU — much slower than real time, and automatic lyric timing (MLX Whisper) is unavailable. |
| Memory | **16 GB RAM recommended** | Separation uses ~4 GB GPU memory plus ~1.6 GB for Whisper. 8 GB Macs are untested and will likely swap or be slow. |
| Disk | **~5 GB for models + library** | Models ~2.6 GB (+ ~1.6 GB Whisper in `~/.cache/huggingface`). Each 5-min song ≈ 110 MB; library is capped at 5 GB by default (`KARAOKE_MAX_GB`). |
| Speed | Tested on Apple M5 / 16 GB only | Default model separates ~1.5× faster than real time; playback starts after ~6 s. Older chips will be slower — if separation can't keep up, pick the faster "RoFormer" model in the Library tab. |

- แอปนี้ประมวลผล AI บนเครื่องทั้งหมด ต้องใช้ **Mac ชิป Apple Silicon (M1 ขึ้นไป)** และแนะนำ **RAM 16 GB**
- Mac ชิป Intel จะใช้ CPU แทน ช้ากว่าเวลาจริงมาก และไม่มีระบบจับจังหวะเนื้อเพลงอัตโนมัติ
- ทดสอบแล้วเฉพาะ Apple M5 / RAM 16 GB เครื่องรุ่นเก่ากว่าอาจแยกเสียงไม่ทันเล่น ให้เลือกโมเดล "RoFormer" ที่เร็วกว่าในแท็บคลังเพลง

## Windows / Linux

**This project currently supports macOS only. There is no official Windows or Linux version, and none is planned.**
You are welcome to port it yourself (fork it — the MIT license allows this). Main things to change:

- `start.sh` and `mac/` (Dock app in Swift) are macOS-only → write a `.bat`/PowerShell launcher or use `uv run uvicorn server.app:app --port 8765`
- `mlx-whisper` is Apple-only → replace with e.g. `faster-whisper` or `openai-whisper` (or disable with `KARAOKE_WHISPER=""`)
- GPU: change the device selection in `server/engine.py` from `mps` to `cuda` for NVIDIA GPUs
- Tailscale binary path in `server/app.py` / `start.sh`

ตอนนี้รองรับเฉพาะ **macOS** เท่านั้น ไม่มีแผนทำเวอร์ชัน Windows/Linux ถ้าต้องการ สามารถ fork ไปพัฒนาต่อเองได้ตามสัญญาอนุญาต MIT (ดูรายการที่ต้องแก้ด้านบน)

## Run

```bash
./start.sh
```

Then open http://localhost:8765. Optional: `./mac/build.sh` builds a Dock app.

By default the server only answers requests from this Mac and from your own Tailscale devices.
Home Wi‑Fi access is opt‑in (`KARAOKE_ALLOW_LAN=1`). Do not expose it to the public internet.

## Legal notice / Disclaimer

**This project is provided for personal, private, and educational use only.**

- This repository contains **only source code**. It does not include, host, or distribute any
  music, audio, video, lyrics, or AI model weights.
- Users are solely responsible for how they use this software, including complying with
  copyright law in their country and with the
  [YouTube Terms of Service](https://www.youtube.com/t/terms). Only process content you have
  the right to use.
- Do not use this software to redistribute, sell, or publicly perform copyrighted material
  without permission from the rights holders.
- AI models are downloaded from their original publishers and remain subject to their own
  licenses.
- The software is provided "AS IS", without warranty of any kind. The authors are not liable
  for any claim, damages, or other liability arising from its use. See [LICENSE](LICENSE).
- This project is not affiliated with, endorsed by, or sponsored by YouTube, Google, or any
  other third party mentioned here.

**ข้อจำกัดความรับผิดชอบ:** โปรเจกต์นี้เผยแพร่เฉพาะซอร์สโค้ด สำหรับใช้ส่วนตัวและเพื่อการศึกษาเท่านั้น
ไม่มีการแจกจ่ายเพลง วิดีโอ เนื้อเพลง หรือโมเดล AI ใด ๆ ผู้ใช้ต้องรับผิดชอบการใช้งานของตนเองทั้งหมด
รวมถึงการปฏิบัติตามกฎหมายลิขสิทธิ์และข้อกำหนดการใช้งานของ YouTube
ซอฟต์แวร์นี้ให้ไว้ "ตามสภาพ" โดยไม่มีการรับประกันใด ๆ และผู้พัฒนาไม่รับผิดชอบต่อความเสียหายใด ๆ ที่เกิดจากการใช้งาน

## Credits

Built on these open-source projects (each under its own license):

- [yt-dlp](https://github.com/yt-dlp/yt-dlp) — media download (Unlicense)
- [Demucs](https://github.com/facebookresearch/demucs) — stem separation (MIT)
- [python-audio-separator](https://github.com/nomadkaraoke/python-audio-separator) — RoFormer models (MIT)
- Mel-Band RoFormer vocal and karaoke models by their respective authors (incl. becruily)
- [mlx-whisper](https://github.com/ml-explore/mlx-examples) — lyric timing
- [LRCLIB](https://lrclib.net) — lyrics database
- [FastAPI](https://fastapi.tiangolo.com), [Uvicorn](https://www.uvicorn.org)

## License

Source code: [MIT](LICENSE).
