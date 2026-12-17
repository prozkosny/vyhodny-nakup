"""letakomat.cz search results (leaflet page thumbnails, some with product + price)."""

from __future__ import annotations

import re
from datetime import date, datetime
from urllib.parse import quote

from selectolax.lexbor import LexborHTMLParser, LexborNode

from vyhodny_nakup.models import Offer
from vyhodny_nakup.sources.base import PriceSource, clean_text, parse_amount, parse_czk

BASE = "https://www.letakomat.cz"
_DATE_RE = re.compile(r"\d{1,2}\.\d{1,2}\.\d{4}")
_PRICE_TEXT_RE = re.compile(r"\d.*Kč", re.IGNORECASE)
_CLUB_RE = re.compile(r"aplikac|člen|klub|clubcard|kupon", re.IGNORECASE)


def _text(node: LexborNode, selector: str) -> str:
    n = node.css_first(selector)
    return clean_text(n.text(separator=" ")) if n else ""


class Letakomat(PriceSource):
    name = "letakomat"

    def search_url(self, term: str) -> str:
        return f"{BASE}/hledat/?q={quote(term)}"

    def parse(self, html: str, today: date) -> list[Offer]:
        tree = LexborHTMLParser(html)
        offers: list[Offer] = []
        seen: set[tuple] = set()
        for card in tree.css("div.brochure-thumb"):
            try:
                offer = self._parse_card(card, today)
            except (ValueError, KeyError, AttributeError):
                continue
            if offer is None:
                continue
            key = (offer.product, offer.shop, offer.price, offer.valid_to)
            if key in seen:
                continue
            seen.add(key)
            offers.append(offer)
        return offers

    def _parse_card(self, card: LexborNode, today: date) -> Offer | None:
        name = _text(card, "figcaption h3")
        price_text = _text(card, ".price span")
        shop = _text(card, ".shop-name")
        # Leaflet-title cards show "Cena v letáku" instead of a price.
        if not name or not shop or not _PRICE_TEXT_RE.search(price_text):
            return None
        price = parse_czk(price_text)
        dates = _DATE_RE.findall(_text(card, ".valid-dates .hidden-sm"))
        valid_to = datetime.strptime(dates[-1], "%d.%m.%Y").date() if dates else None
        if valid_to and valid_to < today:
            return None
        pack = parse_amount(name)
        qty, unit = pack if pack else (None, None)
        a = card.css_first("a")
        href = (a.attributes.get("href") if a else None) or ""
        return Offer(
            source=self.name,
            product=name,
            shop=shop,
            price=price,
            pack_qty=qty,
            pack_unit=unit,
            valid_to=valid_to,
            club_only=bool(_CLUB_RE.search(name)),
            url=BASE + href if href.startswith("/") else href or None,
        )
