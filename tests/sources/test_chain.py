from datetime import date, datetime, timedelta

from vyhodny_nakup.models import Offer, SourceBlocked
from vyhodny_nakup.sources.base import PriceSource
from vyhodny_nakup.sources.chain import SourceChain

TODAY = date(2026, 12, 17)


class FakeCache:
    def __init__(self) -> None:
        self.fresh: dict[tuple[str, str], list[Offer]] = {}
        self.stale: dict[tuple[str, str], list[Offer]] = {}
        self.blocks: dict[str, datetime] = {}
        self.puts: list[tuple[str, str, int, float]] = []

    def get_offers(self, source, term, allow_stale=False):
        if (source, term) in self.fresh:
            return self.fresh[(source, term)]
        if allow_stale:
            return self.stale.get((source, term))
        return None

    def put_offers(self, source, term, offers, ttl_hours):
        self.puts.append((source, term, len(offers), ttl_hours))
        self.fresh[(source, term)] = offers

    def block_source(self, source, hours):
        self.blocks[source] = datetime.now() + timedelta(hours=hours)

    def blocked_until(self, source):
        return self.blocks.get(source)


class FakeSource(PriceSource):
    def __init__(self, name, result=None, blocked=False):
        self.name = name
        self.result = result if result is not None else []
        self.blocked = blocked
        self.calls: list[str] = []

    def search_url(self, term):
        return f"https://{self.name}.test/?q={term}"

    def parse(self, html, today):
        return []

    def fetch(self, client, term, today):
        self.calls.append(term)
        if self.blocked:
            raise SourceBlocked(f"www.{self.name}.cz: HTTP 403")
        return list(self.result)


def _offer(source, price=19.9):
    return Offer(source=source, product="smetana", shop="Albert", price=price)


def _chain(cache, *sources):
    return SourceChain(cache, sources=list(sources), client=object(), today=TODAY)


def test_primary_blocked_switches_permanently():
    cache = FakeCache()
    akc = FakeSource("akcniceny", blocked=True)
    kupi = FakeSource("kupi", [_offer("kupi")])
    let = FakeSource("letakomat", [_offer("letakomat")])
    chain = _chain(cache, akc, kupi, let)

    offers, used, stale = chain.search("smetana")
    assert used == "kupi" and not stale and offers[0].source == "kupi"
    assert chain.active_name == "kupi"
    assert "akcniceny" in cache.blocks
    assert chain.events == ["akcniceny.cz zablokoval přístup (HTTP 403) → přepínám na kupi.cz"]

    for term in ("mléko", "máslo"):
        _, used, _ = chain.search(term)
        assert used == "kupi"
    assert akc.calls == ["smetana"]
    assert kupi.calls == ["smetana", "mléko", "máslo"]
    assert let.calls == []


def test_empty_result_does_not_switch():
    cache = FakeCache()
    akc = FakeSource("akcniceny", [])
    kupi = FakeSource("kupi", [_offer("kupi")])
    chain = _chain(cache, akc, kupi)

    offers, used, stale = chain.search("šafrán")
    assert (offers, used, stale) == ([], "akcniceny", False)
    assert kupi.calls == []
    assert chain.events == []
    assert cache.puts == [("akcniceny", "šafrán", 0, 12.0)]


def test_success_cached_with_24h_ttl():
    cache = FakeCache()
    chain = _chain(cache, FakeSource("akcniceny", [_offer("akcniceny")]))
    chain.search("smetana")
    assert cache.puts == [("akcniceny", "smetana", 1, 24.0)]


def test_all_blocked_uses_stale_cache():
    cache = FakeCache()
    cache.stale[("kupi", "smetana")] = [_offer("kupi", 18.9)]
    akc = FakeSource("akcniceny", blocked=True)
    kupi = FakeSource("kupi", blocked=True)
    let = FakeSource("letakomat", blocked=True)
    chain = _chain(cache, akc, kupi, let)

    offers, used, stale = chain.search("smetana")
    assert (used, stale) == ("kupi", True)
    assert offers[0].price == 18.9
    assert chain.active_name is None
    assert any("starší cache" in e for e in chain.events)
    assert len(chain.events) == 4


def test_all_blocked_nothing_cached():
    cache = FakeCache()
    chain = _chain(cache, FakeSource("akcniceny", blocked=True))
    assert chain.search("smetana") == ([], None, False)
    assert len(chain.events) == 2


def test_cache_hit_skips_fetch():
    cache = FakeCache()
    cache.fresh[("akcniceny", "smetana")] = [_offer("akcniceny")]
    akc = FakeSource("akcniceny", [_offer("akcniceny", 99.0)])
    chain = _chain(cache, akc)

    offers, used, stale = chain.search("smetana")
    assert (used, stale) == ("akcniceny", False)
    assert offers[0].price == 19.9
    assert akc.calls == []
    assert cache.puts == []


def test_source_blocked_in_cache_is_skipped_at_start():
    cache = FakeCache()
    cache.blocks["akcniceny"] = datetime.now() + timedelta(hours=3)
    cache.blocks["kupi"] = datetime.now() - timedelta(hours=1)  # expired block
    akc = FakeSource("akcniceny", [_offer("akcniceny")])
    kupi = FakeSource("kupi", [_offer("kupi")])
    chain = _chain(cache, akc, kupi)

    assert chain.active_name == "kupi"
    _, used, _ = chain.search("smetana")
    assert used == "kupi"
    assert akc.calls == []
