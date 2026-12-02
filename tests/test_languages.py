"""One realistic rental post per language/country: it must be recognised as an offer with the right
price and currency. Plus seekers/sales in each language must be skipped."""
import pytest

from rentmap.parsers import rules
from rentmap.parsers.langs import LANGS
from rentmap.parsers.lexicon import COUNTRIES, CURRENCIES, lexicon_for, parse_amount, resolve_languages

OFFERS = [
    # country, text, total, currency
    ("US", "Apartment for rent: 1 bedroom, 650 sq ft, 123 Main Street. $1,850/month, utilities included. Available March 1.", 1850, "USD"),
    ("GB", "Lovely 2 bedroom flat to let on Baker Street. £1,450 pcm, bills included. Available now. No agency fees.", 1450, "GBP"),
    ("DE", "Zu vermieten: 2-Zimmer-Wohnung, 55 m², Hauptstraße 12. 850 € kalt + 150 € Nebenkosten. Kaution 2 Monatsmieten. Ab sofort frei.", 1000, "EUR"),
    ("AT", "Wohnung zu vermieten in Wien, Mariahilfer Straße 45, 60 m², 3 Zimmer. Miete 1.200 € inkl. Betriebskosten. Provisionsfrei.", 1200, "EUR"),
    ("FR", "Appartement à louer, 3 pièces, 65 m², rue de la Paix 10. Loyer 1 450 € charges comprises. Disponible de suite. Sans frais d'agence.", 1450, "EUR"),
    ("ES", "Se alquila piso de 3 habitaciones, 80 m², calle Mayor 5. 950 € al mes, gastos incluidos. Disponible desde el 1 de marzo. Sin comisión.", 950, "EUR"),
    ("IT", "Affittasi bilocale 50 mq, via Roma 12. Canone 800 € spese incluse. Libero subito. Senza agenzia.", 800, "EUR"),
    ("PT", "Aluga-se apartamento T2, 70 m², Rua Augusta 20. Renda 900 € com despesas incluídas. Disponível já.", 900, "EUR"),
    ("BR", "Aluga-se apartamento 2 quartos, 65 m², Rua das Flores 100. Aluguel R$ 2.500 condomínio incluso. Disponível já.", 2500, "BRL"),
    ("NL", "Te huur: 2-kamer appartement, 60 m², Kerkstraat 14. Huur € 1.350 inclusief servicekosten. Direct beschikbaar.", 1350, "EUR"),
    ("PL", "Do wynajęcia 2-pokojowe mieszkanie 45 m², ul. Marszałkowska 10. Czynsz 2500 zł + opłaty 400 zł. Od zaraz. Bez prowizji.", 2900, "PLN"),
    ("CZ", "Pronájem bytu 2+kk, 50 m², ulice Vinohradská 22. Nájem 18 000 Kč + 3 000 Kč energie. Volný ihned. Bez provize.", 21000, "CZK"),
    ("SK", "Na prenájom 2-izbový byt, Staré Mesto, Tallerova 5. 850 € + energie 150 €. Voľný od 1.12.2026.", 1000, "EUR"),
    ("HU", "Kiadó 2 szobás lakás, Váci utca 15. Bérleti díj 250 000 Ft rezsivel együtt. Azonnal költözhető.", 250000, "HUF"),
    ("RO", "De închiriat apartament 2 camere, strada Victoriei 10. Chirie 450 € utilități incluse. Disponibil imediat.", 450, "EUR"),
    ("BG", "Давам под наем двустаен апартамент, ул. Витоша 15. Наем 600 € с включени режийни. Свободен веднага.", 600, "EUR"),
    ("HR", "Iznajmljuje se dvosoban stan, 55 m², Ilica 20. Najam 700 € režije uključene. Odmah useljiv. Bez provizije.", 700, "EUR"),
    ("RS", "Izdajem dvosoban stan 50 m², Knez Mihailova 12. Cena 400 € sa režijama. Odmah useljiv.", 400, "EUR"),
    ("SI", "Oddam dvosobno stanovanje 55 m², Slovenska cesta 10. Najemnina 650 € vključno s stroški. Takoj na voljo.", 650, "EUR"),
    ("GR", "Ενοικιάζεται διαμέρισμα 2 δωματίων 60 τ.μ., οδός Σταδίου 12. Ενοίκιο 550 € με κοινόχρηστα. Διαθέσιμο άμεσα.", 550, "EUR"),
    ("TR", "Kiralık 2+1 daire, Atatürk Caddesi 5. Kira 25.000 ₺ aidat dahil. Hemen boş. Komisyonsuz.", 25000, "TRY"),
    ("SE", "Lägenhet uthyres: 2 rum och kök, Storgatan 5. Hyra 12 000 kr inklusive el. Ledig omgående.", 12000, "SEK"),
    ("DK", "Lejlighed til leje, 2 værelser, Nørregade 10. Husleje 9.500 kr inkl. forbrug. Ledig straks.", 9500, "DKK"),
    ("NO", "Leilighet til leie, 2 rom, Storgata 10. Leie 14 000 kr inkludert strøm. Ledig umiddelbart.", 14000, "NOK"),
    ("FI", "Vuokrattavana kaksio 45 m², Mannerheimintie 10. Vuokra 950 € vesi sisältyy. Vapaana heti.", 950, "EUR"),
    ("LT", "Nuomojamas 2 kambarių butas, Gedimino gatvė 10. Kaina 450 € įskaičiuoti komunaliniai. Laisvas iš karto.", 450, "EUR"),
    ("LV", "Izīrē 2 istabu dzīvokli, Brīvības iela 10. Cena 400 € ieskaitot komunālos. Brīvs uzreiz.", 400, "EUR"),
    ("EE", "Üürile 2-toaline korter, Narva mnt 10. Üür 550 € koos kommunaalidega. Vaba kohe.", 550, "EUR"),
    ("UA", "Здам 2-кімнатну квартиру, вул. Хрещатик 10. 12000 грн включно з комунальними. Без комісії. Вільна одразу.", 12000, "UAH"),
    ("RU", "Сдам 2-комнатную квартиру, ул. Ленина 10. 60000 руб включая коммунальные. Без комиссии. Свободна сразу.", 60000, "RUB"),
    ("IL", "דירת 3 חדרים להשכרה, רחוב הרצל 10. שכירות 5,500 ₪ כולל ארנונה. כניסה מיידית. ללא תיווך.", 5500, "ILS"),
    ("AE", "شقة للايجار غرفتين، شارع الشيخ زايد. الايجار 6000 درهم شامل الفواتير. متاح الان. بدون عمولة.", 6000, "AED"),
    ("JP", "賃貸マンション 1LDK 家賃 85,000円 管理費込み 即入居可 仲介手数料無料", 85000, "JPY"),
    ("KR", "원룸 월세 임대합니다. 월세 50만원 관리비 포함. 즉시 입주 가능. 직거래", 500000, "KRW"),
    ("CN", "出租 两居室 租金 5000元 包水电 随时入住 无中介", 5000, "CNY"),
    ("VN", "Cho thuê căn hộ 2 phòng ngủ, đường Nguyễn Huệ 10. Giá 12 triệu bao gồm điện nước. Vào ở ngay. Chính chủ.", 12000000, "VND"),
    ("ID", "Disewakan apartemen 2 kamar, Jl. Sudirman 10. Harga Rp 5.000.000 per bulan sudah termasuk listrik. Langsung huni.", 5000000, "IDR"),
    ("CA", "Apartment for rent in Toronto, 1 bedroom, 45 King Street. $2,200/month utilities included. Available immediately.", 2200, "CAD"),
    ("AU", "Unit for rent 2 bedroom, 12 George Street Sydney. $750 per week.", 3250, "AUD"),
]

