"""Command line: rentmap [serve] | import FILE | scrape --days N | login | groups add URL | install-browser"""
import argparse
import json
import sys
import threading
import webbrowser
from pathlib import Path

from . import __version__, config, db, groups as groups_mod


def _run_job(target) -> int:
    from .jobs import Job
    job = Job("cli")
    seen = 0

    def log(msg, level="info"):
        print(("⚠ " if level != "info" else "") + msg, flush=True)

    job.log = log
    try:
        target(job)
    except KeyboardInterrupt:
        job.stop_event.set()
        return 130
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="rentmap", description="Local rental map built from Facebook groups")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("serve", help="start the map (default)")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument("--no-browser", action="store_true")
    i = sub.add_parser("import", help="import a JSON file in the legacy data_*.json format")
    i.add_argument("file")
    sc = sub.add_parser("scrape", help="scrape the groups from the terminal")
    g = sc.add_mutually_exclusive_group(required=True)
    g.add_argument("--hours", type=float)
    g.add_argument("--days", type=float)
    sub.add_parser("login", help="log in to Facebook (opens a browser window)")
    sub.add_parser("install-browser", help="download Chromium for Playwright")
    ch = sub.add_parser("chrome", help="launch your Chrome with a debugging port (CDP mode)")
    ch.add_argument("--port", type=int, default=9222)
    gr = sub.add_parser("groups", help="manage groups")
    gsub = gr.add_subparsers(dest="gcmd", required=True)
    ga = gsub.add_parser("add"); ga.add_argument("url"); ga.add_argument("--name", default="")
    gsub.add_parser("list")

    argv = sys.argv[1:] if argv is None else list(argv)
    if argv and argv[0].startswith("-") and argv[0] not in ("-h", "--help", "--version"):
        argv.insert(0, "serve")                  # `rentmap --port 9000` == `rentmap serve --port 9000`
    a = ap.parse_args(argv)
    cmd = a.cmd or "serve"

    if cmd == "import":
        items = json.loads(Path(a.file).read_text(encoding="utf-8"))
        added, updated = db.upsert_listings([db.from_legacy(x) for x in items])
        print(f"Added: {added}, updated: {updated}. Database: {config.db_path()}")
        return 0
    if cmd == "groups":
        if a.gcmd == "add":
            try:
                print("Added:", groups_mod.add_group(a.url, a.name)["url"])
            except groups_mod.BadGroupUrl as e:
                print(f"Error: {e}", file=sys.stderr)
                return 1
        else:
            for g_ in groups_mod.list_groups():
                print(f"{'✓' if g_['enabled'] else '✗'} {g_['fb_id']:<20} {g_['name']}")
        return 0
    if cmd == "login":
        from . import pipeline
        return _run_job(pipeline.run_login)
    if cmd == "scrape":
        from . import pipeline
        hours = a.hours if a.hours else a.days * 24
        return _run_job(lambda j: pipeline.run_scrape(j, hours))
    if cmd == "chrome":
        from .scraper.browser import BrowserError, launch_debug_chrome
        try:
            url = launch_debug_chrome(a.port)
        except BrowserError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        db.save_settings({"cdp_url": url})
        print(f"Chrome started. Log in to Facebook in that window. CDP URL saved to settings: {url}")
        return 0
    if cmd == "install-browser":
        from playwright.sync_api import sync_playwright
        from .scraper.browser import ensure_chromium
        with sync_playwright() as p:
            ensure_chromium(p)
        print("Chromium is ready.")
        return 0

    import uvicorn
    from .server import create_app
    port = getattr(a, "port", 8000)
    db.connect().close()
    url = f"http://127.0.0.1:{port}"
    print(f"Map is running at {url}  (Ctrl+C to stop)\nData: {config.home()}")
    if not getattr(a, "no_browser", False):
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        from . import pipeline
        pipeline.reparse_missing_prices()
    except Exception:
        pass                                      # never block the start
    uvicorn.run(create_app(port), host="127.0.0.1", port=port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
