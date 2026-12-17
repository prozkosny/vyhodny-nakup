"""Split recipe ingredients into what to buy and what the user already has at home."""

from __future__ import annotations

from rapidfuzz import fuzz

from vyhodny_nakup.models import Ingredient
from vyhodny_nakup.recipes import strip_diacritics

_RATIO = 85
_STEM = 4


def _norm(text: str) -> str:
    return " ".join(strip_diacritics(text.lower()).split())


def _stem_match(home: str, ingredient: str) -> bool:
    ing_words = ingredient.split()
    for w in home.split():
        stem = w[:_STEM] if len(w) >= _STEM else w
        if len(w) < _STEM:
            if w not in ing_words:
                return False
        elif not any(iw.startswith(stem) for iw in ing_words):
            return False
    return bool(home.split())


def _is_home(ingredient: str, home: list[str]) -> bool:
    ing = _norm(ingredient)
    for h in home:
        hn = _norm(h)
        if not hn:
            continue
        if fuzz.token_set_ratio(hn, ing) >= _RATIO or _stem_match(hn, ing):
            return True
    return False


def split_home(
    ingredients: list[Ingredient], home: list[str]
) -> tuple[list[Ingredient], list[Ingredient]]:
    to_buy: list[Ingredient] = []
    at_home: list[Ingredient] = []
    for ing in ingredients:
        (at_home if home and _is_home(ing.name, home) else to_buy).append(ing)
    return to_buy, at_home
