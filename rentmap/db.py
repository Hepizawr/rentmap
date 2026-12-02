"""SQLite: schema, migrations, simple repositories."""
import json
import re
import sqlite3
from datetime import datetime

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS listings (
    post_id        TEXT PRIMARY KEY,
    group_id       TEXT NOT NULL,
    url            TEXT NOT NULL,
    address        TEXT NOT NULL,
    type           TEXT,
    total          REAL,
    currency       TEXT DEFAULT 'EUR',
    price_text     TEXT,
    available_from TEXT,
    note           TEXT,
    lat            REAL,
    lng            REAL,
    approx         INTEGER DEFAULT 0,
    status         TEXT DEFAULT 'new',
    comment        TEXT DEFAULT '',
    first_seen     TEXT NOT NULL,
    updated_at     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS groups (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    fb_id        TEXT UNIQUE NOT NULL,
    name         TEXT DEFAULT '',
    url          TEXT NOT NULL,
    enabled      INTEGER DEFAULT 1,
    last_scraped TEXT
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS geocode_cache (query TEXT PRIMARY KEY, result TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS seen_posts (
    post_id TEXT PRIMARY KEY, text_hash TEXT, is_offer INTEGER, seen_at TEXT
);
CREATE TABLE IF NOT EXISTS scrape_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, started_at TEXT, finished_at TEXT,
    period TEXT, status TEXT, found INTEGER DEFAULT 0, added INTEGER DEFAULT 0,
    updated INTEGER DEFAULT 0, error TEXT
);
"""

# Columns added after the first version (migration for older rentmap.db files)
EXTRA_LISTING_COLUMNS = {
    "raw_text": "TEXT",
    "posted_at": "TEXT",
    "source": "TEXT DEFAULT 'import'",
    "photos": "TEXT",                  # JSON list of file names in ~/.rentmap/photos/<post_id>/
    "photos_more": "INTEGER DEFAULT 0", # photos that Facebook hid behind a "+N" tile
    "viewing_at": "TEXT",              # when the viewing is booked, local time "YYYY-MM-DDTHH:MM"
    "status_at": "TEXT",               # when the status was last changed
    "total_partial": "INTEGER DEFAULT 0",  # 1 = "total" is only the rent; utilities are extra and their amount is not stated
}

STATUSES = {"new", "favorite", "contacted", "viewing", "viewed", "contract", "rejected", "taken"}
VIEWING_AT = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")
_initialised: set = set()


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    path = str(config.db_path())
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    if path not in _initialised:
        conn.executescript(SCHEMA)
        have = {r["name"] for r in conn.execute("PRAGMA table_info(listings)")}
        if "total_eur" in have:                      # older databases: euro-only column
            conn.execute("ALTER TABLE listings RENAME COLUMN total_eur TO total")
            have = {r["name"] for r in conn.execute("PRAGMA table_info(listings)")}
        if "currency" not in have:
            conn.execute("ALTER TABLE listings ADD COLUMN currency TEXT DEFAULT 'EUR'")
            have.add("currency")
        for col, decl in EXTRA_LISTING_COLUMNS.items():
            if col not in have:
                conn.execute(f"ALTER TABLE listings ADD COLUMN {col} {decl}")
        conn.commit()
        _initialised.add(path)
    return conn


# ── settings ─────────────────────────────────────────────────────────────
def get_settings() -> dict:
    s = dict(config.DEFAULT_SETTINGS)
    with connect() as c:
        for r in c.execute("SELECT key, value FROM settings"):
            if r["key"] in s:
                s[r["key"]] = json.loads(r["value"])
    return s


def save_settings(patch: dict) -> dict:
    with connect() as c:
        for k, v in patch.items():
            if k in config.DEFAULT_SETTINGS:
                c.execute("INSERT INTO settings(key,value) VALUES(?,?) "
                          "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, config.dumps(v)))
    return get_settings()


# ── listings ───────────────────────────────────────────────────────────────
def from_legacy(it: dict) -> dict:
    """Legacy data_*.json format (addr/p/g/ll/…) → table columns."""
    pid = str(it["p"])
    ll = it.get("ll") or [None, None]
    return {
        "post_id": pid, "group_id": str(it["g"]),
        "url": it.get("url") or f"https://www.facebook.com/groups/{it['g']}/posts/{pid}/",
        "address": it["addr"], "type": it.get("type"), "total": it.get("total"), "currency": it.get("currency") or "EUR",
        "price_text": it.get("price"), "available_from": it.get("from"), "note": it.get("note"),
        "lat": ll[0], "lng": ll[1], "approx": 1 if it.get("approx") else 0,
        "raw_text": None, "posted_at": None, "source": "import",
    }


_COLS = ["group_id", "url", "address", "type", "total", "currency", "price_text", "available_from",
         "note", "lat", "lng", "approx", "raw_text", "posted_at", "source", "photos", "photos_more", "total_partial"]


def upsert_listings(rows: list) -> tuple:
    """Inserts new listings and updates existing ones. The user's status and comment are never touched."""
    added = updated = 0
    ts = now()
    with connect() as c:
        for r in rows:
            d = {k: r.get(k) for k in _COLS}
            d["post_id"] = r["post_id"]
            d["approx"] = int(bool(d["approx"]))
            d["ts"] = ts
            if c.execute("SELECT 1 FROM listings WHERE post_id=?", (d["post_id"],)).fetchone():
                c.execute(
                    """UPDATE listings SET group_id=:group_id, url=:url, address=:address, type=:type,
                       total=:total, currency=COALESCE(:currency, currency), price_text=:price_text, available_from=:available_from,
                       note=:note, lat=COALESCE(:lat, lat), lng=COALESCE(:lng, lng),
                       approx=CASE WHEN :lat IS NULL THEN approx ELSE :approx END,
                       raw_text=COALESCE(:raw_text, raw_text), posted_at=COALESCE(:posted_at, posted_at),
                       photos=COALESCE(:photos, photos), photos_more=COALESCE(:photos_more, photos_more), total_partial=COALESCE(:total_partial, total_partial),
                       updated_at=:ts WHERE post_id=:post_id""", d)
                updated += 1
            else:
                c.execute(
                    """INSERT INTO listings (post_id, group_id, url, address, type, total, currency, price_text,
                       available_from, note, lat, lng, approx, raw_text, posted_at, source, photos, photos_more, total_partial, first_seen, updated_at)
                       VALUES (:post_id, :group_id, :url, :address, :type, :total, COALESCE(:currency, 'EUR'), :price_text,
                       :available_from, :note, :lat, :lng, :approx, :raw_text, :posted_at, :source, :photos, COALESCE(:photos_more, 0), COALESCE(:total_partial, 0), :ts, :ts)""", d)
                added += 1
    return added, updated


def list_listings() -> list:
    with connect() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT post_id,group_id,url,address,type,total,currency,price_text,available_from,note,lat,lng,"
            "approx,status,status_at,viewing_at,comment,first_seen,updated_at,posted_at,source,photos,photos_more,total_partial FROM listings ORDER BY first_seen DESC")]
    for r in rows:
        try:
            r["photos"] = json.loads(r["photos"]) if r["photos"] else []
        except ValueError:
            r["photos"] = []
        r["photos_more"] = r["photos_more"] or 0
    return rows


