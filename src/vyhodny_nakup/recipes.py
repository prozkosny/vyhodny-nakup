"""Craving -> cached recipes. Recipes are generated once by the LLM and cached forever."""

from __future__ import annotations

import re
import unicodedata

from rapidfuzz import fuzz

from vyhodny_nakup.cache import Cache

FUZZY_THRESHOLD = 88

_FILLERS = ["mam chut na", "dal bych si", "recept na", "neco jako", "chci"]

UNIT_ALIASES: dict[str, str] = {
    "kg": "kg",
    "kilo": "kg",
    "g": "g",
    "gr": "g",
    "gram": "g",
    "gramu": "g",
    "gramy": "g",
    "l": "l",
    "litr": "l",
    "litru": "l",
    "litry": "l",
    "dl": "dl",
    "ml": "ml",
    "ks": "ks",
    "kus": "ks",
    "kusy": "ks",
    "kusu": "ks",
    "lzice": "lžíce",
    "lzic": "lžíce",
    "lzicka": "lžička",
    "lzicky": "lžička",
    "lzicek": "lžička",
    "spetka": "špetka",
    "strouzek": "stroužek",
    "strouzky": "stroužek",
    "strouzku": "stroužek",
    "baleni": "balení",
}


def strip_diacritics(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def normalize_key(text: str) -> str:
    t = strip_diacritics(text.lower())
    t = re.sub(r"[^\w\s]|_", " ", t)
    t = " ".join(t.split())
    for filler in _FILLERS:
        t = re.sub(rf"\b{filler}\b", " ", t)
    return re.sub(r"\s+", "", t)


def normalize_unit(unit: str | None) -> str | None:
    if unit is None:
        return None
    u = unit.strip().lower().rstrip(".")
    if not u:
        return None
    return UNIT_ALIASES.get(strip_diacritics(u), u)


def lookup(cache: Cache, craving: str) -> dict:
    key = normalize_key(craving)
    recipes = cache.get_recipes(key)
    if recipes is not None:
        return {"hit": True, "key": key, "recipes": recipes}
    best_key, best_score = None, 0.0
    for k in cache.recipe_keys():
        score = fuzz.ratio(key, k)
        if score > best_score:
            best_key, best_score = k, score
    if best_key is not None and best_score >= FUZZY_THRESHOLD:
        return {"hit": True, "key": best_key, "recipes": cache.get_recipes(best_key)}
    return {"hit": False, "key": key}


def _is_number(v: object) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool)


def _validate_recipe(i: int, r: object) -> dict:
    if not isinstance(r, dict):
        raise ValueError(f"Recept č. {i} musí být objekt.")
    title = r.get("title")
    if not isinstance(title, str) or not title.strip():
        raise ValueError(f"Recept č. {i} nemá název (title).")
    ings = r.get("ingredients")
    if not isinstance(ings, list) or not ings:
        raise ValueError(f"Recept „{title}“ nemá žádné suroviny (ingredients).")
    out_ings = []
    for j, ing in enumerate(ings, 1):
        if not isinstance(ing, dict):
            raise ValueError(f"Recept „{title}“: surovina č. {j} musí být objekt.")
        name = ing.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"Recept „{title}“: surovina č. {j} nemá název (name).")
        where = f"Recept „{title}“, surovina „{name}“"
        qty = ing.get("qty")
        if qty is not None and not _is_number(qty):
            raise ValueError(f"{where}: množství (qty) musí být číslo nebo null.")
        unit = ing.get("unit")
        if unit is not None and not isinstance(unit, str):
            raise ValueError(f"{where}: jednotka (unit) musí být text nebo null.")
        out_ings.append({"name": name.strip(), "qty": qty, "unit": normalize_unit(unit)})
    servings = r.get("servings")
    if servings is not None and not _is_number(servings):
        raise ValueError(f"Recept „{title}“: počet porcí (servings) musí být číslo nebo null.")
    steps = r.get("steps") or []
    if not isinstance(steps, list) or not all(isinstance(s, str) for s in steps):
        raise ValueError(f"Recept „{title}“: postup (steps) musí být seznam textů.")
    return {"title": title.strip(), "ingredients": out_ings, "servings": servings, "steps": steps}


def save(cache: Cache, craving: str, recipes: list[dict]) -> dict:
    key = normalize_key(craving)
    if not key:
        raise ValueError("Chuť (craving) je prázdná.")
    if not isinstance(recipes, list) or not 1 <= len(recipes) <= 3:
        raise ValueError("Pošli 1 až 3 recepty.")
    clean = [_validate_recipe(i, r) for i, r in enumerate(recipes, 1)]
    cache.put_recipes(key, craving, clean)
    return {"saved": len(clean), "key": key}