NOT_OFFERS = [
    ("US", "Looking for a 1 bedroom apartment downtown, budget $1,800. Thanks!"),
    ("US", "House for sale, 3 bedrooms, $450,000. Call me."),
    ("DE", "Suche 2-Zimmer-Wohnung in Berlin, max. 900 € warm. Danke!"),
    ("FR", "Je cherche un appartement 2 pièces à Paris, budget 1200 €."),
    ("ES", "Busco habitación en Madrid, presupuesto 400 €."),
    ("IT", "Cerco monolocale a Milano, massimo 700 € al mese."),
    ("PL", "Szukam mieszkania do wynajęcia w Warszawie, do 3000 zł."),
    ("CZ", "Hledám pronájem bytu 2+kk v Praze do 20 000 Kč."),
    ("HU", "Albérletet keresek Budapesten, max 200 000 Ft."),
    ("RO", "Caut apartament de închiriat în București, maxim 400 €."),
    ("TR", "İstanbul'da kiralık daire arıyorum, bütçe 20.000 ₺."),
    ("UA", "Шукаю квартиру в оренду у Львові, до 10000 грн."),
    ("RU", "Ищу квартиру в аренду в Москве, до 50000 руб."),
    ("NL", "Gezocht: kamer in Amsterdam, budget € 800."),
    ("SE", "Söker lägenhet i Stockholm, max 10 000 kr."),
    ("PT", "Procuro apartamento para alugar em Lisboa, até 800 €."),
]


@pytest.mark.parametrize("country,text,total,cur", OFFERS, ids=[o[0] + str(i) for i, o in enumerate(OFFERS)])
def test_offer_per_country(country, text, total, cur):
    r = rules.parse_post(text, "", country)
    assert r is not None, "not recognised as an offer"
    assert r["currency"] == cur
    assert r["total"] == pytest.approx(total, rel=0.01), r


@pytest.mark.parametrize("country,text", NOT_OFFERS)
def test_seekers_and_sales_skipped(country, text):
    assert rules.parse_post(text, "", country) is None


def test_every_language_has_core_words():
    for code, pack in LANGS.items():
        for key in ("rent", "seek", "sale", "util", "incl", "excl", "deposit", "rooms"):
            assert pack.get(key), f"{code}: '{key}' is empty"


def test_every_country_maps_to_known_languages_and_currencies():
    for cc, (langs, curs) in COUNTRIES.items():
        assert all(l in LANGS for l in langs.split(",")), cc
        assert all(c in CURRENCIES for c in curs.split(",")), cc


def test_all_languages_mode_and_unknown_country():
    assert set(resolve_languages("sk", "all")) == set(LANGS)
    assert set(resolve_languages("zz", "auto")) == set(LANGS)          # unknown country → everything
    assert resolve_languages("de", "fr,xx") == ["fr"]
    assert "en" in resolve_languages("jp", "auto")


def test_number_formats():
    assert parse_amount("1 200") == 1200
    assert parse_amount("1.200,50") == 1200.5
    assert parse_amount("1,200") == 1200
    assert parse_amount("1,200.50") == 1200.5
    assert parse_amount("2,5") == 2.5
    assert parse_amount("5.000.000") == 5000000
    assert parse_amount("250 000") == 250000
    assert parse_amount("1'250") == 1250


def test_same_number_means_different_things_per_currency():
    assert rules.parse_post("For rent 2 bedroom flat, Main Road 5. 900 € utilities included.", "", "SK")["total"] == 900
    # 900 forints is nowhere near a plausible rent → no price, but the post is still an offer
    r = rules.parse_post("Kiadó 2 szobás lakás, Váci utca 15. Bérleti díj 900 Ft.", "", "HU")
    assert r is not None and r["total"] is None
