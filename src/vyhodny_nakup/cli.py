"""CLI called by Claude via Bash. Prints compact JSON on stdout; exit 1 on error."""

from __future__ import annotations

import argparse
import json
import sys

from . import recipes
from .cache import Cache
from .deals import find_deals


def _dump(obj: object) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))


def _split(text: str | None) -> list[str]:
    if not text:
        return []
    return [p.strip() for p in text.replace(";", ",").split(",") if p.strip()]


def _parse_ingredients(text: str) -> list[dict]:
    text = text.strip()
    if text.startswith("["):
        return json.loads(text)
    return [{"name": n} for n in _split(text)]


def _cmd_recept(args: argparse.Namespace, cache: Cache) -> dict:
    return recipes.lookup(cache, args.chut)


def _cmd_ulozit(args: argparse.Namespace, cache: Cache) -> dict:
    data = json.loads(args.json)
    if isinstance(data, dict):
        data = [data]
    return recipes.save(cache, args.chut, data)


def _cmd_akce(args: argparse.Namespace, cache: Cache) -> dict:
    if args.ingredience:
        ingredients = _parse_ingredients(args.ingredience)
    elif args.recept:
        found = recipes.lookup(cache, args.recept)
        if not found["hit"]:
            raise ValueError(f"recept '{args.recept}' není v cache, nejdřív ulozit-recept")
        lst = found["recipes"]
        if not 1 <= args.cislo <= len(lst):
            raise ValueError(f"--cislo musí být 1..{len(lst)}")
        ingredients = lst[args.cislo - 1]["ingredients"]
    else:
        raise ValueError("zadej --recept nebo --ingredience")
    return find_deals(ingredients, _split(args.doma), links=args.odkazy, cache=cache)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="vyhodny-nakup", description="Recept + nejlevnější akce.")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("recept", help="najdi recepty v cache")
    r.add_argument("chut")
    r.set_defaults(fn=_cmd_recept)

    u = sub.add_parser("ulozit-recept", help="ulož 1-3 recepty (JSON)")
    u.add_argument("chut")
    u.add_argument("--json", required=True)
    u.set_defaults(fn=_cmd_ulozit)

    a = sub.add_parser("akce", help="nejlevnější akční nabídky ingrediencí")
    a.add_argument("--recept", help="chuť/klíč receptu z cache")
    a.add_argument("--cislo", type=int, default=1, help="pořadí receptu (1-3)")
    a.add_argument("--ingredience", help="JSON [{name,qty,unit}] nebo 'a, b, c'")
    a.add_argument("--doma", help="co mám doma, čárkami")
    a.add_argument("--odkazy", action="store_true", help="přidat URL nabídek")
    a.set_defaults(fn=_cmd_akce)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        _dump(args.fn(args, Cache()))
        return 0
    except (ValueError, json.JSONDecodeError) as e:
        _dump({"error": str(e)})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
