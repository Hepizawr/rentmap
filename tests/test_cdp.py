"""CDP mode: attaching to a browser the user has already started."""
import socket
import subprocess
import time

import httpx
import pytest
from playwright.sync_api import sync_playwright

from rentmap.scraper import browser


def test_connects_to_running_browser(tmp_path):
    with sync_playwright() as p:
        exe = p.chromium.executable_path
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    proc = subprocess.Popen([exe, f"--remote-debugging-port={port}", f"--user-data-dir={tmp_path}/p", "--headless=new",
                             "--no-sandbox", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                httpx.get(f"http://127.0.0.1:{port}/json/version", timeout=1); break
            except Exception:
                time.sleep(0.2)
        else:
            pytest.skip("test browser did not start")
        with browser.open_context({"cdp_url": f"http://127.0.0.1:{port}"}) as ctx:
            pg = ctx.new_page(); pg.goto("data:text/html,<title>hi</title>")
            assert pg.title() == "hi"
            assert browser.is_logged_in(ctx) is False
            ctx.add_cookies([{"name": "c_user", "value": "1", "domain": ".facebook.com", "path": "/"}])
            assert browser.is_logged_in(ctx) is True
    finally:
        proc.terminate()


def test_cdp_unreachable_gives_helpful_error():
    with pytest.raises(browser.BrowserError, match="remote-debugging-port"):
        with browser.open_context({"cdp_url": "http://127.0.0.1:1"}):
            pass


def test_browser_channel_selection(monkeypatch):
    from rentmap.scraper import browser
    monkeypatch.setattr(browser, "detect_channel", lambda: "chrome")
    assert browser.pick_channel({"browser_channel": ""}) == "chrome"          # automatic: use what is installed
    assert browser.pick_channel({"browser_channel": "chromium"}) is None      # forced built-in Chromium
    assert browser.pick_channel({"browser_channel": "msedge"}) == "msedge"
    monkeypatch.setattr(browser, "detect_channel", lambda: None)
    assert browser.pick_channel({}) is None                                   # nothing installed: download Chromium
