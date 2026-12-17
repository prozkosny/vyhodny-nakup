from datetime import date

from vyhodny_nakup.cache import Cache
from vyhodny_nakup.deals import find_deals
from vyhodny_nakup.models import Offer

TODAY = date(2026, 12, 17)


class FakeChain:
    def __init__(self, data: dict[str, list[Offer]]):
        self.data = data
        self.calls: list[str] = []
        self.events: list[str] = []
        self.active_name = "akcniceny"

    def search(self, term):
        self.calls.append(term)
        return self.data.get(term, []), self.active_name, False


def offer(product, shop, price, qty, unit="g"):
    return Offer("akcniceny", product, shop, price, qty, unit, date(2026, 12, 31))


def test_find_deals_skips_home_and_reports_missing():
    chain = FakeChain(
        {
            "smetana ke šlehání": [
                offer("Kunín Smetana ke šlehání 31 %", "CBA", 21.9, 200, "ml"),
                offer("Kunín Smetana ke šlehání 31 %", "Ratio", 19.9, 200, "ml"),
            ]
        }
    )
    res = find_deals(
        [
            {"name": "smetana ke šlehání", "qty": 400, "unit": "ml"},
            {"name": "mrkev", "qty": 200, "unit": "g"},
            {"name": "bobkový list", "qty": None, "unit": None},
        ],
        ["mrkev"],
        cache=Cache(":memory:"),
        chain=chain,
        today=TODAY,
    )
    assert res["home"] == ["mrkev"]
    assert "mrkev" not in chain.calls
    assert res["not_on_sale"] == ["bobkový list"]
    assert res["total"] == 39.8
    assert "Ratio" in res["by_shop"]
    assert res["source"] == "akcniceny"
    assert "stale" not in res


def test_cli_recipe_roundtrip(tmp_path, monkeypatch, capsys):
    import json

    from vyhodny_nakup import cli

    monkeypatch.setenv("VYHODNY_NAKUP_HOME", str(tmp_path))
    assert cli.main(["recept", "svíčková"]) == 0
    assert json.loads(capsys.readouterr().out)["hit"] is False

    ing = {"name": "hovězí maso", "qty": 1, "unit": "kg"}
    recipe = [{"title": "Svíčková", "ingredients": [ing]}]
    assert cli.main(["ulozit-recept", "svíčková", "--json", json.dumps(recipe)]) == 0
    capsys.readouterr()

    assert cli.main(["recept", "Mám chuť na svíčková"]) == 0
    assert json.loads(capsys.readouterr().out)["hit"] is True

    assert cli.main(["akce", "--recept", "svíčková", "--cislo", "5"]) == 1
    assert "error" in json.loads(capsys.readouterr().out)
