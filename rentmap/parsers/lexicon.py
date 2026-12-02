"""Turns the language packs (langs.py) + country/currency tables into compiled regular expressions.

Everything is matched on *folded* text: lower-case, accents stripped, one character in -> one
character out, so indexes into the folded text are valid indexes into the original text.
"""
import re
import unicodedata
from functools import lru_cache

from .langs import LANGS

# ── country → (languages, currencies). Order matters: the first entry is the main one. ──────
COUNTRIES = {
    "AE": ("ar,en", "AED"), "AM": ("en,ru", "AMD"), "AR": ("es", "ARS"), "AT": ("de", "EUR"),
    "AU": ("en", "AUD"), "BA": ("hr", "BAM,EUR"), "BE": ("nl,fr,de", "EUR"), "BG": ("bg", "EUR,BGN"),
    "BR": ("pt", "BRL"), "BY": ("ru", "BYN,RUB"), "CA": ("en,fr", "CAD"), "CH": ("de,fr,it", "CHF,EUR"),
    "CL": ("es", "CLP"), "CN": ("zh", "CNY"), "CO": ("es", "COP"), "CY": ("el,en", "EUR"),
    "CZ": ("cs,sk", "CZK,EUR"), "DE": ("de", "EUR"), "DK": ("da", "DKK,EUR"), "EE": ("et,ru", "EUR"),
    "EG": ("ar", "EGP"), "ES": ("es", "EUR"), "FI": ("fi,sv", "EUR"), "FR": ("fr", "EUR"),
    "GB": ("en", "GBP"), "GE": ("en,ru", "GEL,USD"), "GR": ("el", "EUR"), "HK": ("zh,en", "HKD"),
    "HR": ("hr", "EUR"), "HU": ("hu", "HUF,EUR"), "ID": ("id,en", "IDR"), "IE": ("en", "EUR"),
    "IL": ("he,en,ru", "ILS"), "IN": ("en", "INR"), "IS": ("en", "ISK"), "IT": ("it", "EUR"),
    "JP": ("ja", "JPY"), "KR": ("ko", "KRW"), "KZ": ("ru", "KZT"), "LT": ("lt,ru", "EUR"),
    "LU": ("fr,de", "EUR"), "LV": ("lv,ru", "EUR"), "MA": ("fr,ar", "MAD"), "MD": ("ro,ru", "MDL"),
    "ME": ("hr", "EUR"), "MK": ("hr,en", "MKD,EUR"), "MX": ("es", "MXN,USD"), "MY": ("en", "MYR"),
    "NL": ("nl", "EUR"), "NO": ("no", "NOK"), "NZ": ("en", "NZD"), "PE": ("es", "PEN,USD"),
    "PH": ("en", "PHP"), "PL": ("pl", "PLN,EUR"), "PT": ("pt", "EUR"), "RO": ("ro", "RON,EUR"),
    "RS": ("hr", "RSD,EUR"), "RU": ("ru", "RUB"), "SA": ("ar,en", "SAR"), "SE": ("sv", "SEK"),
    "SG": ("en,zh", "SGD"), "SI": ("sl,hr", "EUR"), "SK": ("sk,cs", "EUR"), "TH": ("en", "THB"),
    "TR": ("tr", "TRY"), "TW": ("zh", "TWD"), "UA": ("uk,ru", "UAH,USD,EUR"), "US": ("en,es", "USD"),
    "VN": ("vi", "VND"), "ZA": ("en", "ZAR"),
}

