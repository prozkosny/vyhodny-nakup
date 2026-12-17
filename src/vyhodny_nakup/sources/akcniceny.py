"""akcniceny.cz search results (schema.org microdata)."""

from __future__ import annotations

import re
from datetime import date, datetime
from urllib.parse import quote

from selectolax.lexbor import LexborHTMLParser, LexborNode

from vyhodny_nakup.models import Offer
from vyhodny_nakup.sources.base import PriceSource, clean_text, parse_amount, parse_czk

BASE = "https://www.akcniceny.cz"
PRODUCT_SEL = '[itemtype="http://schema.org/Product"]'
OFFER_SEL = '[itemtype="http://schema.org/Offer"]'
_VALID_RE = re.compile(r"Platí do:\s*(\d{1,2}\.\d{1,2}\.\d{4})")
_CLUB_RE = re.compile(r"aplikac|člen|klub|clubcard|kart|kupon", re.IGNORECASE)


def _content(node: LexborNode, selector: str) -> str | None:
    n = node.css_first(selector)
    return n.attributes.get("content") if n else None


class AkcniCeny(PriceSource):
    name = "akcniceny"

    def search_url(self, term: str) -> str:
        return f"{BASE}/hledej/?s={quote(term)}"

    def parse(self, html: str, today: date) -> list[Offer]:
        tree = LexborHTMLParser(html)
        offers: list[Offer] = []
        for product in tree.css(PRODUCT_SEL):
            try:
                offers.extend(self._parse_product(product, today))
            except (ValueError, KeyError, AttributeError):
                continue
        return offers

    def _parse_product(self, product: LexborNode, today: date) -> list[Offer]:
        name = clean_text(_content(product, "span[itemprop=name]"))
        if not name:
            return []
        path = _content(product, "span[itemprop=url]") or ""
        pack = parse_amount(name) or parse_amount(path)
        url = BASE + path if path.startswith("/") else path or None
        result: list[Offer] = []
        for node in product.css(OFFER_SEL):
            try:
                result.extend(self._parse_offer(node, name, pack, url, today))
            except (ValueError, KeyError, AttributeError):
                continue
        return result

    def _parse_offer(
        self,
        node: LexborNode,
        name: str,
        pack: tuple[float, str] | None,
        url: str | None,
        today: date,
    ) -> list[Offer]:
        shop = clean_text(_content(node, "[itemprop=seller] span[itemprop=name]"))
        price_raw = _content(node, "span[itemprop=price]")
        if not shop or not price_raw:
            return []
        text = clean_text(node.text(separator=" "))
        m = _VALID_RE.search(text)
        valid_to = datetime.strptime(m.group(1), "%d.%m.%Y").date() if m else None
        if valid_to and valid_to < today:
            return []

        # Second, club-only price: <p><small>cena s aplikací …</small>19,90 Kč</p>
        club_prices: list[float] = []
        for small in node.css("p small"):
            if not _CLUB_RE.search(small.text()):
                continue
            p = small.parent
            rest = clean_text(p.text(separator=" ")).replace(clean_text(small.text()), "", 1)
            try:
                club_prices.append(parse_czk(rest))
            except ValueError:
                continue
        # Footnote "* cena pro členy klubu" without a separate price: main price is club-only.
        main_club = not club_prices and bool(re.search(r"\*\s*cena pro členy", text, re.IGNORECASE))

        qty, unit = pack if pack else (None, None)
        base = dict(source=self.name, product=name, shop=shop, pack_qty=qty, pack_unit=unit)
        result = [
            Offer(
                **base,
                price=float(price_raw),
                valid_to=valid_to,
                club_only=main_club,
                url=url,
            )
        ]
        for cp in club_prices:
            result.append(Offer(**base, price=cp, valid_to=valid_to, club_only=True, url=url))
        return result
