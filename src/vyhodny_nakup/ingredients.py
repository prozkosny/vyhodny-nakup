"""Ingredient helpers: unit conversion, leaflet search terms, product relevance."""

from __future__ import annotations

import re
from functools import cache
from pathlib import Path

import yaml

from vyhodny_nakup.recipes import strip_diacritics

_SYNONYMS_PATH = Path(__file__).parent / "data" / "synonyms.yaml"

_TO_BASE: dict[str, tuple[float, str]] = {
    "kg": (1000.0, "g"),
    "g": (1.0, "g"),
    "l": (1000.0, "ml"),
    "dl": (100.0, "ml"),
    "ml": (1.0, "ml"),
    "ks": (1.0, "ks"),
    "kus": (1.0, "ks"),
    "kusy": (1.0, "ks"),
}


def to_base(qty: float | None, unit: str | None) -> tuple[float, str] | None:
    if qty is None or unit is None:
        return None
    conv = _TO_BASE.get(unit.strip().lower())
    if conv is None:
        return None
    factor, base = conv
    return qty * factor, base


def _norm(text: str) -> str:
    return " ".join(strip_diacritics(text.lower()).split())


@cache
def _synonyms() -> dict[str, list[str]]:
    with _SYNONYMS_PATH.open(encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    return {_norm(k): [str(t).lower() for t in v] for k, v in raw.items()}


def search_terms(name: str) -> list[str]:
    clean = " ".join(name.lower().split())
    syn = _synonyms().get(_norm(clean))
    if syn:
        return syn[:2]
    words = clean.split()
    if len(words) >= 2:
        return [clean, " ".join(words[:-1])]
    return [clean]


def _tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", _norm(text)) if not any(c.isdigit() for c in t)]


def matches(term: str, product_name: str) -> bool:
    term_tokens = [t for t in _tokens(term) if len(t) >= 3]
    if not term_tokens:
        return False
    product_tokens = _tokens(product_name)
    for t in term_tokens:
        n = min(len(t), 5)
        if not any(len(p) >= n and p[:n] == t[:n] for p in product_tokens):
            return False
    return True
