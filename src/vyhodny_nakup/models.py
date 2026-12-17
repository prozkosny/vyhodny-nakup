"""Shared data contracts. Every module talks through these types."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date


@dataclass
class Ingredient:
    name: str  # generic shop-style name, e.g. "smetana ke šlehání"
    qty: float | None = None
    unit: str | None = None  # g, kg, ml, l, ks, lžíce, ...


@dataclass
class Recipe:
    title: str
    ingredients: list[Ingredient]
    servings: int | None = None
    steps: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> Recipe:
        return cls(
            title=d["title"],
            ingredients=[Ingredient(**i) for i in d["ingredients"]],
            servings=d.get("servings"),
            steps=list(d.get("steps") or []),
        )


@dataclass
class Offer:
    source: str  # "akcniceny" | "kupi" | "letakomat"
    product: str  # product name as shown by the source
    shop: str  # retail chain, e.g. "Albert"
    price: float  # CZK per pack
    pack_qty: float | None = None  # in base unit (g, ml, ks)
    pack_unit: str | None = None  # "g" | "ml" | "ks"
    valid_to: date | None = None
    club_only: bool = False  # loyalty card / app / coupon required
    url: str | None = None

    @property
    def unit_price(self) -> float | None:
        """CZK per kg, l or piece."""
        if not self.pack_qty:
            return None
        if self.pack_unit in ("g", "ml"):
            return self.price / self.pack_qty * 1000
        return self.price / self.pack_qty

    def to_dict(self) -> dict:
        d = asdict(self)
        d["valid_to"] = self.valid_to.isoformat() if self.valid_to else None
        return d

    @classmethod
    def from_dict(cls, d: dict) -> Offer:
        d = dict(d)
        if d.get("valid_to"):
            d["valid_to"] = date.fromisoformat(d["valid_to"])
        return cls(**d)


class SourceBlocked(Exception):
    """Source refused us (403/429/captcha/repeated network failure)."""
