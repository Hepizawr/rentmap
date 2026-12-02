import json
from datetime import datetime

import httpx

from rentmap import db, pipeline
from rentmap.geocode import Geocoder
from rentmap.scraper.extract import RawPost


def make_client(responses, calls):
    def handler(req):
        q = req.url.params["q"]
        calls.append(q)
        return httpx.Response(200, json=responses.get(q, []))
    return httpx.Client(transport=httpx.MockTransport(handler))


def hit(lat, lon, house=True):
    return [{"lat": str(lat), "lon": str(lon), "address": {"house_number": "5"} if house else {}}]


def test_exact_then_fallbacks_and_cache():
    calls = []
    g = Geocoder("Bratislava", "sk", client=make_client({
        "Tallerova 5, Staré Mesto, Bratislava": hit(48.14, 17.11),
        "Záhradnícka, Bratislava": hit(48.15, 17.14, house=False),
        "Ružinov, Bratislava": hit(48.16, 17.17, house=False)}, calls), min_interval=0)
    assert g.locate("Tallerova 5, Staré Mesto", "Staré Mesto") == (48.14, 17.11, False)
    assert g.locate("Záhradnícka 3", "Ružinov")[2] is True
    assert g.locate("Nikde 1", "Ružinov") == (48.16, 17.17, True)
    n = len(calls)
    g.locate("Tallerova 5, Staré Mesto", "Staré Mesto")
    assert len(calls) == n                      # the second lookup is served from the cache


def test_network_error_returns_none():
    g = Geocoder("Bratislava", client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503))), min_interval=0)
    assert g.locate("X 1", None) is None


class FakeGeo:
    def locate(self, address, district):
        return (48.1, 17.1, False) if address else None


def raw(pid, text):
    return RawPost(pid, "g1", f"https://www.facebook.com/groups/g1/posts/{pid}/", text, datetime(2026, 12, 2, 10, 0))


def test_process_posts_end_to_end():
    db.save_settings({"city": "Bratislava", "country_code": "sk"})
    s = db.get_settings()
    posts = [
        raw("1", "Na prenájom 2-izb byt, Staré Mesto, Tallerova 5. 850 € vrátane energií. Ihneď."),
        raw("2", "Hľadám byt do 700 € Petržalka, vopred ďakujem"),
        raw("3", "Prenájom 1-izb, 600 € + energie, Ružinov"),
    ]
    st = pipeline.process_posts(posts, s, FakeGeo())
    assert (st["offers"], st["skipped"], st["added"]) == (2, 1, 2)
    rows = {r["post_id"]: r for r in db.list_listings()}
    assert rows["1"]["total"] == 850 and rows["1"]["lat"] == 48.1 and rows["1"]["source"] == "facebook"
    assert rows["3"]["total"] is None and rows["3"]["address"] == "Ružinov"
    # second pass: nothing changed → skipped without parsing
    st2 = pipeline.process_posts(posts, s, FakeGeo())
    assert st2["unchanged"] == 3 and st2["added"] == 0
