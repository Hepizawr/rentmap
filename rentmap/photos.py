"""Photos of listings are copied to ~/.rentmap/photos/<post_id>/ while you scrape (Facebook's image links
expire), and served only to your own browser. Nothing is sent anywhere."""
import re
from pathlib import Path
from urllib.parse import urlparse

from . import config

MAX_BYTES = 6 * 1024 * 1024
ALLOWED_SUFFIXES = (".fbcdn.net", ".fbsbx.com", ".facebook.com")
_EXT = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/gif": "gif"}
SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
SAFE_NAME = re.compile(r"^\d{1,3}\.(?:jpg|png|webp|gif)$")


def root() -> Path:
    return config.home() / "photos"


def allowed(url: str) -> bool:
    u = urlparse(url)
    return u.scheme == "https" and bool(u.hostname) and u.hostname.endswith(ALLOWED_SUFFIXES)


def existing(post_id: str) -> list:
    d = root() / post_id
    return sorted((p.name for p in d.iterdir() if SAFE_NAME.match(p.name)), key=lambda n: int(n.split(".")[0])) if d.is_dir() else []


def save(post_id: str, urls: list, fetch, limit: int = 10) -> list:
    """Downloads the photos with fetch(url) -> (bytes, content_type) | None. → file names that were saved."""
    if not SAFE_ID.match(post_id or ""):
        return []
    have = existing(post_id)
    if have:
        return have
    d, names = root() / post_id, []
    for url in urls[:limit]:
        if not allowed(url):
            continue
        got = fetch(url)
        if not got:
            continue
        body, ctype = got
        ext = _EXT.get((ctype or "").split(";")[0].strip().lower())
        if not ext or not body or len(body) > MAX_BYTES:
            continue
        d.mkdir(parents=True, exist_ok=True)
        name = f"{len(names) + 1}.{ext}"
        (d / name).write_bytes(body)
        names.append(name)
    return names


def path_for(post_id: str, name: str):
    if not (SAFE_ID.match(post_id or "") and SAFE_NAME.match(name or "")):
        return None
    p = root() / post_id / name
    return p if p.is_file() else None
