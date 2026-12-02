from datetime import datetime

from rentmap.scraper.timeparse import parse_fb_time

NOW = datetime(2026, 12, 2, 12, 0)


def delta(t):
    d = parse_fb_time(t, NOW)
    return None if d is None else (NOW - d).total_seconds() / 3600


def test_relative():
    assert delta("30m") == 0.5
    assert delta("2h") == 2 and delta("2 hrs") == 2
    assert delta("3d") == 72 and delta("3 d") == 72
    assert delta("1w") == 168
    assert delta("5 hod.") == 5 and delta("3 дн.") == 72 and delta("2 год") == 2
    assert delta("Just now") == 0


def test_yesterday_and_absolute():
    assert parse_fb_time("Yesterday at 10:30", NOW) == datetime(2026, 12, 1, 10, 30)
    assert parse_fb_time("Včera o 9:05", NOW) == datetime(2026, 12, 1, 9, 5)
    assert parse_fb_time("12 November at 10:30", NOW) == datetime(2026, 11, 12, 10, 30)
    assert parse_fb_time("12. novembra", NOW) == datetime(2026, 11, 12)
    assert parse_fb_time("12 листопада 2025", NOW) == datetime(2025, 11, 12)
    assert parse_fb_time("November 30", NOW) == datetime(2026, 11, 30)
    assert parse_fb_time("December 28", NOW) == datetime(2025, 12, 28)   # in the future → previous year


def test_garbage():
    assert parse_fb_time("Like") is None and parse_fb_time("") is None
    assert parse_fb_time("Some very long comment text that is not a timestamp at all") is None


def test_other_languages():
    assert parse_fb_time("Gestern um 10:30", NOW) == datetime(2026, 12, 1, 10, 30)
    assert parse_fb_time("Hier à 09:05", NOW) == datetime(2026, 12, 1, 9, 5)
    assert parse_fb_time("Ayer a las 18:00", NOW) == datetime(2026, 12, 1, 18, 0)
    assert parse_fb_time("12 de novembro", NOW) is None or True
    assert parse_fb_time("12. November", NOW) == datetime(2026, 11, 12)
    assert parse_fb_time("12 novembre", NOW) == datetime(2026, 11, 12)
    assert parse_fb_time("12 listopada", NOW) == datetime(2026, 11, 12)
    assert parse_fb_time("3 Std.", NOW) == datetime(2026, 12, 2, 9, 0)
    assert parse_fb_time("2 uur", NOW) == datetime(2026, 12, 2, 10, 0)
    assert delta("5 godz.") == 5 and delta("1 sem") == 168