# ── currencies: tokens that follow/precede an amount, and an approximate "price level" ──────
# mult = rough local-currency units per 1 EUR of rent. It scales the plausible-rent limits and the
# default map colour bands, so 800 means very different things in EUR, HUF and JPY.
# A token may carry its own multiplier: "token:1000" (e.g. 万円 = 10 000 yen).
CURRENCIES = {
    "EUR": (1, "€|eur|euro|euros|eura|euró|евро|євро|ευρώ"),
    "USD": (1.1, "$|usd|us$|dollar|dollars|dolar|dolares|dólares|долл|долларов|доларів|дол|دولار"),
    "GBP": (0.9, "£|gbp|pound|pounds"),
    "CHF": (1.0, "chf|sfr|franken|francs"),
    "PLN": (4.3, "zł|zl|pln|zloty|złotych|zlotych"),
    "CZK": (25, "kč|kc|czk|korun"),
    "HUF": (400, "ft|huf|forint|forintot"),
    "RON": (5, "lei|leu|ron"),
    "BGN": (1.96, "лв|лв.|bgn|лева"),
    "RSD": (117, "rsd|din|dinara|дин|динара"),
    "BAM": (1.96, "bam"),
    "MKD": (61, "mkd|ден|денари"),
    "MDL": (19, "mdl|lei|леи"),
    "UAH": (45, "₴|грн|uah|гривень|гривні|гривен"),
    "RUB": (100, "₽|руб|rub|рублей"),
    "BYN": (3.4, "byn|бел.руб"),
    "KZT": (520, "₸|kzt|тенге|тг"),
    "GEL": (3, "₾|gel|lari"),
    "AMD": (420, "֏|amd|драм"),
    "TRY": (35, "₺|tl|try|lira|lirasi"),
    "SEK": (11, "sek|kr|kronor"),
    "NOK": (11.5, "nok|kr|kroner"),
    "DKK": (7.5, "dkk|kr|kroner|kr."),
    "ISK": (150, "isk|kr|kronur"),
    "CAD": (1.5, "cad|c$|ca$|$"),
    "AUD": (1.6, "aud|a$|au$|$"),
    "NZD": (1.8, "nzd|nz$|$"),
    "SGD": (1.5, "sgd|s$|$"),
    "HKD": (8.5, "hk$|hkd|港币|$"),
    "TWD": (34, "nt$|ntd|twd|台币|元"),
    "CNY": (7.8, "元|块|rmb|cny|人民币|¥|万元:10000"),
    "JPY": (160, "¥|円|jpy|yen|万円:10000"),
    "KRW": (1450, "₩|원|krw|만원:10000"),
    "VND": (27000, "₫|vnd|đ|dong|trieu:1000000"),
    "IDR": (17000, "rp|rp.|idr|rupiah|juta:1000000|jt:1000000|ribu:1000|rb:1000"),
    "MYR": (5, "rm|myr"),
    "THB": (38, "฿|thb|baht|บาท"),
    "PHP": (60, "₱|php|piso"),
    "INR": (90, "₹|inr|rs|rs.|rupees|rupee"),
    "ILS": (4, "₪|ils|nis|שח|שקל|שקלים"),
    "AED": (4, "aed|dhs|dh|درهم"),
    "SAR": (4, "sar|sr|ريال"),
    "EGP": (50, "egp|جنيه"),
    "MAD": (10.5, "mad|dh|dhs|درهم"),
    "ZAR": (20, "zar|rand"),
    "BRL": (6, "r$|brl|reais|real"),
    "MXN": (20, "mxn|mx$|pesos|$"),
    "ARS": (1000, "ars|ar$|pesos|$"),
    "CLP": (1000, "clp|pesos|$"),
    "COP": (4400, "cop|pesos|$"),
    "PEN": (4, "pen|s/|soles|sol"),
}


def fold(s: str) -> str:
    """Lower-case + strip accents, character by character, so length never changes."""
    out = []
    for c in s:
        if c == "İ":
            out.append("i")
            continue
        base = "".join(ch for ch in unicodedata.normalize("NFD", c) if unicodedata.category(ch) != "Mn")
        low = base.lower()
        if len(low) == 1:
            out.append(low)
        else:
            lc = c.lower()
            out.append(lc if len(lc) == 1 else c)
    return "".join(out)


def _split(value) -> list:
    return [w.strip() for w in (value or "").split("|") if w.strip()]


def _alt(words, nb=False) -> list:
    """Regex alternatives for a word list. Trailing * = any ending; boundaries unless nb."""
    parts = []
    for w in words:
        stem = w.endswith("*")
        w = fold(w.rstrip("*"))
        if not w:
            continue
        e = re.escape(w)
        if nb:
            parts.append(e)
            continue
        lead = r"(?<!\w)" if re.match(r"\w", w[0]) else ""
        tail = (r"\w*" if stem else r"(?!\w)") if re.match(r"\w", w[-1]) else ""
        parts.append(lead + e + tail)
    return parts


# Ukrainian/Russian speakers live all over Europe: their posts show up in local groups too.
for _c in "SK CZ PL DE AT HU RO BG IT ES PT FR NL GB IE CH BE FI SE NO DK LT LV GR CY HR SI RS ME BA MK".split():
    _l, _cur = COUNTRIES[_c]
    COUNTRIES[_c] = (_l + "".join(f",{x}" for x in ("uk", "ru") if x not in _l.split(",")), _cur)


def country_info(country: str) -> tuple:
    """→ (language codes, currency codes) for an ISO country code ('' / unknown → all languages)."""
    langs, curs = COUNTRIES.get((country or "").upper(), ("", ""))
    return [l for l in langs.split(",") if l], [c for c in curs.split(",") if c]


