#!/usr/bin/env bash
# Rebuilds the one-file launchers served from the landing page (docs/download/).
# Zips keep the executable bit, which a raw browser download of a .command/.sh would lose.
set -e
cd "$(dirname "$0")/.."
chmod +x launchers/rentmap-mac.command launchers/rentmap-unix.sh
rm -f docs/download/*.zip docs/download/*.bat
(cd launchers && zip -q -X ../docs/download/rentmap-mac.zip rentmap-mac.command \
              && zip -q -X ../docs/download/rentmap-linux.zip rentmap-unix.sh)
cp launchers/rentmap-windows.bat docs/download/rentmap-windows.bat
ls -l docs/download
