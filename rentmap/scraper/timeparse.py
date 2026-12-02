"""Parses post timestamps shown by the Facebook UI ("2h", "Yesterday at 10:30", "12 листопада", …)."""
import re
from datetime import datetime, timedelta

MONTHS = {}
def _fold(x: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", x.lower()) if unicodedata.category(c) != "Mn")


for i, names in enumerate([
    "january jan januára január leden ledna січня січень января январь januar janvier janv enero ene janeiro gennaio gen januari styczeń stycznia styczen január ianuarie ocak ocak januar tammikuu tammikuuta януари siječnja sijecnja siječanj",
    "february feb februára február únor února лютого лютий февраля февраль februar février fevrier févr fevr febrero febrero fevereiro fev febbraio lutego luty február februarie şubat subat helmikuu helmikuuta февруари veljače veljaca",
    "march mar marca marec březen března березня березень марта март märz marz mars marzo março marco maart marzec március marts martie mart maaliskuu maaliskuuta мар марч ožujka ozujka",
    "april apr apríla apríl duben dubna квітня квітень апреля апрель avril avr abril abr aprile aprilie kwiecień kwietnia kwiecien április nisan huhtikuu huhtikuuta април travnja travanj",
    "may mája máj květen května травня травень мая май mai maj mayo maio maggio mag mei maja május mayıs mayis toukokuu toukokuuta мая svibnja svibanj",
    "june jun júna jún červen června червня червень июня июнь juni juin junio junho giugno giu czerwiec czerwca június iunie haziran kesäkuu kesäkuuta юни lipnja lipanj",
    "july jul júla júl červenec července липня липень июля июль juli juillet juil julio julho luglio lug lipiec lipca július iulie temmuz heinäkuu heinäkuuta юли srpnja srpanj",
    "august aug augusta august srpen srpna серпня серпень августа август août aout agosto ago augustus sierpień sierpnia sierpien augusztus ağustos agustos elokuu elokuuta август kolovoza kolovoz",
    "september sep sept septembra september září září вересня вересень сентября сентябрь septembre septiembre setembro settembre wrzesień września wrzesien wrzesnia szeptember septembrie eylül eylul syyskuu syyskuuta септември rujna rujan",
    "october oct októbra október říjen října жовтня жовтень октября октябрь oktober octobre octubre oct outubro ottobre październik października pazdziernik pazdziernika október octombrie ekim lokakuu lokakuuta октомври listopada",
    "november nov novembra november listopad listopadu листопада листопад ноября ноябрь novembre noviembre novembro novembre listopada listopad november noiembrie kasım kasim marraskuu marraskuuta ноември studenoga studeni",
    "december dec decembra december prosinec prosince грудня грудень декабря декабрь dezember dez décembre decembre diciembre dic dezembro dicembre grudzień grudnia grudzien december decembrie aralık aralik joulukuu joulukuuta декември prosinca",
], start=1):
    for n in names.split():
        MONTHS[n] = i
        MONTHS[_fold(n)] = i

_JUST = re.compile(r"^(just now|now|prave teraz|teraz|щойно|только что|prave ted|gerade eben|jetzt|a l'instant|a linstant|a l instant|ahora mismo|ahora|agora mesmo|agora|adesso|proprio ora|zojuist|nu|przed chwila|teraz|most|akkor|acum|simdi|az once|nyss|nu|na|juuri nyt|akkurat nå|akkurat na|ravnokar|upravo|сега|току-що)$", re.I)
_YEST = re.compile(r"(yesterday|vcera|вчора|вчера|gestern|hier|ayer|ontem|ieri|gisteren|wczoraj|tegnap|ieri|dun|dunku|igar|i går|i gar|eilen|jucer|jučer|вчера|dün|dun)", re.I)
_TODAY = re.compile(r"(today|dnes|сьогодні|сегодня|heute|aujourd|hoy|hoje|oggi|vandaag|dzisiaj|dzis|ma|astazi|bugun|idag|i dag|tänään|tanaan|danas|днес|danes)", re.I)
_REL = re.compile(r"^(\d+)\s*(?:·\s*)?(?P<u>[^\W\d_]+)\.?$", re.I)
_HM = re.compile(r"(\d{1,2}):(\d{2})")
UNITS = [  # (prefixes, seconds); input is accent-folded first
    (("s", "sec", "sek", "с", "seg", "sn", "sekunt", "second"), 1),
    (("m", "min", "мин", "хв", "минут", "хвил", "mn", "dk", "perc", "minuut", "minuten", "minut"), 60),
    (("h", "hr", "hrs", "hour", "hod", "ч", "год", "час", "std", "stunde", "heure", "hora", "ora", "uur", "godz", "ore", "timme", "time", "tim", "tunti", "sat", "saat", "ora", "ore", "t", "u", "g"), 3600),
    (("d", "day", "dn", "дн", "дні", "ден", "д", "tag", "jour", "dia", "giorno", "giorni", "dag", "dzien", "dni", "nap", "zi", "zile", "gun", "dygn", "paiva", "dan", "dana", "dni", "j", "g"), 86400),
    (("w", "wk", "week", "týž", "tyz", "тиж", "нед", "woche", "wochen", "sem", "semaine", "semana", "settimana", "settimane", "tydz", "het", "hét", "saptamana", "hafta", "vecka", "uge", "uke", "viikko", "tjedan", "tjedna", "седм"), 7 * 86400),
]


def _unit_seconds(u: str):
    u = u.lower().rstrip(".")
    for prefixes, sec in UNITS:
        if u in prefixes:
            return sec
    for prefixes, sec in sorted(UNITS, key=lambda x: -max(len(p) for p in x[0])):
        if any(len(p) > 2 and u.startswith(p) for p in prefixes):
            return sec
    return None


def parse_fb_time(text: str, now: datetime = None):
    """→ datetime | None"""
    now = now or datetime.now()
    t = _fold(re.sub(r"\s+", " ", (text or "").replace("\u00a0", " ")).strip(" ·"))
    if not t or len(t) > 40:
        return None
    if _JUST.match(t):
        return now
    if m := _REL.match(t):
        sec = _unit_seconds(m["u"])
        if sec:
            return now - timedelta(seconds=int(m[1]) * sec)
    hm = _HM.search(t)
    base = None
    if _YEST.search(t):
        base = now - timedelta(days=1)
    elif _TODAY.search(t):
        base = now
    if base:
        return base.replace(hour=int(hm[1]), minute=int(hm[2])) if hm else base
    # "12 November [2025] [at 10:30]", "November 12", "12. novembra", "12 листопада"
    m = re.search(r"(\d{1,2})\.?\s+([^\W\d_]+)\.?(?:\s+(\d{4}))?", t) or None
    day = mon = year = None
    if m and m[2].lower() in MONTHS:
        day, mon, year = int(m[1]), MONTHS[m[2].lower()], m[3]
    else:
        m = re.search(r"([^\W\d_]+)\.?\s+(\d{1,2})(?:,?\s+(\d{4}))?", t)
        if m and m[1].lower() in MONTHS:
            day, mon, year = int(m[2]), MONTHS[m[1].lower()], m[3]
    if day is None:
        return None
    y = int(year) if year else now.year
    try:
        d = datetime(y, mon, day, int(hm[1]) if hm else 0, int(hm[2]) if hm else 0)
    except ValueError:
        return None
    if not year and d > now + timedelta(days=1):
        d = d.replace(year=y - 1)
    return d
