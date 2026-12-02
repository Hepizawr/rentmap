
DISTRICTS: dict = {}


def districts_for(city: str) -> list:
    return DISTRICTS.get((city or "").strip().lower(), [])


ALIASES: dict = {}
