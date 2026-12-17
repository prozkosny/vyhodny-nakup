import pytest

from vyhodny_nakup.ingredients import matches, search_terms, to_base


@pytest.mark.parametrize(
    "qty, unit, expected",
    [
        (0.5, "kg", (500.0, "g")),
        (200, "g", (200.0, "g")),
        (1, "l", (1000.0, "ml")),
        (2, "dl", (200.0, "ml")),
        (3, "kus", (3.0, "ks")),
        (2, "stroužek", None),
        (1, "lžíce", None),
        (None, "g", None),
        (1, None, None),
    ],
)
def test_to_base(qty, unit, expected) -> None:
    assert to_base(qty, unit) == expected


def test_search_terms_synonym() -> None:
    assert search_terms("Hovězí zadní") == ["hovězí zadní", "hovězí maso"]
    assert search_terms("hladká mouka") == ["mouka hladká", "mouka"]


def test_search_terms_fallback() -> None:
    assert search_terms("Kachní prsa") == ["kachní prsa", "kachní"]
    assert search_terms("koriandr") == ["koriandr"]


def test_matches() -> None:
    assert matches("smetana", "Smetany ke šlehání 31% 250 ml")
    assert matches("hovězí maso", "Hovězí maso zadní bez kosti")
    assert not matches("hovězí maso", "Vepřové maso plec")
    assert not matches("mouka", "Moučník čokoládový")
    assert not matches("12", "anything")
