# Lamai Karaoke

Personal karaoke app for macOS. Search a song on YouTube, and an AI model separates it into stems
(lead vocals, backing vocals, drums, bass, guitar, piano, other) so you can adjust each one live —
sing karaoke, keep a guide vocal, or practice an instrument. Lyrics are synced automatically.

คาราโอเกะส่วนตัวบน Mac: ค้นเพลงจาก YouTube แล้วใช้ AI แยกเสียงร้องและเครื่องดนตรีออกเป็นช่อง ๆ ปรับระดับได้ระหว่างเล่น

## Requirements

- Mac with **Apple Silicon (M1 or newer)** running **macOS 14 Sonoma or newer**
- At least **10 GB free disk space** and an internet connection
- Everything else (Homebrew, uv, ffmpeg, Python, AI models) is installed automatically by the installer below

## Hardware limitations / ข้อจำกัดด้านอุปกรณ์

Stem separation runs AI models locally on the Mac's GPU, so it is heavy.

| | Requirement | Notes |
|---|---|---|
| Chip | **Apple Silicon (M1 or newer)** | Uses the GPU via PyTorch MPS. **Intel Macs are not supported** (current PyTorch has no Intel Mac builds). |
| macOS | **14 Sonoma or newer** | Required by PyTorch. |
| Memory | **16 GB RAM recommended** | Separation uses ~4 GB GPU memory plus ~1.6 GB for Whisper. 8 GB Macs are untested and will likely swap or be slow. |
| Disk | **~10 GB total** | Python packages ~1.5 GB + separation models ~2.6 GB + Whisper ~1.6 GB (`~/.cache/huggingface`). Each 5-min song ≈ 110 MB; library is capped at 5 GB by default (`KARAOKE_MAX_GB`). |
| Speed | Tested on Apple M5 / 16 GB only | Default model separates ~1.5× faster than real time; playback starts after ~6 s. Older chips will be slower — if separation can't keep up, pick the faster "RoFormer" model in the Library tab. |

- แอปนี้ประมวลผล AI บนเครื่องทั้งหมด ต้องใช้ **Mac ชิป Apple Silicon (M1 ขึ้นไป)** และแนะนำ **RAM 16 GB**
- ต้องเป็น **macOS 14 (Sonoma) ขึ้นไป** · **Mac ชิป Intel ใช้ไม่ได้** (PyTorch รุ่นที่ใช้ไม่มีเวอร์ชันสำหรับ Intel)
- ทดสอบแล้วเฉพาะ Apple M5 / RAM 16 GB เครื่องรุ่นเก่ากว่าอาจแยกเสียงไม่ทันเล่น ให้เลือกโมเดล "RoFormer" ที่เร็วกว่าในแท็บคลังเพลง

## Windows / Linux

**This project currently supports macOS only. There is no official Windows or Linux version, and none is planned.**
You are welcome to port it yourself (fork it — the MIT license allows this). Main things to change:

- `start.sh` and `mac/` (Dock app in Swift) are macOS-only → write a `.bat`/PowerShell launcher or use `uv run uvicorn server.app:app --port 8765`
- `mlx-whisper` is Apple-only → replace with e.g. `faster-whisper` or `openai-whisper` (or disable with `KARAOKE_WHISPER=""`)
- GPU: change the device selection in `server/engine.py` from `mps` to `cuda` for NVIDIA GPUs
- Tailscale binary path in `server/app.py` / `start.sh`

ตอนนี้รองรับเฉพาะ **macOS** เท่านั้น ไม่มีแผนทำเวอร์ชัน Windows/Linux ถ้าต้องการ สามารถ fork ไปพัฒนาต่อเองได้ตามสัญญาอนุญาต MIT (ดูรายการที่ต้องแก้ด้านบน)

## Install / ติดตั้ง

Open **Terminal** (Spotlight → type "Terminal"), paste this line, and press Enter:

เปิดแอป **Terminal** (กด ⌘ + Space พิมพ์ "Terminal") วางคำสั่งนี้แล้วกด Enter:

```bash
zsh -c "$(curl -fsSL https://raw.githubusercontent.com/Nattawut-dev/lamai-karaoke/main/install.sh)"
```

The installer ([install.sh](install.sh)):

1. Checks your Mac (Apple Silicon, macOS 14+, RAM, disk space)
2. Installs Xcode Command Line Tools, Homebrew, uv and ffmpeg — only if missing (Homebrew asks for your Mac password)
3. Downloads the project to `~/lamai-karaoke` and installs Python packages (~1.5 GB)
4. Builds **Lamai Karaoke.app** into Applications

Then open **Lamai Karaoke** from Launchpad. The first song downloads the AI models (~3 GB) once, so it takes a few extra minutes.

ตัวติดตั้งจะเช็กเครื่อง → ติดตั้งเครื่องมือที่ยังไม่มี (Homebrew จะขอรหัสผ่านเครื่อง) → ดาวน์โหลดโปรเจกต์ไว้ที่ `~/lamai-karaoke` → สร้างแอป **Lamai Karaoke** ใน Applications
เสร็จแล้วเปิดจาก Launchpad ได้เลย เพลงแรกจะดาวน์โหลดโมเดล AI (~3 GB) ครั้งเดียว จะช้ากว่าปกติสักพัก

> Why not a .dmg? The app runs AI models with Python and needs yt-dlp updates often, so it is built on your own Mac instead. No Apple developer signing needed, and macOS won't block it.

### Update / อัปเดต

Run the same install command again (this also updates yt-dlp to the newest version). / รันคำสั่งติดตั้งเดิมซ้ำ (อัปเดต yt-dlp ให้ด้วย)

If YouTube downloads stop working, running the install command again usually fixes it.
Or update yt-dlp only: `cd ~/lamai-karaoke && uv lock --upgrade-package yt-dlp && uv sync`

### Run without the app / เปิดด้วย Terminal

```bash
cd ~/lamai-karaoke && ./start.sh      # opens http://localhost:8765
```

### Manual install (developers)

```bash
brew install uv ffmpeg
git clone https://github.com/Nattawut-dev/lamai-karaoke.git && cd lamai-karaoke
./start.sh              # or ./mac/build.sh to build the app
```

Installer options: `LAMAI_DIR=<path>` (install location), `LAMAI_NO_APP=1` (skip building the app).

### Uninstall / ถอนการติดตั้ง

```bash
rm -rf ~/lamai-karaoke "/Applications/Lamai Karaoke.app" "$HOME/Applications/Lamai Karaoke.app" "$HOME/Library/Logs/Lamai Karaoke"
rm -rf ~/.cache/huggingface/hub/models--mlx-community--whisper-large-v3-turbo   # Whisper model
rm -rf ~/.cache/torch/hub/checkpoints   # Demucs models (shared with other PyTorch apps — skip if unsure)
```

This deletes the app, songs library and AI models. Homebrew, uv and ffmpeg are left installed (`brew uninstall uv ffmpeg` to remove).
ลบแอป คลังเพลง และโมเดลทั้งหมด ส่วน Homebrew/uv/ffmpeg ยังอยู่ (ลบด้วย `brew uninstall uv ffmpeg`)

### Network / ความปลอดภัยเครือข่าย

By default the server only answers requests from this Mac and from your own Tailscale devices.
Home Wi‑Fi access is opt‑in (`KARAOKE_ALLOW_LAN=1`). Do not expose it to the public internet.

## Basic usage / วิธีใช้งานเบื้องต้น

