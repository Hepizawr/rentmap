#!/usr/bin/env bash
# One-step launcher for macOS / Linux:  ./start.sh
set -e
cd "$(dirname "$0")"
PY="$(command -v python3 || command -v python || true)"
if [ -z "$PY" ] || ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then
  echo "Python 3.9 or newer is required. Get it from https://www.python.org/downloads/ and run this again."; exit 1
fi
if [ ! -f .venv/.installed ]; then
  echo "First run: setting things up (about a minute)…"
  "$PY" -m venv .venv
  . .venv/bin/activate
  pip install --quiet --upgrade pip
  pip install --quiet .
  touch .venv/.installed
else
  . .venv/bin/activate
fi
exec rentmap "$@"
