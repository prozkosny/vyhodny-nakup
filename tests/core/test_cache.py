from datetime import UTC, date, datetime, timedelta

from vyhodny_nakup.cache import Cache
from vyhodny_nakup.models import Offer


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


def _offer(valid_to: date | None = None) -> Offer:
    return Offer("kupi", "Smetana 31%", "Albert", 29.9, 250, "ml", valid_to, False, "http://x")


def test_recipes_roundtrip_and_upsert() -> None:
    c = Cache(":memory:")
    assert c.get_recipes("svickova") is None
    c.put_recipes("svickova", "svíčková", [{"title": "A"}])
    c.put_recipes("svickova", "Svíčková", [{"title": "B"}])
    assert c.get_recipes("svickova") == [{"title": "B"}]
    assert c.recipe_keys() == ["svickova"]


def test_offers_ttl_and_stale() -> None:
    clock = Clock()
    c = Cache(":memory:", clock=clock)
    assert c.get_offers("kupi", "smetana") is None
    c.put_offers("kupi", "smetana", [_offer()], ttl_hours=6)
    got = c.get_offers("kupi", "smetana")
    assert got is not None and got[0].product == "Smetana 31%"
    clock.now += timedelta(hours=7)
    assert c.get_offers("kupi", "smetana") is None
    stale = c.get_offers("kupi", "smetana", allow_stale=True)
    assert stale is not None and stale[0].price == 29.9


def test_offers_expiry_capped_by_valid_to() -> None:
    clock = Clock()
    c = Cache(":memory:", clock=clock)
    c.put_offers("kupi", "smetana", [_offer(date(2026, 12, 1))], ttl_hours=72)
    clock.now = datetime(2026, 12, 1, 23, 0, tzinfo=UTC)
    assert c.get_offers("kupi", "smetana") is not None
    clock.now = datetime(2026, 12, 2, 0, 30, tzinfo=UTC)
    assert c.get_offers("kupi", "smetana") is None


def test_block_source() -> None:
    clock = Clock()
    c = Cache(":memory:", clock=clock)
    assert c.blocked_until("kupi") is None
    c.block_source("kupi", hours=2)
    assert c.blocked_until("kupi") == clock.now + timedelta(hours=2)
    clock.now += timedelta(hours=3)
    assert c.blocked_until("kupi") is None


def test_file_path_creates_dirs(tmp_path) -> None:
    c = Cache(tmp_path / "a" / "b" / "cache.sqlite")
    c.put_recipes("k", "q", [])
    c.close()
    assert Cache(tmp_path / "a" / "b" / "cache.sqlite").recipe_keys() == ["k"]


def test_default_path_env(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("VYHODNY_NAKUP_HOME", str(tmp_path / "home"))
    Cache().close()
    assert (tmp_path / "home" / "cache.sqlite").exists()
