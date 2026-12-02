#!/usr/bin/env bash
# rentmap launcher for macOS / Linux. Downloads the app into ~/rentmap (first run only),
# sets it up and opens it in your browser. Safe to run again any time.
APP="$HOME/rentmap"
URL="https://github.com/boychukmk/rentmap/archive/refs/heads/main.zip"
pause() { echo; read -r -p "Press Enter to close…" _; }
fail() { echo; echo "✖ $1"; pause; exit 1; }

echo "== rentmap =="
if [ ! -f "$APP/start.sh" ]; then
  echo "Downloading rentmap into $APP …"
  TMP="$(mktemp -d)"
  curl -fsSL "$URL" -o "$TMP/rentmap.zip" || fail "Download failed. Check your internet connection."
  unzip -q "$TMP/rentmap.zip" -d "$TMP" || fail "Could not unzip the download."
  mv "$TMP"/rentmap-main "$APP" || fail "Could not create $APP."
  rm -rf "$TMP"
fi
cd "$APP" || fail "Cannot open $APP."
chmod +x start.sh
PY="$(command -v python3 || true)"
if [ -z "$PY" ] || ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then
  open "https://www.python.org/downloads/" 2>/dev/null || xdg-open "https://www.python.org/downloads/" 2>/dev/null
  fail "Python 3.9 or newer is required. I opened the download page — install it, then run this file again."
fi
./start.sh || { pause; exit 1; }
