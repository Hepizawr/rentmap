"""Browser session. The person logs in themselves in a visible window — we never see the password.
The session (cookies) lives only in the local profile ~/.rentmap/browser-profile.

Modes:
  • default ("auto") — your installed Google Chrome or Microsoft Edge if there is one (with a separate profile of
    its own, so your normal browsing is untouched), otherwise a downloaded Chromium;
  • browser_channel="chromium" — always the downloaded Chromium; "chrome" / "msedge" — force one;
  • cdp_url="http://127.0.0.1:9222" — attach to an already running Chrome that you are logged in to
    (the same browser and cookies — the way an assistant driving your own Chrome would work).
"""
import os
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from .. import config

LOGIN_URL = "https://www.facebook.com/login"
LOGIN_TIMEOUT = 600


class BrowserError(RuntimeError):
    pass


def _exists(path: str) -> bool:
    return bool(path) and os.path.exists(path)


def detect_channel() -> "str | None":
    """'chrome' / 'msedge' when that browser is installed, else None."""
    home = os.path.expanduser("~")
    if sys.platform == "darwin":
        apps = [("chrome", "Google Chrome.app"), ("msedge", "Microsoft Edge.app")]
        for ch, app in apps:
            if _exists(f"/Applications/{app}") or _exists(f"{home}/Applications/{app}"):
                return ch
    elif sys.platform.startswith("win"):
        roots = [os.environ.get(k, "") for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
        for ch, rel in (("chrome", r"Google\Chrome\Application\chrome.exe"), ("msedge", r"Microsoft\Edge\Application\msedge.exe")):
            if any(_exists(os.path.join(r, rel)) for r in roots if r):
                return ch
    else:
        for ch, names in (("chrome", ("google-chrome", "google-chrome-stable")), ("msedge", ("microsoft-edge", "microsoft-edge-stable"))):
            if any(shutil.which(n) for n in names):
                return ch
    return None


def pick_channel(settings: dict) -> "str | None":
    """The Playwright channel to launch. None = the downloaded Chromium."""
    ch = (settings.get("browser_channel") or "").strip().lower()
    if ch == "chromium":
        return None
    return ch or detect_channel()


def ensure_chromium(playwright, log=print):
    """Downloads Chromium on first use if it is not installed yet."""
    from pathlib import Path
    try:
        if Path(playwright.chromium.executable_path).exists():
            return
    except Exception:
        pass
    log("Downloading Chromium (one-time, ~150 MB)…")
    r = subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], capture_output=True, text=True)
    if r.returncode != 0:
        raise BrowserError("Could not install Chromium: " + (r.stderr or r.stdout)[-400:])


@contextmanager
def open_context(settings: dict, headless=None, log=print):
    """Browser context with the user's session."""
    headless = settings.get("headless", False) if headless is None else headless
    with sync_playwright() as p:
        cdp = (settings.get("cdp_url") or "").strip()
        if cdp:
            try:
                browser = p.chromium.connect_over_cdp(cdp)
            except PlaywrightError as e:
                raise BrowserError(
                    f"Could not connect to Chrome at {cdp}. Start Chrome with "
                    f"--remote-debugging-port=9222 (see README). {str(e)[:150]}")
            ctx = browser.contexts[0] if browser.contexts else browser.new_context()
            try:
                yield ctx
            finally:
                browser.close()           # for CDP this only disconnects; the user's Chrome stays open
            return
        channel = pick_channel(settings)
        if not channel:
            ensure_chromium(p, log)
        try:
            ctx = p.chromium.launch_persistent_context(
                str(config.profile_dir()), headless=headless, channel=channel,
                chromium_sandbox=True,       # Playwright disables the sandbox by default, which makes Chrome show a warning bar
                viewport={"width": 1280, "height": 900}, locale=settings.get("ui_locale") or "en-US",
                # no "allow notifications?" bubbles — the app never needs any browser permission
                args=["--disable-notifications", "--deny-permission-prompts"])
        except PlaywrightError as e:
            msg = str(e)
            if "ProcessSingleton" in msg or "profile" in msg.lower() and "in use" in msg.lower():
                raise BrowserError("The browser profile is already in use. Close the Facebook window and try again.")
            raise BrowserError(msg[:300])
        try:
            yield ctx
        finally:
            ctx.close()


def is_logged_in(ctx) -> bool:
    try:
        return any(c["name"] == "c_user" and "facebook.com" in c["domain"] for c in ctx.cookies("https://www.facebook.com"))
    except PlaywrightError:
        return False


def login(settings: dict, log=print, should_stop=lambda: False) -> bool:
    """Opens a visible window and waits for the person to log in. → True on success."""
    with open_context(settings, headless=False, log=log) as ctx:
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        if not is_logged_in(ctx):
            page.goto(LOGIN_URL, wait_until="domcontentloaded")
            log("A Facebook window is open — log in to your account (including 2FA). It will close by itself.")
        deadline = time.time() + LOGIN_TIMEOUT
        ok = False
        while time.time() < deadline and not should_stop():
            try:
                if is_logged_in(ctx):
                    ok = True
                    page.wait_for_timeout(2500)       # let the cookies flush to disk
                    break
                if page.is_closed():
                    break
                page.wait_for_timeout(1500)
            except PlaywrightError:
                break
        return ok or is_logged_in_safe(ctx)


def is_logged_in_safe(ctx) -> bool:
    try:
        return is_logged_in(ctx)
    except Exception:
        return False


def logout():
    """Deletes the local session (the browser profile)."""
    shutil.rmtree(config.profile_dir(), ignore_errors=True)


def find_chrome():
    """Path to an installed Chrome/Chromium, or None."""
    import os
    cands = {
        "darwin": ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                   "/Applications/Chromium.app/Contents/MacOS/Chromium"],
        "win32": [os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
                  os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
                  os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe")],
    }.get(sys.platform, [])
    for c in cands:
        if os.path.exists(c):
            return c
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"):
        if (p := shutil.which(name)):
            return p
    return None


def launch_debug_chrome(port: int = 9222):
    """Launches Chrome with a debugging port and a separate profile (Chrome disallows the port on the default profile).
    The user logs in to Facebook in that window once; the CDP URL is then set in Settings."""
    exe = find_chrome()
    if not exe:
        raise BrowserError("Google Chrome not found. Install Chrome or use the built-in Chromium.")
    prof = config.home() / "chrome-cdp-profile"
    subprocess.Popen([exe, f"--remote-debugging-port={port}", f"--user-data-dir={prof}", "--no-first-run",
                      "https://www.facebook.com/"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return f"http://127.0.0.1:{port}"
