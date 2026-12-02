"""Extracts posts from a group page. All Facebook selectors live here — when the markup changes,
only this file needs fixing (there is a test on an HTML fixture: tests/fixtures/group_feed.html)."""
import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from .timeparse import parse_fb_time

# Labels of the "See more" button in the UI languages we support
SEE_MORE = ["See more", "Zobraziť viac", "Zobrazit více", "Ещё", "Показати більше", "Показать еще", "Ще", "Viac", "Více",
            "Mehr anzeigen", "Voir plus", "Ver más", "Ver mais", "Altro...", "Visualizza altro", "Meer weergeven", "Zobacz więcej",
            "Továbbiak", "Mai mult", "Daha fazla gör", "Visa mer", "Vis mere", "Se mer", "Näytä lisää", "Rodyti daugiau",
            "Rādīt vairāk", "Näita rohkem", "Прочети още", "Prikaži više", "Pokaži več", "Δείτε περισσότερα",
            "عرض المزيد", "ראה עוד", "查看更多", "もっと見る", "더 보기", "Xem thêm", "Lihat selengkapnya", "See More"]

# Runs inside the page. Returns [{href, labels[], text}] for top-level posts only (not comments).
JS_EXTRACT = r"""
() => {
  const out = [];
  const articles = [...document.querySelectorAll('[role="article"]')]
    .filter(a => !a.parentElement.closest('[role="article"]'));
  for (const a of articles) {
    const anchors = [...a.querySelectorAll('a[href*="/posts/"], a[href*="/permalink/"], a[href*="story_fbid"]')];
    if (!anchors.length) continue;
    const labels = [];
    for (const x of anchors) {
      for (const s of [x.innerText, x.getAttribute('aria-label'), x.getAttribute('title')]) {
        if (s && s.length < 40) labels.push(s.trim());
      }
    }
    const msg = a.querySelector('[data-ad-comet-preview="message"], [data-ad-preview="message"]');
    // photos of the post itself: big enough, not round avatars, not from the comments
    const imgs = [], seen = new Set();
    for (const i of a.querySelectorAll('img')) {
      const r = i.getBoundingClientRect(), src = i.currentSrc || i.src || '';
      if (!/^https?:/.test(src) || r.width < 120 || r.height < 90) continue;
      if (getComputedStyle(i).borderRadius.includes('50%')) continue;
      if (i.closest('[role="article"]') !== a) continue;
      const key = src.split('?')[0];
      if (seen.has(key)) continue;
      seen.add(key); imgs.push(src);
    }
    // the "+N" tile that hides the rest of a big album
    let more = 0;
    for (const el of a.querySelectorAll('div,span')) {
      if (el.children.length) continue;
      const m = (el.textContent || '').trim().match(/^\+\s?(\d{1,3})$/);
      if (m) { more = +m[1]; break; }
    }
    out.push({ href: anchors[0].href, hrefs: anchors.map(x => x.href), labels, text: (msg || a).innerText || '', imgs, more });
  }
  return out;
}
"""

JS_EXPAND = r"""
(labels) => {
  let n = 0;
  document.querySelectorAll('[role="article"] [role="button"], [role="article"] div[tabindex="0"]').forEach(el => {
    const t = (el.innerText || '').trim();
    if (t.length < 20 && labels.includes(t)) { el.click(); n++; }
  });
  return n;
}
"""

_POST_ID = [
    re.compile(r"/groups/(?P<g>[^/?#]+)/(?:posts|permalink)/(?P<p>\d+)"),
    re.compile(r"story_fbid=(?:pfbid\w+|(?P<p>\d+))"),
]
# Button captions (Like/Comment/Share…) in several UI languages, stripped from post text
_UI_JUNK = re.compile(r"^(like|comment|share|reply|write a comment|send|všečkať|komentovať|zdieľať|подобається|коментувати|"
                      r"поділитися|нравится|комментировать|поделиться|gefällt mir|kommentieren|teilen|j'aime|commenter|partager|"
                      r"me gusta|comentar|compartir|curtir|comentar|compartilhar|mi piace|commenta|condividi|vind ik leuk|reageren|delen|"
                      r"lubię to!?|komentarz|udostępnij|tetszik|megosztás|îmi place|comentează|distribuie|beğen|yorum yap|paylaş|"
                      r"gilla|kommentera|dela|synes godt om|kommenter|del|tykkää|kommentoi|jaa|"
                      r"\d+\s*(?:comments?|shares?|komentárov?|коментар\w*|kommentare?|commentaires?|comentarios?|commenti|reacties|komentarzy?))$", re.I)


MAX_PHOTOS = 12


@dataclass
class RawPost:
    post_id: str
    group_id: str
    url: str
    text: str
    posted_at: Optional[datetime]
    time_label: str = ""
    photos: list = field(default_factory=list)       # image URLs seen in the feed
    photos_more: int = 0                             # photos hidden behind the "+N" tile

    @property
    def text_hash(self) -> str:
        from .. import config
        return hashlib.sha1(f"{config.PARSER_VERSION}:{self.text}".encode("utf-8")).hexdigest()[:16]


def clean_text(text: str) -> str:
    lines = [l.strip() for l in (text or "").splitlines()]
    lines = [l for l in lines if l and not _UI_JUNK.match(l)]
    return "\n".join(lines)


def to_raw(item: dict, default_group: str = "", now: datetime = None) -> Optional[RawPost]:
    gid = pid = None
    for href in [item.get("href", ""), *item.get("hrefs", [])]:
        for rx in _POST_ID:
            if m := rx.search(href):
                d = m.groupdict()
                gid = d.get("g") or default_group
                pid = d.get("p")
                break
        if pid:
            break
    if not pid:
        return None
    posted, label = None, ""
    for lab in item.get("labels", []):
        if (dt := parse_fb_time(lab, now)):
            posted, label = dt, lab
            break
    text = clean_text(item.get("text", ""))
    photos = [u for u in item.get("imgs", []) if isinstance(u, str) and u.startswith("https://")][:MAX_PHOTOS]
    return RawPost(pid, gid, f"https://www.facebook.com/groups/{gid}/posts/{pid}/", text, posted, label,
                   photos, int(item.get("more") or 0))


def extract_posts(page, default_group: str = "", now: datetime = None) -> list:
    items = page.evaluate(JS_EXTRACT)
    out = []
    for it in items:
        rp = to_raw(it, default_group, now)
        if rp:
            out.append(rp)
    return out


def expand_see_more(page) -> int:
    try:
        return page.evaluate(JS_EXPAND, SEE_MORE)
    except Exception:
        return 0
