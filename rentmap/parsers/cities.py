"""City districts — help locate a listing when the post has no exact address.
Optional: to teach rentmap the district names of your city, add an entry to DISTRICTS (key is the lowercase
city name). Without one, street + number lookups still work anywhere."""

DISTRICTS: dict = {}
# e.g. DISTRICTS["springfield"] = ["Centrum", "Vinohrady", "Lúky"]


def districts_for(city: str) -> list:
    return DISTRICTS.get((city or "").strip().lower(), [])


# Optional spellings in other alphabets → canonical district names, e.g. {"луки": "Lúky"}
ALIASES: dict = {}