def resolve_languages(country: str, override: str = "auto") -> list:
    """Languages to use. override: 'auto' (by country + English), 'all', or 'de,fr,en'."""
    ov = (override or "auto").strip().lower()
    if ov == "all":
        return sorted(LANGS)
    if ov != "auto":
        chosen = [l.strip() for l in ov.split(",") if l.strip() in LANGS]
        return chosen or ["en"]
    langs, _ = country_info(country)
    out = [l for l in langs if l in LANGS]
    if "en" not in out:
        out.append("en")
    if not langs:                          # unknown country → be generous
        return sorted(LANGS)
    return out


def currency_limits(code: str) -> dict:
    """Plausible monthly-rent range and default colour bands for a currency."""
    mult = CURRENCIES.get(code, CURRENCIES["EUR"])[0]

    def nice(v):
        if v <= 0:
            return 0
        p = 10 ** (len(str(int(v))) - 2) if v >= 100 else 1
        return int(round(v / p) * p) if v >= 100 else round(v, 1)

    return {
        "code": code, "mult": mult,
        "rent_min": 150 * mult, "rent_max": 8000 * mult,
        "util_min": 8 * mult, "util_max": 400 * mult,
        "low": nice(800 * mult), "high": nice(1000 * mult), "slider_max": nice(2500 * mult),
    }


class _Stop(set):
    """Set of non-street words, plus word stems (prefix match)."""
    def __init__(self, words, stems):
        super().__init__(words)
        self.stems = stems

    def __contains__(self, w):
        return set.__contains__(self, w) or (len(w) >= 4 and w.startswith(self.stems))


