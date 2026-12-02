"""Walks a group feed: scrolling, expanding "See more", collecting posts for a period."""
import random
import time
from datetime import datetime
from typing import Callable

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from .extract import RawPost, expand_see_more, extract_posts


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
    try:
        page.wait_for_selector('[role="feed"], [role="article"]', timeout=25000)
    except PlaywrightTimeout:
        check_blocked(page)
        raise ScrapeError("Group feed not found (no access to the group, or Facebook changed its markup)")

    posts: dict = {}
    old_streak = idle = 0
    while not should_stop():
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
        if old_streak >= old_streak_stop:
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
