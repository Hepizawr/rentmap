"""Paths and settings. All user data lives in ~/.rentmap (or $RENTMAP_HOME)."""
import json
import os
from pathlib import Path


def home() -> Path:
    p = Path(os.environ.get("RENTMAP_HOME") or Path.home() / ".rentmap")
    p.mkdir(parents=True, exist_ok=True)
    return p


def db_path() -> Path:
    return home() / "rentmap.db"


def profile_dir() -> Path:
    return home() / "browser-profile"


PARSER_VERSION = 2          # bump when the rules parser improves: already-seen posts are then re-read once

DEFAULT_SETTINGS = {
    # City / geocoding
    "city": "",                        # chosen on first run (welcome dialog)
    "country_code": "",
    # Languages used to recognise posts: "auto" (from the country + English), "all", or e.g. "de,fr,en"
    "languages": "auto",
    # Parser: "rules" (no network, no keys) or "llm" (optional)
    "parser": "rules",
    "llm_provider": "ollama",          # ollama | anthropic | openai
    "llm_model": "",
    "llm_base_url": "",
    "llm_api_key": "",
    # Browser
    "headless": False,                 # a visible window looks less suspicious to Facebook
    "browser_channel": "",             # "" = Playwright Chromium; "chrome" = installed Chrome
    "cdp_url": "",                     # e.g. http://127.0.0.1:9222 — attach to an already running Chrome
    "ui_locale": "en-US",
    # Scraper politeness
    "max_posts_per_group": 150,
    "scroll_pause_min": 1.5,
    "scroll_pause_max": 3.5,
    "group_pause_min": 5.0,
    "group_pause_max": 12.0,
    "old_streak_stop": 4,
    # Internal
    "fb_logged_in": False,
    "city_center": None,               # [lat, lng], filled in by the geocoder
    "city_bbox": None,                 # [south, north, west, east]
}

SECRET_KEYS = {"llm_api_key"}


def public_settings(s: dict) -> dict:
    """Settings for the UI: secrets are never returned, only whether they are set."""
    from .parsers.lexicon import country_info, currency_limits, resolve_languages
    out = {k: v for k, v in s.items() if k not in SECRET_KEYS}
    _, curs = country_info(s.get("country_code"))
    out["detected"] = {"languages": resolve_languages(s.get("country_code"), s.get("languages")),
                       "currency": (curs or ["EUR"])[0], "limits": currency_limits((curs or ["EUR"])[0])}
    for k in SECRET_KEYS:
        out[k + "_set"] = bool(s.get(k))
    return out


def dumps(v) -> str:
    return json.dumps(v, ensure_ascii=False)
