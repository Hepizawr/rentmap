"""Geocoding via OSM Nominatim with a SQLite cache (policy: ≤1 request/s, honest User-Agent).
Only the address text and the city are sent to Nominatim."""
import json
import re
import time

import httpx

from . import db

NOMINATIM = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "rentmap-opensource/0.1 (self-hosted rental map)"
_HOUSE_NO = re.compile(r"\s+\d{1,3}[A-Za-z]?(?:/\d{1,3}[A-Za-z]?)?\s*(?=,|$)")


class Geocoder:
    def __init__(self, city: str, country: str = "", bbox=None, client: httpx.Client = None, min_interval: float = 1.1):
        self.city, self.country, self.bbox = city, (country or "").lower(), bbox
        self.client = client or httpx.Client(timeout=20, headers={"User-Agent": USER_AGENT})
        self.min_interval, self._last = min_interval, 0.0

    # ── low level ───────────────────────────────────────────────────
    def _search(self, query: str, extra: dict = None):
        key = query + ("|bb" if self.bbox and not extra else "")
        with db.connect() as c:
            row = c.execute("SELECT result FROM geocode_cache WHERE query=?", (key,)).fetchone()
        if row:
            return json.loads(row["result"])
        wait = self.min_interval - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        params = {"q": query, "format": "jsonv2", "limit": 1, "addressdetails": 1}
        if self.country:
            params["countrycodes"] = self.country
        if self.bbox and not extra:
            s, n, w, e = self.bbox
            params.update(viewbox=f"{w},{n},{e},{s}", bounded=1)
        r = self.client.get(NOMINATIM, params=params)
        self._last = time.monotonic()
        r.raise_for_status()
        data = r.json()
        res = data[0] if data else None
        with db.connect() as c:
            c.execute("INSERT OR REPLACE INTO geocode_cache(query,result,created_at) VALUES(?,?,?)",
                      (key, json.dumps(res, ensure_ascii=False), db.now()))
        return res

    # ── city ────────────────────────────────────────────────────────────
    def locate_city(self):
        """→ ([lat,lng], [south,north,west,east]) | None. Saved to settings."""
        res = self._search(self.city, extra={"city": True})
        if not res:
            return None
        bb = [float(x) for x in res["boundingbox"]]       # south, north, west, east
        center = [float(res["lat"]), float(res["lon"])]
        self.bbox = bb
        return center, bb

    # ── address ───────────────────────────────────────────────────────────
    def locate(self, address: str, district: str = None):
        """→ (lat, lng, approx) | None. Tries the full address → street without number → district."""
        cands = []
        if address:
            cands.append((f"{address}, {self.city}", False))
            stripped = _HOUSE_NO.sub("", address)
            if stripped != address:
                cands.append((f"{stripped}, {self.city}", True))
        if district:
            cands.append((f"{district}, {self.city}", True))
        seen = set()
        for q, approx_by_construction in cands:
            if q in seen:
                continue
            seen.add(q)
            try:
                res = self._search(q)
            except httpx.HTTPError:
                return None
            if res:
                has_no = bool((res.get("address") or {}).get("house_number"))
                approx = approx_by_construction or not has_no
                return float(res["lat"]), float(res["lon"]), approx
        return None
