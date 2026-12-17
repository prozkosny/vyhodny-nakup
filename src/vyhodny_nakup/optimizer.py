"""Pick the cheapest relevant offer per ingredient and summarize by shop."""

from __future__ import annotations

import math
from datetime import date

from vyhodny_nakup.ingredients import matches, to_base
from vyhodny_nakup.models import Ingredient, Offer


def _fmt_qty(q: float) -> str:
    return str(int(q)) if float(q).is_integer() else f"{q:g}"


def _need_str(ing: Ingredient) -> str | None:
    if ing.qty is None:
        return None
    return f"{_fmt_qty(ing.qty)} {ing.unit}" if ing.unit else _fmt_qty(ing.qty)


def _same_dimension(pack_unit: str | None, need_unit: str) -> bool:
    # Shops label cream, milk etc. in g or ml interchangeably; for cooking treat 1 g ~ 1 ml.
    mass_volume = {"g", "ml"}
    return pack_unit == need_unit or {pack_unit, need_unit} <= mass_volume


def pick_best(ing: Ingredient, offers: list[Offer], term: str, today: date) -> dict | None:
    candidates = [
        o
        for o in offers
        if (o.valid_to is None or o.valid_to >= today) and matches(term, o.product)
    ]
    if not candidates:
        return None

    need = to_base(ing.qty, ing.unit)
    convertible = (
        [o for o in candidates if o.pack_qty and _same_dimension(o.pack_unit, need[1])]
        if need
        else []
    )
    if need and convertible:
        scored = []
        for o in convertible:
            packs = max(1, math.ceil(need[0] / o.pack_qty - 1e-9))
            cost = round(packs * o.price, 2)
            scored.append((cost, o.unit_price or math.inf, o.club_only, packs, o))
        cost, _, _, packs, best = min(scored, key=lambda s: s[:3])
    else:
        if all(o.unit_price is not None for o in candidates):
            best = min(candidates, key=lambda o: (o.unit_price, o.price, o.club_only))
        else:
            best = min(candidates, key=lambda o: (o.price, o.club_only))
        packs, cost = 1, round(best.price, 2)

    up = best.unit_price
    return {
        "ing": ing.name,
        "need": _need_str(ing),
        "product": best.product,
        "shop": best.shop,
        "price": best.price,
        "packs": packs,
        "cost": cost,
        "unit_price": round(up, 2) if up is not None else None,
        "valid_to": best.valid_to.isoformat() if best.valid_to else None,
        "club": best.club_only,
        "url": best.url,
    }


def summarize(lines: list[dict]) -> dict:
    by_shop: dict[str, dict] = {}
    total = 0.0
    for line in lines:
        if not line:
            continue
        shop = by_shop.setdefault(line["shop"], {"items": [], "subtotal": 0.0})
        shop["items"].append(line)
        shop["subtotal"] = round(shop["subtotal"] + line["cost"], 2)
        total += line["cost"]
    return {"by_shop": by_shop, "total": round(total, 2)}
