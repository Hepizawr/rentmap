#!/usr/bin/env bash
# rentmap installer for macOS / Linux.  Usage:  curl -fsSL https://github.com/boychukmk/rentmap/releases/latest/download/install.sh | bash
# What it does: installs "uv" (a small tool that brings its own Python) if missing, installs rentmap from
# GitHub with it, puts a launcher on your Desktop, and starts the app. Nothing else on your system is touched.
set -e
SRC="https://github.com/boychukmk/rentmap/archive/refs/heads/main.zip"
export PATH="$HOME/.local/bin:$PATH"
echo "== rentmap =="
if ! command -v uv >/dev/null 2>&1; then
  echo "Step 1/2: installing uv (a small Python manager, from astral.sh)…"
  curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null
  export PATH="$HOME/.local/bin:$PATH"
fi
echo "Step 2/2: installing rentmap (about a minute the first time)…"
uv tool install --quiet --force --python 3.12 "$SRC"
BIN="$(uv tool dir --bin)"

# A launcher created here is not "downloaded from the internet", so macOS opens it with a plain double-click.
if [ "$(uname)" = "Darwin" ] && [ -d "$HOME/Desktop" ]; then
  L="$HOME/Desktop/rentmap.command"
  printf '#!/bin/bash\nexport PATH="%s:$PATH"\nexec rentmap\n' "$BIN" > "$L" && chmod +x "$L" \
    && echo "Added a 'rentmap' launcher to your Desktop — double-click it next time."
fi
echo; echo "Starting rentmap — your browser will open. Keep this window open while you use it (close it to stop)."
exec "$BIN/rentmap"
