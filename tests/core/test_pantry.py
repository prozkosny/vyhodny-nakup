from vyhodny_nakup.models import Ingredient
from vyhodny_nakup.pantry import split_home

INGS = [
    Ingredient("cibule žlutá", 1, "ks"),
    Ingredient("mrkev", 2, "ks"),
    Ingredient("hovězí zadní", 800, "g"),
    Ingredient("sůl"),
]


def test_empty_home_buys_everything() -> None:
    to_buy, at_home = split_home(INGS, [])
    assert to_buy == INGS and at_home == []


def test_split() -> None:
    to_buy, at_home = split_home(INGS, ["Cibule", "mrkev", "sul"])
    assert [i.name for i in at_home] == ["cibule žlutá", "mrkev", "sůl"]
    assert [i.name for i in to_buy] == ["hovězí zadní"]


def test_unrelated_home_item_no_match() -> None:
    to_buy, at_home = split_home(INGS, ["mléko", "vepřové"])
    assert at_home == []
