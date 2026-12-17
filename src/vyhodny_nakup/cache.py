"""Persistent SQLite cache: recipes (forever), offers (TTL), source blocks.

All timestamps are timezone-aware UTC datetimes, stored as epoch seconds.
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from vyhodny_nakup.models import Offer

_SCHEMA = """
CREATE TABLE IF NOT EXISTS recipes (
    key TEXT PRIMARY KEY,
    query TEXT NOT NULL,
    recipes_json TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS offers (
    source TEXT NOT NULL,
    term TEXT NOT NULL,
    offers_json TEXT NOT NULL,
    fetched_at REAL NOT NULL,
    expires_at REAL NOT NULL,
    PRIMARY KEY (source, term)
);
CREATE TABLE IF NOT EXISTS blocks (
    source TEXT PRIMARY KEY,
    until REAL NOT NULL
);
"""


def default_path() -> Path:
    home = os.environ.get("VYHODNY_NAKUP_HOME")
    base = Path(home) if home else Path.home() / ".vyhodny-nakup"
    return base / "cache.sqlite"


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _end_of_day(d: date) -> datetime:
    """End of the given day, expressed as the next midnight UTC."""
    return datetime.combine(d + timedelta(days=1), time(0), tzinfo=UTC)


class Cache:
    def __init__(
        self,
        path: str | Path | None = None,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._clock = clock
        if path is None:
            path = default_path()
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path))
        self._db.executescript(_SCHEMA)
        self._db.commit()

    def _now(self) -> float:
        return self._clock().timestamp()

    def close(self) -> None:
        self._db.close()

    # --- recipes -------------------------------------------------------------

    def get_recipes(self, key: str) -> list[dict] | None:
        row = self._db.execute("SELECT recipes_json FROM recipes WHERE key = ?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def recipe_keys(self) -> list[str]:
        return [r[0] for r in self._db.execute("SELECT key FROM recipes ORDER BY key")]

    def put_recipes(self, key: str, query: str, recipes: list[dict]) -> None:
        self._db.execute(
            "INSERT INTO recipes (key, query, recipes_json, created_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET query = excluded.query, "
            "recipes_json = excluded.recipes_json, created_at = excluded.created_at",
            (key, query, json.dumps(recipes, ensure_ascii=False), self._now()),
        )
        self._db.commit()

    # --- offers --------------------------------------------------------------

    def get_offers(self, source: str, term: str, allow_stale: bool = False) -> list[Offer] | None:
        row = self._db.execute(
            "SELECT offers_json, expires_at FROM offers WHERE source = ? AND term = ?",
            (source, term),
        ).fetchone()
        if row is None:
            return None
        if not allow_stale and row[1] <= self._now():
            return None
        return [Offer.from_dict(d) for d in json.loads(row[0])]

    def put_offers(self, source: str, term: str, offers: list[Offer], ttl_hours: float) -> None:
        now = self._clock()
        expires = now + timedelta(hours=ttl_hours)
        valid_tos = [o.valid_to for o in offers if o.valid_to]
        if valid_tos:
            expires = min(expires, _end_of_day(min(valid_tos)))
        payload = json.dumps([o.to_dict() for o in offers], ensure_ascii=False)
        self._db.execute(
            "INSERT INTO offers (source, term, offers_json, fetched_at, expires_at) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT(source, term) DO UPDATE SET "
            "offers_json = excluded.offers_json, fetched_at = excluded.fetched_at, "
            "expires_at = excluded.expires_at",
            (source, term, payload, now.timestamp(), expires.timestamp()),
        )
        self._db.commit()

    # --- source blocks -------------------------------------------------------

    def block_source(self, source: str, hours: float) -> None:
        until = self._now() + hours * 3600
        self._db.execute(
            "INSERT INTO blocks (source, until) VALUES (?, ?) "
            "ON CONFLICT(source) DO UPDATE SET until = excluded.until",
            (source, until),
        )
        self._db.commit()

    def blocked_until(self, source: str) -> datetime | None:
        row = self._db.execute("SELECT until FROM blocks WHERE source = ?", (source,)).fetchone()
        if row is None or row[0] <= self._now():
            return None
        return datetime.fromtimestamp(row[0], tz=UTC)
