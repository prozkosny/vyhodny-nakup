import pytest

from vyhodny_nakup.cache import Cache
from vyhodny_nakup.recipes import lookup, normalize_key, save

RECIPE = {
    "title": "Svíčková na smetaně",
    "servings": 4,
    "ingredients": [
        {"name": "hovězí zadní", "qty": 800, "unit": "gramů"},
        {"name": "smetana ke šlehání", "qty": 0.5, "unit": "litr"},
        {"name": "vejce", "qty": 2, "unit": "kusy"},
        {"name": "sůl", "qty": None, "unit": "špetka"},
    ],
    "steps": ["Uvař."],
}


@pytest.mark.parametrize(
    "text",
    ["buřt guláš", "buřtguláš", "Buřt-guláš", "Mám chuť na buřt guláš", "chci buřt guláš!"],
)
def test_normalize_variants(text: str) -> None:
    assert normalize_key(text) == "burtgulas"


def test_normalize_fillers() -> None:
    assert normalize_key("Dal bych si recept na svíčkovou") == "svickovou"
    assert normalize_key("něco jako Svíčková") == "svickova"


def test_lookup_exact_and_miss() -> None:
    c = Cache(":memory:")
    assert lookup(c, "svíčková") == {"hit": False, "key": "svickova"}
    save(c, "Svíčková na smetaně", [RECIPE])
    hit = lookup(c, "mám chuť na svickova na smetane")
    assert hit["hit"] and hit["key"] == "svickovanasmetane"
    assert hit["recipes"][0]["title"] == "Svíčková na smetaně"


def test_lookup_fuzzy_threshold() -> None:
    c = Cache(":memory:")
    save(c, "svíčková na smetaně", [RECIPE])
    # typo -> hit
    assert lookup(c, "svickova na smetan")["key"] == "svickovanasmetane"
    # a shorter craving is a different dish request (ratio ~64 < 88) -> miss
    assert lookup(c, "svickova")["hit"] is False


def test_save_normalizes_units() -> None:
    c = Cache(":memory:")
    assert save(c, "svíčková", [RECIPE]) == {"saved": 1, "key": "svickova"}
    units = [i["unit"] for i in c.get_recipes("svickova")[0]["ingredients"]]
    assert units == ["g", "l", "ks", "špetka"]


@pytest.mark.parametrize(
    "recipes, msg",
    [
        ([], "1 až 3"),
        ([RECIPE] * 4, "1 až 3"),
        ([{"title": "", "ingredients": [{"name": "x"}]}], "název"),
        ([{"title": "A", "ingredients": []}], "suroviny"),
        ([{"title": "A", "ingredients": [{"name": " "}]}], "surovina č. 1"),
        ([{"title": "A", "ingredients": [{"name": "x", "qty": "500"}]}], "qty"),
        ([{"title": "A", "ingredients": [{"name": "x", "unit": 5}]}], "unit"),
    ],
)
def test_save_validation(recipes: list, msg: str) -> None:
    with pytest.raises(ValueError, match=msg):
        save(Cache(":memory:"), "guláš", recipes)
