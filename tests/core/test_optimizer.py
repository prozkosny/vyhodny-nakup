from datetime import date

from vyhodny_nakup.models import Ingredient, Offer
from vyhodny_nakup.optimizer import pick_best, summarize

TODAY = date(2026, 12, 17)


def _o(product, shop, price, qty=None, unit=None, valid_to=TODAY, club=False) -> Offer:
    return Offer("kupi", product, shop, price, qty, unit, valid_to, club, None)


def test_pack_math_chooses_cheaper_total() -> None:
    ing = Ingredient("hovězí maso", 500, "g")
    offers = [
        _o("Hovězí maso mleté 200 g", "Lidl", 19.90, 200, "g"),
        _o("Hovězí maso 1 kg", "Albert", 89.0, 1000, "g"),
    ]
    line = pick_best(ing, offers, "hovězí maso", TODAY)
    assert line is not None
    assert line["shop"] == "Lidl" and line["packs"] == 3 and line["cost"] == 59.70
    assert line["need"] == "500 g" and line["unit_price"] == 99.5


def test_unit_conversion_kg_need() -> None:
    ing = Ingredient("hovězí maso", 1, "kg")
    offers = [
        _o("Hovězí maso 200 g", "Lidl", 19.90, 200, "g"),
        _o("Hovězí maso 1 kg", "Albert", 89.0, 1000, "g"),
    ]
    line = pick_best(ing, offers, "hovězí maso", TODAY)
    assert line["shop"] == "Albert" and line["packs"] == 1 and line["cost"] == 89.0


def test_expired_and_irrelevant_ignored() -> None:
    ing = Ingredient("smetana", 250, "ml")
    offers = [
        _o("Smetana ke šlehání 250 ml", "Tesco", 10.0, 250, "ml", valid_to=date(2026, 12, 16)),
        _o("Smetanový jogurt", "Billa", 5.0, 150, "g"),
        _o("Sýr smetanový", "Billa", 4.0, 250, "ml"),
        _o("Smetana ke šlehání 31%", "Albert", 29.9, 250, "ml", valid_to=None),
    ]
    line = pick_best(ing, offers, "smetana ke šlehání", TODAY)
    assert line["shop"] == "Albert" and line["valid_to"] is None


def test_none_when_no_candidates() -> None:
    assert pick_best(Ingredient("eidam"), [_o("Gouda", "Lidl", 30)], "eidam", TODAY) is None


def test_non_convertible_uses_unit_price_and_club_tiebreak() -> None:
    ing = Ingredient("eidam", 1, "balení")
    offers = [
        _o("Eidam 30% 100 g", "Lidl", 20.0, 100, "g", club=True),
        _o("Eidam 30% 400 g", "Kaufland", 60.0, 400, "g"),
    ]
    line = pick_best(ing, offers, "eidam", TODAY)
    assert line["shop"] == "Kaufland" and line["packs"] == 1 and line["cost"] == 60.0

    tie = [
        _o("Eidam 100 g", "Lidl", 20.0, 100, "g", club=True),
        _o("Eidam 100 g", "Penny", 20.0, 100, "g"),
    ]
    line = pick_best(Ingredient("eidam", 100, "g"), tie, "eidam", TODAY)
    assert line["shop"] == "Penny" and line["club"] is False


def test_summarize() -> None:
    lines = [
        {"shop": "Lidl", "cost": 59.7},
        {"shop": "Albert", "cost": 29.9},
        {"shop": "Lidl", "cost": 10.1},
    ]
    s = summarize(lines)
    assert s["by_shop"]["Lidl"]["subtotal"] == 69.8
    assert len(s["by_shop"]["Lidl"]["items"]) == 2
    assert s["total"] == 99.7


def test_grams_and_millilitres_are_comparable():
    from datetime import date as _d

    from vyhodny_nakup.models import Ingredient as _I
    from vyhodny_nakup.models import Offer as _O

    offers = [
        _O("akcniceny", "Smetana ke šlehání 31 % 200 g", "Ratio", 19.9, 200, "g", _d(2026, 12, 31)),
        _O("akcniceny", "Smetana ke šlehání 1 l", "Adam", 96.9, 1000, "ml", _d(2026, 12, 31)),
    ]
    best = pick_best(
        _I("smetana ke šlehání", 250, "ml"), offers, "smetana ke šlehání", _d(2026, 12, 17)
    )
    assert best["shop"] == "Ratio"
    assert best["packs"] == 2
    assert best["cost"] == 39.8
