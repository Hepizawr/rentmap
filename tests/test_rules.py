from rentmap.parsers import rules
from rentmap.parsers.lexicon import lexicon_for

SK = lexicon_for('sk')



def test_full_offer():
    r = rules.parse_post("Na prenájom 2-izbový byt, Staré Mesto\n📍 Tallerova 5\nCena: 850 € + energie 150 €\n"
                         "Depozit 900 €, bez provízie. Voľný od 1.12.2026\nRozloha 58 m²", "Bratislava", "sk")
    assert r["address"] == "Tallerova 5, Staré Mesto"
    assert r["total"] == 1000 and r["available_from"] == "2026-12-01"
    assert r["type"] == "2 rooms, 58 m²" and "No agency" in r["note"] and "Deposit 900" in r["note"]


def test_deposit_is_not_rent():
    t, *_ = rules.parse_price("Prenájom, depozit 900 €\nNájom 700 € vrátane energií", SK)
    assert t == 700


def test_unknown_energy_gives_none():
    assert rules.parse_price("Prenájom 600 € + energie", SK)[0] is None


def test_seekers_and_sales_are_skipped():
    assert rules.parse_post("Hľadám 2-izb byt do 800 € v Petržalke, ďakujem veľmi", "Bratislava", "sk") is None
    assert rules.parse_post("Predám 3-izb byt v Dúbravke, 180000 €, cena dohodou, volať", "Bratislava", "sk") is None
    assert rules.parse_post("Ahoj, kto vie poradiť dobrého inštalatéra v Ružinove?", "Bratislava", "sk") is None


def test_sentence_boundary_is_not_house_number():
    r = rules.parse_post("Prenajmem garsónku 25 m2, Ružinov, Záhradnícka. 550 + 80 energie = 630 €. Ihneď.", "Bratislava", "sk")
    assert r["address"] == "Záhradnícka, Ružinov" and r["total"] == 630 and r["available_from"] == "immediately"


def test_ukrainian_post():
    r = rules.parse_post("Здам 2-кімнатну квартиру, Петржалка, вул. Топольчянська 12. 700 € включно з комунальними. "
                         "Без комісії. Вільна з 15.12.", "Bratislava", "sk")
    assert r["district"] == "Petržalka" and "Топольчянська 12" in r["address"]
    assert r["total"] == 700