1. **Search** — type a song name or paste a YouTube link in the search box. / พิมพ์ชื่อเพลงหรือวางลิงก์ YouTube ในช่องค้นหา
2. **Play** — click a result. Playback starts after a few seconds while the rest of the song is separated in the background. Songs are saved in the library, so next time they play instantly. / กดเลือกเพลง รอไม่กี่วินาทีก็เริ่มเล่น ส่วนที่เหลือแยกเสียงไปพร้อมกัน เพลงที่เคยเปิดจะเก็บในคลัง เปิดครั้งหน้าเล่นได้ทันที
3. **Mix** — adjust each stem (lead vocals, backing vocals, drums, bass, guitar, piano, other) with its slider, Mute/Solo, or pick a preset: *Karaoke* (removes lead vocals, keeps backing vocals), *No vocals*, *Guide vocal*, *Drum / Guitar / Bass practice*, *Original*. / ปรับเสียงแต่ละช่องด้วยแถบเลื่อน ปุ่ม Mute/Solo หรือเลือกพรีเซ็ต เช่น คาราโอเกะ (ตัดนักร้องหลัก เก็บคอรัส) ไกด์ร้อง ซ้อมกลอง/กีตาร์/เบส
4. **Key & speed** — change key ±6 semitones or speed 0.80–1.20× without restarting the song. / ปรับคีย์ ±6 ครึ่งเสียง และความเร็ว 0.80–1.20× ได้ระหว่างเล่น
5. **Lyrics** — synced lyrics appear automatically (from LRCLIB, timed by AI). If timing is off, click the line currently being sung to re-sync. If no lyrics are found, search for them manually. / เนื้อเพลงขึ้นเองและวิ่งตามจังหวะ ถ้าไม่ตรงให้คลิกบรรทัดที่กำลังร้องเพื่อตั้งจังหวะใหม่ ถ้าไม่เจอเนื้อให้พิมพ์ค้นหาเอง
6. **Queue** — press **+ คิว** on any song to queue it; songs play one after another and the next one is prepared in advance. Enter a singer name to show whose turn is next. / กด **+ คิว** เพื่อต่อคิว เพลงจะเล่นต่อกันเอง ใส่ชื่อผู้ร้องได้ จะขึ้นบนจอว่าถึงคิวใคร
7. **Phone remote** — click the QR button and scan it with your phone to search, queue, and control the mixer from your phone. Works via Tailscale (default) or home Wi‑Fi. / กดปุ่ม QR แล้วสแกนด้วยมือถือ ใช้มือถือเป็นรีโมตค้นเพลง ต่อคิว และปรับเสียงได้ (ผ่าน Tailscale หรือ Wi‑Fi บ้าน)

Other features: auto guide (uses the mic to bring back the original vocal when you stop singing), favorites, dark/light theme, Thai/German UI, and model selection at the bottom of the Library tab.
ฟีเจอร์อื่น: ไกด์อัตโนมัติ (ใช้ไมค์ฟัง ถ้าเงียบจะเปิดเสียงร้องต้นฉบับช่วย) · เพลงโปรด · ธีมมืด/สว่าง · ภาษาไทย/เยอรมัน · เลือกโมเดลแยกเสียงได้ท้ายแท็บคลังเพลง

### Tips / ปัญหาที่พบบ่อย

- **No sound on first open** — click anywhere on the page once (browsers block audio until you interact). / ไม่มีเสียง: คลิกที่หน้าเว็บหนึ่งครั้ง
- **YouTube downloads fail** — update yt-dlp: `uv lock --upgrade-package yt-dlp && uv sync`. / ดึงเพลงไม่ได้: อัปเดต yt-dlp ด้วยคำสั่งนี้
- **Separation can't keep up** — switch to the faster "RoFormer" model in the Library tab. / แยกเสียงไม่ทัน: เปลี่ยนเป็นโมเดล "RoFormer"
- Thai lyrics coverage on LRCLIB is limited; karaoke videos with on-screen lyrics work well as an alternative. / เนื้อเพลงไทยใน LRCLIB ยังไม่ครบ ใช้วิดีโอคาราโอเกะที่มีเนื้อบนจอแทนได้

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