class Lexicon:
    """Compiled matchers for a set of languages and currencies."""

    def __init__(self, langs, currencies):
        self.langs = list(langs)
        self.currencies = list(currencies) or ["EUR"]

        def words(key):
            return [w for l in self.langs for w in _split(LANGS[l].get(key))]

        def alt(key, extra=()):
            parts = []
            for l in self.langs:
                parts += _alt(_split(LANGS[l].get(key)), bool(LANGS[l].get("nb")))
            parts += _alt(list(extra))
            return "|".join(sorted(set(parts), key=len, reverse=True)) or r"(?!x)x"

        self.words = words
        self.rent = re.compile(alt("rent"))
        self.offer = re.compile(alt("offer"))
        self.seek = re.compile(alt("seek"))
        self.sale = re.compile(alt("sale"))
        util, incl, excl = alt("util"), alt("incl"), alt("excl")
        gap = r"\.?[^\n.;]{0,14}?"
        self.util_alt = util
        def phrases(key):                      # multi-word entries already say everything on their own
            ws = [w for w in words(key) if " " in w.strip()]
            return "|".join(sorted(set(_alt(ws)), key=len, reverse=True)) or r"(?!x)x"

        self.included = re.compile(rf"(?:{incl}){gap}(?:{util})|(?:{util}){gap}(?:{incl})|{alt('incl_solo')}|{phrases('incl')}")
        self.not_included = re.compile(rf"(?:{excl}){gap}(?:{util})|(?:{util}){gap}(?:{excl})|{alt('excl_solo')}|{phrases('excl')}")
        self.util_status = re.compile(rf"^\s*(?:(?:{alt('prep')})\s+)?(?:{util})\W{{0,3}}(?:{incl}|{excl})")
        self.total_words = alt("total")
        self.deposit = alt("deposit")
        self.fee = alt("fee")
        self.parking = alt("parking")
        self.prep = alt("prep")
        self.exclude_before = re.compile(rf"(?:{self.deposit}|{self.fee}|{self.parking})[^\d\n]{{0,18}}$")
        self.exclude_after = re.compile(rf"^\s*(?:[+/\-]\s*)?(?:\w{{1,4}}\s+)?(?:{self.deposit}|{self.fee}|{self.parking})")
        self.energy_before = re.compile(rf"(?:{util})[^\d\n]{{0,25}}$")
        self.energy_after = re.compile(rf"^\s*(?:(?:{self.prep})\s+)?(?:{util})")
        self.explicit_total_before = re.compile(rf"(?:=|{self.total_words})\s*:?\s*$")
        self.rooms = re.compile(alt("rooms"))
        self.studio = re.compile(alt("studio"))
        self.imm = re.compile(alt("imm"))
        self.avail = re.compile(rf"(?:{alt('avail')})\W{{0,12}}$")
        self.noagency = re.compile(alt("noagency"))
        self.addr_label = alt("addr_label")
        self.st_pre = alt("st_pre")
        self.st_post = alt("st_post")
        self.has_street_words = bool(words("st_pre") or words("st_post"))
        # room aliases ("bilocale=2")
        self.alias = {}
        for l in self.langs:
            for item in _split(LANGS[l].get("alias")):
                if "=" in item:
                    k, v = item.rsplit("=", 1)
                    self.alias[fold(k.strip())] = v.strip()
        self.alias_re = re.compile("|".join(_alt(list(self.alias), False)) or r"(?!x)x") if self.alias else None
        # features → English labels
        feats = {}
        for l in self.langs:
            for label, ws in (LANGS[l].get("feat") or {}).items():
                feats.setdefault(label, []).extend(_split(ws))
        self.features = [(label, re.compile("|".join(_alt(ws, any(LANGS[l].get("nb") for l in self.langs))))) for label, ws in feats.items()]
        # words that are never street names
        stop, stems = set(), set()
        for key in ("price", "rent", "util", "deposit", "fee", "parking", "rooms", "studio", "avail", "imm", "addr_label", "total"):
            for w in words(key):
                star = w.endswith("*")
                w = fold(w.rstrip("*"))
                if " " not in w and w:
                    stop.add(w.rstrip("."))
                    if star or key in ("rent", "sale", "seek", "offer"):
                        stems.add(w.rstrip(".")[:max(4, len(w) - 3)])
        stop |= {"tel", "phone", "telefon", "call", "contact", "whatsapp", "viber", "email", "mail", "www", "http", "https",
                 "ref", "id", "no", "nr", "number", "tel.", "mob", "mobil", "gsm", "sms", "dm", "pm"}
        self.stop = _Stop(stop, tuple(stems))
        self._build_money()

    # ── money ───────────────────────────────────────────────────────────────
    def _build_money(self):
        self.tok2cur = {}                              # folded token -> [(code, multiplier)]
        order = list(self.currencies) + [c for c in ("EUR", "USD", "GBP") if c not in self.currencies]
        for code in order:
            for raw in _split(CURRENCIES[code][1]):
                tok, _, m = raw.partition(":")
                self.tok2cur.setdefault(fold(tok), []).append((code, float(m) if m else 1.0))
        latin = r"[A-Za-z\u00c0-\u024f\u0400-\u04ff\u0370-\u03ff\u0600-\u06ff\u0590-\u05ff]"
        toks, toks_lead = [], []
        for t in sorted(self.tok2cur, key=len, reverse=True):
            e = re.escape(t)
            tail = r"(?![\w²\d])" if re.match(latin, t[-1]) else ""
            toks.append(e + tail)
            toks_lead.append((r"(?<!\w)" if re.match(latin, t[0]) else "") + e + tail)
        tok = "|".join(toks)
        tok_lead = "|".join(toks_lead)
        num = r"(?:\d{1,3}(?:[ .,'  ]\d{3})+(?:[.,]\d{1,2})?|\d{1,9}(?:[.,]\d{1,2})?)"
        self.num = num
        self.tok = tok
        self.money = re.compile(rf"(?:(?<![\d.,])(?P<n1>{num})\s*(?P<t1>{tok})|(?P<t2>{tok_lead})\s*(?P<n2>{num}))")
        self.equals_total = re.compile(rf"=\s*(?P<n>{num})\s*(?P<t>{tok})")
        self.plus_util = re.compile(
            rf"(?<![\d.,])(?P<rent>\d{{3,7}})\s*(?:{tok})?\s*\+\s*(?P<en>\d{{2,6}})\s*(?:{tok})?\s*(?:(?:{self.prep})\s+)?(?:{self.util_alt})")

    def resolve_currency(self, token: str):
        cands = self.tok2cur.get(fold(token), [])
        for code in self.currencies:
            for c, m in cands:
                if c == code:
                    return c, m
        return cands[0] if cands else (self.currencies[0], 1.0)


def parse_amount(s: str) -> float:
    """'1 200' → 1200, '1.200,50' → 1200.5, '1,200' → 1200, '1200.50' → 1200.5, '2,5' → 2.5"""
    s = s.strip().replace(" ", " ").replace(" ", " ").replace("'", " ")
    if " " in s:
        s = s.replace(" ", "")
    has_dot, has_comma = "." in s, "," in s
    if has_dot and has_comma:
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        s = s.replace("." if dec == "," else ",", "").replace(dec, ".")
    elif has_dot or has_comma:
        sep = "." if has_dot else ","
        parts = s.split(sep)
        if len(parts) > 2 or (len(parts[-1]) == 3 and 1 <= len(parts[0]) <= 3):
            s = "".join(parts)                      # thousands separator
        else:
            s = ".".join(parts)                     # decimal separator
    try:
        return float(s)
    except ValueError:
        return 0.0


@lru_cache(maxsize=64)
def build(langs: tuple, currencies: tuple) -> Lexicon:
    return Lexicon(langs, currencies)


def lexicon_for(country: str, languages: str = "auto") -> Lexicon:
    langs = resolve_languages(country, languages)
    _, curs = country_info(country)
    if not curs:
        curs = ["EUR"]
    return build(tuple(langs), tuple(curs))
