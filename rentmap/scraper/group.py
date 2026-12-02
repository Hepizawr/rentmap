"""Walks a group feed: scrolling, expanding "See more", collecting posts for a period."""
import random
import time
from datetime import datetime
from typing import Callable

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from urllib.parse import urlparse

from .extract import RawPost, expand_see_more, extract_posts

# Captions of the buttons that close pop-ups ("Close", "Not now", decline optional cookies…), lower-case
DISMISS = [
    "close", "zavrieť", "zavřít", "закрити", "закрыть", "schließen", "fermer", "cerrar", "fechar", "chiudi", "sluiten",
    "zamknij", "bezár", "închide", "kapat", "stäng", "luk", "lukk", "sulje", "zatvori", "zapri", "κλείσιμο", "إغلاق", "关闭", "閉じる", "닫기",
    "not now", "teraz nie", "teď ne", "не зараз", "не сейчас", "jetzt nicht", "pas maintenant", "ahora no", "agora não", "non ora",
    "niet nu", "nie teraz", "most nem", "nu acum", "şimdi değil", "inte nu", "ikke nu", "ikke nå", "ei nyt", "skip", "dismiss",
    "decline optional cookies", "odmietnuť voliteľné súbory cookie", "odmítnout volitelné soubory cookie",
    "відхилити необов’язкові файли cookie", "optionale cookies ablehnen", "refuser les cookies optionnels", "rechazar cookies opcionales",
]
# Clicks the close/decline button of every pop-up (never one that asks for a password).
JS_DISMISS = r"""
(labels) => {
  let n = 0;
  for (const d of document.querySelectorAll('[role="dialog"], [aria-modal="true"]')) {
    if (d.querySelector('input[type="password"]')) continue;
    const btn = [...d.querySelectorAll('[aria-label], [role="button"], button')].find(b => {
      const t = ((b.getAttribute('aria-label') || b.innerText || '') + '').trim().toLowerCase();
      return t && t.length < 60 && labels.includes(t);
    });
    if (btn) { btn.click(); n++; }
  }
  return n;
}
"""


def dismiss_overlays(page, log=None) -> int:
    """Closes pop-ups that cover the page (notification prompts, cookie banners, promos). → how many were closed."""
    total = 0
    for _ in range(3):
        try:
            n = page.evaluate(JS_DISMISS, DISMISS)
        except PlaywrightError:
            return total
        if not n:
            break
        total += n
        page.wait_for_timeout(500)
    if total and log:
        log(f"  closed {total} pop-up(s)")
    return total


# Facebook sorts a group feed by "Most relevant" or "Recent activity" (posts bubble up when someone comments).
# We need "New posts" = by creation time, otherwise the "older than the period" stop rule is wrong.
SORT_OTHER = ["most relevant", "recent activity", "top posts", "new activity", "relevantné", "najrelevantnejšie", "nedávna aktivita",
              "найактуальніші", "остання активність", "самые актуальные", "недавняя активность", "relevanteste", "letzte aktivität",
              "plus pertinents", "activité récente", "más relevantes", "actividad reciente"]
SORT_NEW = ["new posts", "newest posts", "most recent", "nové príspevky", "nové příspěvky", "нові дописи", "новые публикации",
            "neue beiträge", "nouvelles publications", "publicaciones nuevas", "novas publicações", "nuovi post", "nowe posty"]
JS_SORT_STATE = r"""
(args) => {
  const [other, fresh] = args;
  for (const b of document.querySelectorAll('[role="button"], button')) {
    const t = (b.innerText || '').trim().toLowerCase();
    if (!t || t.length > 40) continue;
    if (fresh.includes(t)) return 'new';
    if (other.includes(t)) { b.click(); return 'opened'; }
  }
  return 'unknown';
}
"""
JS_PICK_NEW = r"""
(fresh) => {
  for (const el of document.querySelectorAll('[role="menuitem"], [role="menuitemradio"], [role="option"], [role="radio"]')) {
    const t = (el.innerText || '').trim().toLowerCase().split('\n')[0];
    if (fresh.includes(t)) { el.click(); return true; }
  }
  return false;
}
"""


