"""find_deals orchestration: home subtraction -> source chain -> cheapest offer per item."""

from __future__ import annotations

from datetime import date

from .cache import Cache
from .ingredients import search_terms
from .models import Ingredient
from .optimizer import pick_best, summarize
from .pantry import split_home
from .sources import SourceChain


def find_deals(
    ingredients: list[dict],
    home: list[str] | None = None,
    *,
    links: bool = False,
    cache: Cache | None = None,
    chain: SourceChain | None = None,
    today: date | None = None,
) -> dict:
    today = today or date.today()
    cache = cache or Cache()
    chain = chain or SourceChain(cache, today=today)

    items = [Ingredient(**d) for d in ingredients]
    to_buy, at_home = split_home(items, home or [])

    lines: list[dict] = []
    not_on_sale: list[str] = []
    stale_used = False
    for ing in to_buy:
        best = None
        for term in search_terms(ing.name):
            offers, source, stale = chain.search(term)
            best = pick_best(ing, offers, term, today)
            if best:
                best["src"] = source
                stale_used = stale_used or stale
                if not links:
                    best.pop("url", None)
                break
        if best:
            lines.append(best)
        else:
            not_on_sale.append(ing.name)

    result = summarize(lines)
    result["source"] = chain.active_name
    result["home"] = [i.name for i in at_home]
    result["not_on_sale"] = not_on_sale
    result["events"] = list(chain.events)
    if stale_used:
        result["stale"] = True
    return result
