#!/bin/zsh
# สร้าง "Lamai Karaoke.app" แล้วติดตั้งไว้ในโฟลเดอร์ Applications
#   ./mac/build.sh            สร้าง + ติดตั้ง
#   ./mac/build.sh --no-install   สร้างไว้ที่ mac/build/ อย่างเดียว
# แอปจำที่อยู่โฟลเดอร์โปรเจกต์นี้ไว้ ถ้าย้ายโฟลเดอร์ต้องสร้างใหม่
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
PROJECT="$PWD"
NAME="Lamai Karaoke"
OUT="mac/build/$NAME.app"
command -v swiftc >/dev/null || { echo "ต้องติดตั้ง Command Line Tools ก่อน: xcode-select --install"; exit 1; }

echo "• เตรียมไลบรารี Python"
uv sync -q

echo "• สร้างไอคอน"
TMP=$(mktemp -d)
qlmanage -t -s 1024 -o "$TMP" static/logo.svg >/dev/null 2>&1
SET="$TMP/AppIcon.iconset"; mkdir -p "$SET"
for s in 16 32 128 256 512; do
  sips -z $s $s "$TMP/logo.svg.png" --out "$SET/icon_${s}x${s}.png" >/dev/null
  sips -z $((s*2)) $((s*2)) "$TMP/logo.svg.png" --out "$SET/icon_${s}x${s}@2x.png" >/dev/null
done

echo "• คอมไพล์แอป"
rm -rf "$OUT"; mkdir -p "$OUT/Contents/MacOS" "$OUT/Contents/Resources"
iconutil -c icns "$SET" -o "$OUT/Contents/Resources/AppIcon.icns"
swiftc -O -swift-version 5 -target arm64-apple-macos13.0 \
  -framework Cocoa -framework WebKit -framework ServiceManagement \
  mac/LamaiKaraoke.swift -o "$OUT/Contents/MacOS/LamaiKaraoke"
VERSION=$(date +%Y.%m.%d)
cat > "$OUT/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>$NAME</string>
  <key>CFBundleDisplayName</key><string>$NAME</string>
  <key>CFBundleIdentifier</key><string>local.lamai.karaoke</string>
  <key>CFBundleExecutable</key><string>LamaiKaraoke</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$VERSION</string>
  <key>CFBundleVersion</key><string>$VERSION</string>
  <key>LSMinimumSystemVersion</key><string>13.0</string>
  <key>LSApplicationCategoryType</key><string>public.app-category.music</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
  <key>NSMicrophoneUsageDescription</key><string>ไกด์อัตโนมัติฟังว่ากำลังร้องอยู่ไหม ถ้าเงียบไปจะเปิดเสียงร้องต้นฉบับช่วย (ไม่บันทึกเสียง)</string>
  <key>LKProjectDir</key><string>$PROJECT</string>
</dict></plist>
PLIST
codesign --force --deep --sign - "$OUT" >/dev/null 2>&1   # ลงชื่อแบบเครื่องนี้ (ad-hoc)
rm -rf "$TMP"
echo "• สร้างเสร็จ: $OUT"

if [[ "${1:-}" != "--no-install" ]]; then
  DEST=/Applications; [ -w "$DEST" ] || DEST="$HOME/Applications"
  mkdir -p "$DEST"
  rm -rf "$DEST/$NAME.app"
  cp -R "$OUT" "$DEST/"
  echo "• ติดตั้งแล้ว: $DEST/$NAME.app  (เปิดจาก Launchpad / Spotlight / Dock ได้เลย)"
fi
