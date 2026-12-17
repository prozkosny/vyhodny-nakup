"""Price source interface and parsing helpers shared by all parsers."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from datetime import date

import httpx

from vyhodny_nakup.models import Offer
from vyhodny_nakup.sources.http import polite_get


class PriceSource(ABC):
    name: str

    @abstractmethod
    def search_url(self, term: str) -> str: ...

    @abstractmethod
    def parse(self, html: str, today: date) -> list[Offer]: ...

    def fetch(self, client: httpx.Client, term: str, today: date) -> list[Offer]:
        return self.parse(polite_get(client, self.search_url(term)), today)


_NUM = r"\d+(?:[.,]\d+)?"
_UNIT = r"kg|dkg|g|ml|cl|dl|l|ks|kus[ůy]?"
_UNIT_FACTORS: dict[str, tuple[float, str]] = {
    "g": (1, "g"),
    "dkg": (10, "g"),
    "kg": (1000, "g"),
    "ml": (1, "ml"),
    "cl": (10, "ml"),
    "dl": (100, "ml"),
    "l": (1000, "ml"),
    "ks": (1, "ks"),
}
_MULTI_RE = re.compile(rf"(\d+)\s*[x×]\s*({_NUM})\s*({_UNIT})(?![^\W\d_])", re.IGNORECASE)
_PLAIN_RE = re.compile(rf"(?<![\d.,])({_NUM})\s*({_UNIT})(?![^\W\d_])", re.IGNORECASE)
_SLUG_RE = re.compile(rf"(?<![\d])(\d+)(?:-(\d{{1,2}}))?-({_UNIT})(?![^\W\d_])", re.IGNORECASE)
_PRICE_RE = re.compile(r"(\d+(?:[  ]\d{3})*)(?:[.,](\d{1,2}|-))?")


def _to_float(num: str) -> float:
    return float(num.replace(",", "."))


def _normalize(qty: float, unit: str) -> tuple[float, str]:
    unit = unit.lower()
    if unit.startswith("kus"):
        unit = "ks"
    factor, base = _UNIT_FACTORS[unit]
    return round(qty * factor, 3), base


def parse_czk(text: str) -> float:
    """'19,90 Kč' -> 19.9; '1 299,- Kč' -> 1299.0. Raises ValueError if no number."""
    m = _PRICE_RE.search(text.replace(" ", " "))
    if not m:
        raise ValueError(f"no price in {text!r}")
    whole = re.sub(r"\s", "", m.group(1))
    frac = m.group(2)
    if frac and frac != "-":
        return float(f"{whole}.{frac}")
    return float(whole)


def parse_amount(text: str) -> tuple[float, str] | None:
    """Pack size in base units (g, ml, ks): '1,5 kg' -> (1500.0, 'g')."""
    if not text:
        return None
    text = text.replace(" ", " ")
    m = _MULTI_RE.search(text)
    if m:
        return _normalize(int(m.group(1)) * _to_float(m.group(2)), m.group(3))
    m = _PLAIN_RE.search(text)
    if m:
        return _normalize(_to_float(m.group(1)), m.group(2))
    m = _SLUG_RE.search(text)
    if m:
        qty = float(f"{m.group(1)}.{m.group(2)}") if m.group(2) else float(m.group(1))
        return _normalize(qty, m.group(3))
    return None


def clean_text(text: str | None) -> str:
    return " ".join((text or "").split())
