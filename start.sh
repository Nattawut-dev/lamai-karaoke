#!/bin/zsh
# เปิด Lamai Karaoke: ./start.sh
#   บน Mac:            http://localhost:8765
#   มือถือผ่าน Tailscale: http://<IP Tailscale ของ Mac>:8765
#   มือถือผ่าน Wi-Fi บ้าน: เลือก "Wi-Fi บ้าน" ในหน้า QR (หรือ KARAOKE_ALLOW_LAN=1 ./start.sh ให้เปิดตลอด)
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
command -v uv >/dev/null || { echo "ต้องติดตั้ง uv ก่อน: brew install uv"; exit 1; }
command -v ffmpeg >/dev/null || { echo "ต้องติดตั้ง ffmpeg ก่อน: brew install ffmpeg"; exit 1; }
PORT=${PORT:-8765}
uv sync -q

TS=/Applications/Tailscale.app/Contents/MacOS/Tailscale
TS_IP=$([ -x "$TS" ] && "$TS" ip -4 2>/dev/null | head -1)
echo "Lamai Karaoke"
echo "  บน Mac:   http://localhost:$PORT"
[ -n "$TS_IP" ] && echo "  มือถือ:    http://$TS_IP:$PORT  (ต้องเปิด Tailscale บนมือถือ)"

(sleep 2 && open "http://localhost:$PORT") &
exec uv run uvicorn server.app:app --host 0.0.0.0 --port "$PORT"
