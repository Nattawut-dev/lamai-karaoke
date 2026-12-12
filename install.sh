#!/bin/zsh
# Lamai Karaoke installer (macOS, Apple Silicon)
#
#   zsh -c "$(curl -fsSL https://raw.githubusercontent.com/Nattawut-dev/lamai-karaoke/main/install.sh)"
#
# Re-run the same command to update.
# Options (environment variables):
#   LAMAI_DIR=<path>   install location (default: ~/lamai-karaoke)
#   LAMAI_NO_APP=1     don't build/install "Lamai Karaoke.app" (use ./start.sh instead)
set -euo pipefail

REPO="${LAMAI_REPO:-https://github.com/Nattawut-dev/lamai-karaoke.git}"
DIR="${LAMAI_DIR:-$HOME/lamai-karaoke}"

say()  { print -P "%F{magenta}==>%f %B${*//\%/%%}%b"; }
ok()   { print -P "  %F{green}✓%f ${*//\%/%%}"; }
die()  { print -P "%F{red}✗ ${*//\%/%%}%f" >&2; exit 1; }

say "Lamai Karaoke installer"

# 1. System check ----------------------------------------------------------------
[[ "$(uname -s)" == Darwin ]] || die "macOS only. See README → Windows / Linux."
[[ "$(uname -m)" == arm64 ]] || die "Requires a Mac with Apple Silicon (M1 or newer). Intel Macs are not supported."
MACOS_MAJOR=$(sw_vers -productVersion | cut -d. -f1)
(( MACOS_MAJOR >= 14 )) || die "Requires macOS 14 (Sonoma) or newer. You have $(sw_vers -productVersion)."
RAM_GB=$(( $(sysctl -n hw.memsize) / 1024 / 1024 / 1024 ))
FREE_GB=$(df -g "$HOME" | awk 'NR==2 {print $4}')
ok "macOS $(sw_vers -productVersion), Apple Silicon, ${RAM_GB} GB RAM, ${FREE_GB} GB free"
(( RAM_GB >= 16 )) || print -P "  %F{yellow}!%f Less than 16 GB RAM: separation may be slow. Pick the \"RoFormer\" model in the Library tab."
(( FREE_GB >= 10 )) || die "Need at least 10 GB free disk space (Python packages + AI models + song library)."

# 2. Xcode Command Line Tools (git, swiftc) -------------------------------------
if ! xcode-select -p >/dev/null 2>&1; then
  say "Installing Xcode Command Line Tools (a system dialog will appear)"
  xcode-select --install >/dev/null 2>&1 || true
  print "  Click \"Install\" in the dialog. Waiting until it finishes..."
  until xcode-select -p >/dev/null 2>&1; do sleep 10; done
fi
ok "Command Line Tools"

# 3. Homebrew, uv, ffmpeg -------------------------------------------------------
if ! command -v brew >/dev/null 2>&1; then
  if [[ -x /opt/homebrew/bin/brew ]]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
  else
    say "Installing Homebrew (it will ask for your Mac password)"
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    eval "$(/opt/homebrew/bin/brew shellenv)"
  fi
fi
ok "Homebrew"
for pkg in uv ffmpeg; do
  if ! command -v "$pkg" >/dev/null 2>&1; then
    say "Installing $pkg"
    brew install "$pkg"
  fi
  ok "$pkg"
done

# 4. Download / update the project ----------------------------------------------
if [[ -d "$DIR/.git" ]]; then
  say "Updating $DIR"
  git -C "$DIR" checkout -q -- uv.lock 2>/dev/null || true  # undo the local yt-dlp bump from the last install
  git -C "$DIR" pull --ff-only
elif [[ -e "$DIR" ]]; then
  die "$DIR already exists and is not a Lamai Karaoke checkout. Move it away or set LAMAI_DIR."
else
  say "Downloading to $DIR"
  git clone --depth 1 "$REPO" "$DIR"
fi
ok "Project files"

# 5. Python environment ----------------------------------------------------------
say "Installing Python packages (first time: a few minutes, ~1.5 GB)"
cd "$DIR"
# YouTube changes often: always use the newest yt-dlp (only touches uv.lock in this checkout)
uv lock -q --upgrade-package yt-dlp
uv sync -q
ok "Python packages"

# 6. Mac app -------------------------------------------------------------------
APP=""
if [[ "${LAMAI_NO_APP:-}" != 1 ]]; then
  say "Building Lamai Karaoke.app"
  ./mac/build.sh
  for d in /Applications "$HOME/Applications"; do
    [[ -d "$d/Lamai Karaoke.app" ]] && APP="$d/Lamai Karaoke.app" && break
  done
fi

say "Done!"
if [[ -n "$APP" ]]; then
  print "  Open \"Lamai Karaoke\" from Launchpad / Applications ($APP)"
fi
print "  Or run:  cd \"$DIR\" && ./start.sh   → http://localhost:8765"
print "  The first song downloads AI models (~3 GB) once, so it takes a few extra minutes."
print "  To update later, run the same install command again."
