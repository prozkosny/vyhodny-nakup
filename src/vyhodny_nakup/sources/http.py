"""Polite HTTP access shared by all price sources."""

from __future__ import annotations

import time
from urllib.parse import urlsplit

import httpx

from vyhodny_nakup.models import SourceBlocked

USER_AGENT = "vyhodny-nakup/0.1 (+https://github.com/petrrozkosny/vyhodny-nakup)"
MIN_INTERVAL_S = 1.0
BLOCK_STATUSES = {403, 429, 503}
# "challenge-platform/h/" is the real Cloudflare challenge; the bare
# "challenge-platform" path is also injected into normal pages (bot analytics).
CHALLENGE_MARKERS = ("captcha", "cf-challenge", "challenge-platform/h/")

_last_request: dict[str, float] = {}


def make_client() -> httpx.Client:
    return httpx.Client(
        timeout=15.0,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT, "Accept-Language": "cs,en;q=0.5"},
    )


def _wait_for_host(host: str) -> None:
    last = _last_request.get(host)
    if last is not None:
        delay = MIN_INTERVAL_S - (time.monotonic() - last)
        if delay > 0:
            time.sleep(delay)
    _last_request[host] = time.monotonic()


def polite_get(client: httpx.Client, url: str) -> str:
    """GET with >= 1 s spacing per host; raise SourceBlocked on any refusal."""
    host = urlsplit(url).netloc
    resp: httpx.Response | None = None
    for attempt in range(2):
        _wait_for_host(host)
        try:
            resp = client.get(url)
            break
        except httpx.TransportError as exc:  # includes timeouts
            if attempt == 1:
                raise SourceBlocked(f"{host}: síťová chyba ({type(exc).__name__})") from exc
    assert resp is not None
    if resp.status_code in BLOCK_STATUSES:
        raise SourceBlocked(f"{host}: HTTP {resp.status_code}")
    if resp.status_code != 200:
        raise SourceBlocked(f"{host}: neočekávaný HTTP {resp.status_code}")
    body = resp.text
    lower = body.lower()
    for marker in CHALLENGE_MARKERS:
        if marker in lower:
            raise SourceBlocked(f"{host}: captcha/challenge ({marker})")
    return body
