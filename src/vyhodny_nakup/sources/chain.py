"""Ordered fallback over price sources with caching and block handling."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

import httpx

from vyhodny_nakup.models import Offer, SourceBlocked
from vyhodny_nakup.sources.akcniceny import AkcniCeny
from vyhodny_nakup.sources.base import PriceSource
from vyhodny_nakup.sources.http import make_client
from vyhodny_nakup.sources.kupi import Kupi
from vyhodny_nakup.sources.letakomat import Letakomat

TTL_HOURS = 24.0
TTL_EMPTY_HOURS = 12.0
BLOCK_HOURS = 6.0


def _label(name: str) -> str:
    return f"{name}.cz"


def default_sources() -> list[PriceSource]:
    return [AkcniCeny(), Kupi(), Letakomat()]


class SourceChain:
    def __init__(
        self,
        cache: Any,
        sources: list[PriceSource] | None = None,
        client: httpx.Client | None = None,
        today: date | None = None,
    ) -> None:
        self.cache = cache
        self.sources = sources if sources is not None else default_sources()
        self._client = client
        self.today = today or date.today()
        self.events: list[str] = []
        self._index = 0

    @property
    def client(self) -> httpx.Client:
        if self._client is None:
            self._client = make_client()
        return self._client

    @property
    def active_name(self) -> str | None:
        self._skip_blocked()
        return self.sources[self._index].name if self._index < len(self.sources) else None

    def _is_blocked(self, name: str) -> bool:
        until = self.cache.blocked_until(name)
        if until is None:
            return False
        now = datetime.now(until.tzinfo) if until.tzinfo else datetime.now()
        return until > now

    def _skip_blocked(self) -> None:
        while self._index < len(self.sources) and self._is_blocked(self.sources[self._index].name):
            self._index += 1

    def search(self, term: str) -> tuple[list[Offer], str | None, bool]:
        while True:
            self._skip_blocked()
            if self._index >= len(self.sources):
                return self._stale(term)
            source = self.sources[self._index]
            cached = self.cache.get_offers(source.name, term)
            if cached is not None:
                return cached, source.name, False
            try:
                offers = source.fetch(self.client, term, self.today)
            except SourceBlocked as exc:
                self.cache.block_source(source.name, BLOCK_HOURS)
                self._index += 1
                self._skip_blocked()
                reason = str(exc).split(": ", 1)[-1] or "neznámý důvod"
                nxt = self.active_name
                target = f"přepínám na {_label(nxt)}" if nxt else "žádný další zdroj"
                self.events.append(
                    f"{_label(source.name)} zablokoval přístup ({reason}) → {target}"
                )
                continue
            ttl = TTL_HOURS if offers else TTL_EMPTY_HOURS
            self.cache.put_offers(source.name, term, offers, ttl)
            return offers, source.name, False

    def _stale(self, term: str) -> tuple[list[Offer], str | None, bool]:
        for source in self.sources:
            cached = self.cache.get_offers(source.name, term, allow_stale=True)
            if cached is not None:
                self.events.append(
                    f"všechny zdroje nedostupné, použita starší cache ({_label(source.name)})"
                )
                return cached, source.name, True
        self.events.append(f"všechny zdroje nedostupné a pro „{term}“ není nic v cache")
        return [], None, False