def ensure_new_posts_sort(page, log=print) -> str:
    """Makes sure the feed is sorted by creation time ("New posts"). → 'new' | 'switched' | 'unknown'."""
    try:
        state = page.evaluate(JS_SORT_STATE, [SORT_OTHER, SORT_NEW])
        if state == "new":
            return "new"
        if state == "opened":
            page.wait_for_timeout(700)
            if page.evaluate(JS_PICK_NEW, SORT_NEW):
                page.wait_for_timeout(1800)                 # let the feed reload
                log("  sort order switched to \"New posts\" (by creation time)")
                return "switched"
            page.keyboard.press("Escape")
    except PlaywrightError:
        pass
    log("  ⚠ could not confirm the feed is sorted by creation time; checking the order of the posts instead", "warn")
    return "unknown"


def looks_sorted(times: list) -> bool:
    """True if the post times (in feed order) are newest-first. With too few posts we cannot tell, so assume yes.
    A single old pinned post at the top is tolerated."""
    ts = [t for t in times if t]
    pairs = len(ts) - 1
    if pairs < 6:
        return True
    inversions = sum(1 for a, b in zip(ts, ts[1:]) if b > a and (b - a).total_seconds() > 900)
    return inversions / pairs <= 0.2


def describe(page) -> str:
    try:
        title = (page.title() or "").split("|")[0].strip()
    except PlaywrightError:
        title = ""
    u = urlparse(page.url)
    return f"{title or 'untitled'} ({u.netloc}{u.path[:60]})"


class ScrapeError(RuntimeError):
    pass


class LoginRequired(ScrapeError):
    pass


def chronological(url: str) -> str:
    return url + ("&" if "?" in url else "?") + "sorting_setting=CHRONOLOGICAL"


def check_blocked(page):
    u = page.url
    if "checkpoint" in u:
        raise ScrapeError("Facebook is asking for verification (checkpoint). Open Facebook manually, complete the check and try again later.")
    if "/login" in u or page.query_selector('input[name="pass"]'):
        raise LoginRequired("The Facebook session has expired — click \"Log in to Facebook\".")


def scrape_group(page, url: str, cutoff: datetime, *, default_group: str = "", max_posts: int = 150,
                 pause=(1.5, 3.5), old_streak_stop: int = 4, max_idle: int = 6,
                 should_stop: Callable[[], bool] = lambda: False, log=print, sleep=None) -> list:
    """→ list of RawPost published no earlier than cutoff (plus those whose time could not be determined)."""
    sleep = sleep or (lambda a, b: page.wait_for_timeout(random.uniform(a, b) * 1000))
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=45000)
    except PlaywrightTimeout:
        raise ScrapeError("The group page did not load (timeout)")
    check_blocked(page)
    cur = urlparse(page.url)
    host = cur.hostname or ""
    if cur.scheme in ("http", "https") and not (host == "facebook.com" or host.endswith(".facebook.com")):
        raise ScrapeError(f"An unexpected page opened instead of the group: {describe(page)}")
    log(f"  opened: {describe(page)}")
    dismiss_overlays(page, log)
    try:
        page.wait_for_selector('[role="feed"], [role="article"]', timeout=25000)
    except PlaywrightTimeout:
        check_blocked(page)
        raise ScrapeError("Group feed not found (no access to the group, or Facebook changed its markup)")
    ensure_new_posts_sort(page, log)

    posts: dict = {}
    old_streak = idle = 0
    warned = False
    while not should_stop():
        dismiss_overlays(page)
        expand_see_more(page)
        sleep(0.4, 0.8)
        new = 0
        for rp in extract_posts(page, default_group):
            if rp.post_id in posts:
                if len(rp.text) > len(posts[rp.post_id].text):
                    posts[rp.post_id] = rp                     # the text is longer after "See more"
                continue
            posts[rp.post_id] = rp
            new += 1
            if rp.posted_at:
                old_streak = old_streak + 1 if rp.posted_at < cutoff else 0
        idle = 0 if new else idle + 1
        in_order = looks_sorted([p.posted_at for p in posts.values()])
        if not in_order and not warned:
            warned = True
            log("  ⚠ the feed is not in time order — scanning further instead of stopping at the first old post", "warn")
        if in_order and old_streak >= old_streak_stop:
            log(f"  reached posts older than the period ({len(posts)} seen)")
            break
        if idle >= max_idle:
            log("  no more new posts")
            break
        if len(posts) >= max_posts:
            log(f"  limit of {max_posts} posts per group reached")
            break
        try:
            page.mouse.wheel(0, random.randint(900, 1500))
        except PlaywrightError:
            raise ScrapeError("The browser window was closed")
        sleep(*pause)
    return [p for p in posts.values() if p.posted_at is None or p.posted_at >= cutoff]
