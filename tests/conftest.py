import pytest

from rentmap import db
from rentmap.parsers import cities


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("RENTMAP_HOME", str(tmp_path))
    db._initialised.clear()
    return tmp_path


@pytest.fixture(autouse=True)
def fictional_city(monkeypatch):
    """Districts of a made-up city, so the district feature is tested without any real city built in."""
    monkeypatch.setitem(cities.DISTRICTS, "springfield", ["Centrum", "Nová Štvrť", "Vinohrady", "Lúky", "Horná Ves", "Záhrady", "Dolná Ves"])
    monkeypatch.setitem(cities.ALIASES, "луки", "Lúky")
