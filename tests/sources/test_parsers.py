from datetime import date
from pathlib import Path

import pytest

from vyhodny_nakup.sources import AkcniCeny, Kupi, Letakomat
from vyhodny_nakup.sources.base import parse_amount, parse_czk
from vyhodny_nakup.sources.kupi import infer_date

FIXTURES = Path(__file__).parent.parent / "fixtures"
TODAY = date(2026, 12, 17)


def _load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _find(offers, shop, price):
    hits = [o for o in offers if o.shop == shop and o.price == pytest.approx(price)]
    assert hits, f"{shop} {price} not in {[(o.shop, o.price) for o in offers]}"
    return hits[0]


@pytest.mark.parametrize(
    "text,expected",
    [
        ("19,90 Kč", 19.9),
        ("19,90 Kč", 19.9),
        ("21.90", 21.9),
        ("1 299,- Kč", 1299.0),
        ("cena 24 Kč", 24.0),
    ],
)
def test_parse_czk(text, expected):
    assert parse_czk(text) == pytest.approx(expected)


def test_parse_czk_invalid():
    with pytest.raises(ValueError):
        parse_czk("Cena v letáku")


@pytest.mark.parametrize(
    "text,expected",
    [
        ("200 g", (200.0, "g")),
        ("1,5 kg", (1500.0, "g")),
        ("0,5 l", (500.0, "ml")),
        ("500ml", (500.0, "ml")),
        ("10 ks", (10.0, "ks")),
        ("4x250 ml", (1000.0, "ml")),
        ("4 x 250 ml", (1000.0, "ml")),
        ("/akce/smetana-ke-slehani-31-200-00-g/", (200.0, "g")),
        ("Krajanka Zakysaná krémová smetana 130g, vybrané druhy", (130.0, "g")),
        ("200-g", (200.0, "g")),
        ("Kunín Smetana 31%, 200 g • 100 g = 12,45 Kč", (200.0, "g")),
        (" / 200 g", (200.0, "g")),
    ],
)
def test_parse_amount(text, expected):
    assert parse_amount(text) == expected


@pytest.mark.parametrize("text", ["", "Kunín Smetana ke šlehání 31 %", "3 lžíce"])
def test_parse_amount_none(text):
    assert parse_amount(text) is None


def test_akcniceny_parse():
    offers = AkcniCeny().parse(_load("akcniceny_smetana.html"), TODAY)
    cba = _find(offers, "CBA", 21.90)
    assert cba.product == "Kunín Smetana ke šlehání 31 %"
    assert (cba.pack_qty, cba.pack_unit) == (200.0, "g")
    assert cba.valid_to == date(2026, 12, 31)
    assert cba.club_only is False
    assert cba.url == "https://www.akcniceny.cz/akce/smetana-ke-slehani-31-200-00-g/"
    # Albert: regular price + app price as an extra club-only offer
    assert _find(offers, "Albert", 24.90).club_only is False
    albert_app = _find(offers, "Albert", 19.90)
    assert albert_app.club_only is True
    assert albert_app.valid_to == date(2026, 12, 20)
    # Tesco Clubcard price
    assert _find(offers, "Tesco", 12.90).club_only is True
    assert _find(offers, "Tesco", 12.90).pack_qty == 130.0
    # Footnote "* cena pro členy klubu" marks the only price as club-only
    assert _find(offers, "Hruška", 26.90).club_only is True
    assert all(o.source == "akcniceny" for o in offers)


def test_akcniceny_skips_expired():
    offers = AkcniCeny().parse(_load("akcniceny_smetana.html"), date(2026, 12, 25))
    assert all(o.valid_to >= date(2026, 12, 25) for o in offers)
    assert not [o for o in offers if o.shop == "Albert"]


def test_kupi_parse():
    offers = Kupi().parse(_load("kupi_smetana.html"), TODAY)
    albert = _find(offers, "Albert supermarket", 19.90)
    assert albert.product == "Smetana ke šlehání Mlékárna Kunín 31%"
    assert (albert.pack_qty, albert.pack_unit) == (200.0, "g")
    assert albert.club_only is True
    assert albert.valid_to == date(2026, 12, 20)
    assert albert.url == "https://www.kupi.cz/sleva/smetana-ke-slehani-mlekarna-kunin-31"
    # Year rollover: "do soboty 2. 1." -> 2027
    assert _find(offers, "Tesco", 24.90).valid_to == date(2027, 1, 2)
    assert _find(offers, "CBA", 21.90).club_only is False
    # Duplicated rows (recommended + full list) are collapsed
    keys = [(o.product, o.shop, o.price, o.pack_qty, o.valid_to, o.club_only) for o in offers]
    assert len(keys) == len(set(keys))
    assert len([o for o in offers if o.shop == "Albert supermarket"]) == 1
    # Second product is paired with its own rows
    assert _find(offers, "Globus", 19.90).product == "Smetana ke šlehání Olma 33%"


def test_kupi_infer_date():
    assert infer_date(20, 12, TODAY) == date(2026, 12, 20)
    assert infer_date(2, 1, TODAY) == date(2027, 1, 2)
    assert infer_date(10, 12, TODAY) == date(2026, 12, 10)


def test_letakomat_parse():
    offers = Letakomat().parse(_load("letakomat_smetana.html"), TODAY)
    # Leaflet-title cards ("Cena v letáku") skipped, duplicate Lidl card collapsed
    assert len(offers) == 3
    lidl = _find(offers, "Lidl", 24.90)
    assert lidl.product == "PILOS Zakysaná smetana, 400 g, 16 % tuku"
    assert (lidl.pack_qty, lidl.pack_unit) == (400.0, "g")
    assert lidl.valid_to == date(2026, 12, 20)
    assert lidl.url.startswith("https://www.letakomat.cz/lidl/")
    assert _find(offers, "Albert", 19.90).club_only is True
    assert _find(offers, "Tesco", 19.90).pack_qty == 180.0


@pytest.mark.parametrize("cls", [AkcniCeny, Kupi, Letakomat])
def test_parsers_tolerate_garbage(cls):
    assert cls().parse("<html><body><p>nic</p></body></html>", TODAY) == []
    assert cls().parse("", TODAY) == []
