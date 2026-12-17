"""kupi.cz search results."""

from __future__ import annotations

import re
from datetime import date, timedelta
from urllib.parse import quote

from selectolax.lexbor import LexborHTMLParser, LexborNode

from vyhodny_nakup.models import Offer
from vyhodny_nakup.sources.base import PriceSource, clean_text, parse_amount, parse_czk

BASE = "https://www.kupi.cz"
_DATE_RE = re.compile(r"(\d{1,2})\.\s*(\d{1,2})\.(?:\s*(\d{4}))?")
_CLUB_NOTE_RE = re.compile(r"aplikac|člen|kupon|kart", re.IGNORECASE)


def _text(node: LexborNode, selector: str) -> str:
    n = node.css_first(selector)
    return clean_text(n.text(separator=" ")) if n else ""


def infer_date(day: int, month: int, today: date, year: int | None = None) -> date:
    """Day/month without year: dates far in the past belong to next year."""
    if year:
        return date(year, month, day)
    d = date(today.year, month, day)
    if d < today - timedelta(days=60):
        d = date(today.year + 1, month, day)
    return d


class Kupi(PriceSource):
    name = "kupi"

    def search_url(self, term: str) -> str:
        return f"{BASE}/hledej?f={quote(term)}"

    def parse(self, html: str, today: date) -> list[Offer]:
        tree = LexborHTMLParser(html)
        # Discount rows are not nested in product--wrap; pair via data-product id.
        rows_by_product: dict[str, list[LexborNode]] = {}
        for row in tree.css("div.discount_row"):
            rows_by_product.setdefault(row.attributes.get("data-product") or "", []).append(row)

        offers: list[Offer] = []
        seen: set[tuple] = set()
        for product in tree.css("div.product--wrap"):
            a = product.css_first(".product_name h2 a")
            if a is None:
                continue
            name = _text(a, "strong") or clean_text(a.text())
            href = a.attributes.get("href") or ""
            url = BASE + href if href.startswith("/") else href or None
            pid = product.attributes.get("data-product-id") or product.attributes.get(
                "data-product"
            )
            rows = rows_by_product.get(pid or "", [])
            if not rows:
                rows = product.css("div.discount_row")
            for row in rows:
                try:
                    offer = self._parse_row(row, name, url, today)
                except (ValueError, KeyError, AttributeError):
                    continue
                if offer is None:
                    continue
                key = (
                    pid,
                    offer.shop,
                    offer.price,
                    offer.pack_qty,
                    offer.valid_to,
                    offer.club_only,
                )
                if key in seen:
                    continue
                seen.add(key)
                offers.append(offer)
        return offers

    def _parse_row(self, row: LexborNode, name: str, url: str | None, today: date) -> Offer | None:
        shop = _text(row, ".discounts_shop_name")
        price_text = _text(row, ".discount_price_value")
        if not shop or not price_text:
            return None
        price = parse_czk(price_text)
        pack = parse_amount(_text(row, ".discount_amount")) or parse_amount(
            row.attributes.get("data-key") or ""
        )
        club = row.css_first(".discounts_club") is not None or bool(
            _CLUB_NOTE_RE.search(_text(row, ".discount_note"))
        )
        valid_to = None
        dates = _DATE_RE.findall(_text(row, ".discounts_validity"))
        if dates:
            d, mth, y = dates[-1]
            valid_to = infer_date(int(d), int(mth), today, int(y) if y else None)
            if valid_to < today:
                return None
        qty, unit = pack if pack else (None, None)
        return Offer(
            source=self.name,
            product=name,
            shop=shop,
            price=price,
            pack_qty=qty,
            pack_unit=unit,
            valid_to=valid_to,
            club_only=club,
            url=url,
        )
