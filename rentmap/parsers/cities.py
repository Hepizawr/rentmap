"""City districts — help locate a listing when the post has no exact address.
To add your city, add a new entry to DISTRICTS (key is the lowercase city name)."""

DISTRICTS = {
    "bratislava": [
        "Staré Mesto", "Nové Mesto", "Ružinov", "Petržalka", "Karlova Ves", "Dúbravka", "Lamač",
        "Devín", "Devínska Nová Ves", "Záhorská Bystrica", "Rača", "Vajnory", "Podunajské Biskupice",
        "Vrakuňa", "Jarovce", "Rusovce", "Čunovo", "Krasňany", "Kramáre", "Nivy", "Trnávka", "Prievoz",
        "Ostredky", "Dlhé diely", "Železná studnička", "Dolné hony", "Zlaté piesky", "Slnečnice", "Viladomy",
    ],
}


def districts_for(city: str) -> list:
    return DISTRICTS.get((city or "").strip().lower(), [])


# Cyrillic spellings → canonical names (for posts written in Ukrainian/Russian)
ALIASES = {
    "петржалка": "Petržalka", "петржалці": "Petržalka", "ружинов": "Ružinov", "ружинові": "Ružinov",
    "старе место": "Staré Mesto", "старому месті": "Staré Mesto", "нове место": "Nové Mesto", "карлова вес": "Karlova Ves",
    "дубравка": "Dúbravka", "лямач": "Lamač", "раче": "Rača", "рача": "Rača",
}
