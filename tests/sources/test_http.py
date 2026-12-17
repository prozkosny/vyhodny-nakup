import httpx
import pytest

from vyhodny_nakup.models import SourceBlocked
from vyhodny_nakup.sources import http


@pytest.fixture(autouse=True)
def _no_delay(monkeypatch):
    monkeypatch.setattr(http, "MIN_INTERVAL_S", 0.0)


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.mark.parametrize("status", [403, 429, 503, 404, 500])
def test_bad_status_blocks(status):
    client = _client(lambda req: httpx.Response(status, text="no"))
    with pytest.raises(SourceBlocked):
        http.polite_get(client, "https://example.test/x")


def test_captcha_blocks():
    client = _client(lambda req: httpx.Response(200, text="<div class='g-recaptcha'></div>"))
    with pytest.raises(SourceBlocked):
        http.polite_get(client, "https://example.test/x")


def test_ok_returns_body():
    client = _client(lambda req: httpx.Response(200, text="<p>ok</p>"))
    assert http.polite_get(client, "https://example.test/x") == "<p>ok</p>"


def test_transport_error_retried_once():
    calls = []

    def handler(req):
        calls.append(1)
        if len(calls) == 1:
            raise httpx.ConnectTimeout("slow")
        return httpx.Response(200, text="ok")

    assert http.polite_get(_client(handler), "https://example.test/x") == "ok"
    assert len(calls) == 2


def test_transport_error_twice_blocks():
    def handler(req):
        raise httpx.ConnectError("down")

    with pytest.raises(SourceBlocked):
        http.polite_get(_client(handler), "https://example.test/x")


def test_spacing_per_host(monkeypatch):
    monkeypatch.setattr(http, "MIN_INTERVAL_S", 1.0)
    sleeps = []
    monkeypatch.setattr(http.time, "sleep", sleeps.append)
    client = _client(lambda req: httpx.Response(200, text="ok"))
    http.polite_get(client, "https://spacing.test/a")
    http.polite_get(client, "https://spacing.test/b")
    assert len(sleeps) == 1 and 0 < sleeps[0] <= 1.0
