#!/usr/bin/env python3
"""Transparency audit — run it yourself:  python scripts/audit.py

Prints everything in the code that could matter for trust: every place the app can talk to the
network, every subprocess call, every use of dynamic code execution, the bundled third-party
files and the dependency list. Exit code 1 if anything unexpected shows up.
"""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "rentmap"

# Every host the app is allowed to contact, and why. Anything else fails the audit.
ALLOWED_HOSTS = {
    "nominatim.openstreetmap.org": "geocoding: address text + city (cached)",
    "tile.openstreetmap.org": "map tiles (what any web map does)",
    "server.arcgisonline.com": "optional map styles: Light / Dark / Satellite tiles",
    "tile.opentopomap.org": "optional map style: Terrain tiles",
    "www.facebook.com": "the site you scrape, in YOUR browser session",
    "api.anthropic.com": "ONLY if you enable the optional LLM parser with Anthropic",
    "api.openai.com": "ONLY if you enable the optional LLM parser with OpenAI",
    "www.google.com": "a plain link in the popup (opens only when you click it)",
    "127.0.0.1": "the local server", "localhost": "the local server",
    "leafletjs.com": "comment only",
    "www.w3.org": "SVG namespace string inside an inline icon; never fetched",
}
BANNED = [r"\beval\(", r"\bexec\(", r"os\.system", r"shell\s*=\s*True", r"\bpickle\b", r"__import__", r"\bbase64\b",
          r"(?<![\w.])compile\(", r"marshal", r"ctypes", r"socket\.socket", r"\bftplib\b", r"\bsmtplib\b", r"\btelnetlib\b"]
SOURCE = [p for p in PKG.rglob("*") if p.suffix in {".py", ".js", ".html", ".css"} and "vendor" not in p.parts]
problems = 0


def section(t):
    print(f"\n== {t} ==")


section("Outbound hosts referenced in the code")
found = {}
for p in SOURCE:
    for m in re.finditer(r"https?://([A-Za-z0-9.\-{}]+)", p.read_text(encoding="utf-8")):
        host = m.group(1).replace("{s}.", "")
        found.setdefault(host, set()).add(str(p.relative_to(ROOT)))
for host, files in sorted(found.items()):
    why = ALLOWED_HOSTS.get(host)
    flag = "ok " if why else "!! "
    problems += 0 if why else 1
    print(f"  {flag}{host:<32} {why or 'NOT ON THE ALLOW-LIST'}   [{', '.join(sorted(files))}]")

section("Dangerous constructs")
hits = 0
for p in SOURCE:
    for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        for pat in BANNED:
            if re.search(pat, line):
                print(f"  !! {p.relative_to(ROOT)}:{n}: {line.strip()[:100]}")
                hits += 1
print("  none found" if not hits else f"  {hits} hit(s)")
problems += hits

section("Subprocess calls (each one is listed)")
for p in SOURCE:
    for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if "subprocess." in line and "import" not in line:
            print(f"  -> {p.relative_to(ROOT)}:{n}: {line.strip()[:110]}")

section("Third-party files bundled in the repo")
for f in sorted((PKG / "web" / "vendor").rglob("*.*")):
    if f.suffix in {".js", ".css"}:
        print(f"  {f.relative_to(ROOT)}  sha256={hashlib.sha256(f.read_bytes()).hexdigest()[:20]}…")

section("Python dependencies")
txt = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
print("  " + ", ".join(re.search(r"dependencies = \[(.*?)\]", txt, re.S).group(1).replace('"', "").split(",")))

section("Where your data lives")
print("  ~/.rentmap/  (override with RENTMAP_HOME): rentmap.db, browser-profile/")
print("  The app never reads your Facebook password: you type it into a real browser window.")

print("\nRESULT:", "OK — nothing unexpected" if not problems else f"{problems} problem(s) found")
sys.exit(1 if problems else 0)
