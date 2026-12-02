import pytest

from rentmap import db


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("RENTMAP_HOME", str(tmp_path))
    db._initialised.clear()
    return tmp_path