def patch_listing(post_id: str, status=None, comment=None, viewing_at=None) -> bool:
    """viewing_at: "YYYY-MM-DDTHH:MM" to book a viewing, "" to clear it, None to leave it alone."""
    sets, vals = [], []
    if status is not None:
        if status not in STATUSES:
            raise ValueError("bad status")
        sets.append("status=?"); vals.append(status)
        sets.append("status_at=?"); vals.append(now())
    if viewing_at is not None:
        if viewing_at and not VIEWING_AT.match(str(viewing_at)):
            raise ValueError("bad viewing date")
        sets.append("viewing_at=?"); vals.append(viewing_at or None)
    if comment is not None:
        sets.append("comment=?"); vals.append(str(comment)[:2000])
    if not sets:
        raise ValueError("nothing to update")
    with connect() as c:
        return c.execute(f"UPDATE listings SET {', '.join(sets)} WHERE post_id=?", (*vals, post_id)).rowcount > 0


# ── seen_posts ───────────────────────────────────────────────────────────────
def seen_hash(post_id: str):
    with connect() as c:
        r = c.execute("SELECT text_hash FROM seen_posts WHERE post_id=?", (post_id,)).fetchone()
    return r["text_hash"] if r else None


def mark_seen(post_id: str, text_hash: str, is_offer: bool):
    with connect() as c:
        c.execute("INSERT INTO seen_posts(post_id,text_hash,is_offer,seen_at) VALUES(?,?,?,?) "
                  "ON CONFLICT(post_id) DO UPDATE SET text_hash=excluded.text_hash, "
                  "is_offer=excluded.is_offer, seen_at=excluded.seen_at",
                  (post_id, text_hash, int(is_offer), now()))


# ── runs ──────────────────────────────────────────────────────────────────
def start_run(period: str) -> int:
    with connect() as c:
        return c.execute("INSERT INTO scrape_runs(started_at,period,status) VALUES(?,?,'running')",
                         (now(), period)).lastrowid


def finish_run(run_id: int, status: str, found=0, added=0, updated=0, error=None):
    with connect() as c:
        c.execute("UPDATE scrape_runs SET finished_at=?, status=?, found=?, added=?, updated=?, error=? WHERE id=?",
                  (now(), status, found, added, updated, error, run_id))
