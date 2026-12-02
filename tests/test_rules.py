from rentmap.parsers import rules
from rentmap.parsers.lexicon import lexicon_for

SK = lexicon_for('sk')



def test_full_offer():
    r = rules.parse_post("Na prenájom 2-izbový byt, Centrum\n📍 Lipová 5\nCena: 850 € + energie 150 €\n"
                         "Depozit 900 €, bez provízie. Voľný od 1.12.2026\nRozloha 58 m²", "Springfield", "sk")
    assert r["address"] == "Lipová 5, Centrum"
    assert r["total"] == 1000 and r["available_from"] == "2026-12-01"
    assert r["type"] == "2 rooms, 58 m²" and "No agency" in r["note"] and "Deposit 900" in r["note"]


def test_deposit_is_not_rent():
    t, *_ = rules.parse_price("Prenájom, depozit 900 €\nNájom 700 € vrátane energií", SK)
    assert t == 700


def test_unknown_energy_gives_none():
    assert rules.parse_price("Prenájom 600 € + energie", SK)[0] == 600 and rules.parse_price("Prenájom 600 € + energie", SK)[3] is True


def test_seekers_and_sales_are_skipped():
    assert rules.parse_post("Hľadám 2-izb byt do 800 € v Lúkach, ďakujem veľmi", "Springfield", "sk") is None
    assert rules.parse_post("Predám 3-izb byt v Záhradách, 180000 €, cena dohodou, volať", "Springfield", "sk") is None
    assert rules.parse_post("Ahoj, kto vie poradiť dobrého inštalatéra v Vinohradye?", "Springfield", "sk") is None


def test_sentence_boundary_is_not_house_number():
    r = rules.parse_post("Prenajmem garsónku 25 m2, Vinohrady, Dubová. 550 + 80 energie = 630 €. Ihneď.", "Springfield", "sk")
    assert r["address"] == "Dubová, Vinohrady" and r["total"] == 630 and r["available_from"] == "immediately"


def test_ukrainian_post():
    r = rules.parse_post("Здам 2-кімнатну квартиру, Луки, вул. Липова 12. 700 € включно з комунальними. "
                         "Без комісії. Вільна з 15.12.", "Springfield", "sk")
    assert r["district"] == "Lúky" and "Липова 12" in r["address"]
    assert r["total"] == 700


def test_ukrainian_price_with_utilities_on_top_is_shown_as_rent_only():
    text = ("Здається в оренду 2-х кімнатна квартира. Сталінка, 6-й поверх, є ліфт. Проспект Повітряних Сил.\n"
            "Комунальні послуги за лічильниками.\nДовготривала оренда, 18000 грн. в місяць + комунальні. Оплата за перший місяць + залоговий платіж.")
    r = rules.parse_post(text, "Kyiv", "ua")
    assert r["total"] == 18000 and r["currency"] == "UAH" and r["price_partial"] is True
    assert r["type"] and r["type"].startswith("2")
