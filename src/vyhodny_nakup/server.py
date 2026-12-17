"""Local MCP server (stdio) for the Claude Desktop chat. Never calls an LLM.

Thin layer over the same core as the CLI. Tools return compact JSON text
(structured_output=False) so the payload is not duplicated in the context.
"""

from __future__ import annotations

import json

from mcp.server.mcpserver import MCPServer

from . import recipes
from .cache import Cache
from .deals import find_deals as _find_deals

INSTRUCTIONS = """\
Výhodný nákup: recept podle chuti + nejlevnější akční ingredience (akcniceny.cz → kupi.cz → \
letakomat.cz). Use whenever the user names a dish or craving. Reply in Czech, briefly.
1. recipe_lookup(craving). hit → use those recipes, never write new ones.
   miss → write 1-3 recipes and call recipe_save once (ingredient names = generic Czech shop
   products, e.g. "hovězí maso", "smetana ke šlehání"; units g/kg/ml/l/ks or null; max 6 short
   steps). On {"error"} fix and resend.
2. If several recipes, let the user pick; if only one, use it. If the user did not say what
   they have at home, ask once in one line; if they cannot be asked, assume nothing at home.
3. find_deals(craving, recipe_no, home).
4. Present per shop: product, packs × price, valid until, 💳 if club; subtotals and total;
   one line "Není v akci: …"; home items as skipped. Always show events/stale verbatim and
   name the price source. Recipe steps only when asked.
"""

server = MCPServer(name="vyhodny-nakup", instructions=INSTRUCTIONS)


def _dump(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


@server.tool(structured_output=False)
def recipe_lookup(craving: str) -> str:
    """Cached recipes for a craving, e.g. "svíčková na smetaně".
    Returns {"hit":true,"key","recipes":[...]} or {"hit":false,"key"}."""
    return _dump(recipes.lookup(Cache(), craving))


@server.tool(structured_output=False)
def recipe_save(craving: str, recipe_list: list[dict]) -> str:
    """Save 1-3 recipes you wrote after a lookup miss. Each recipe:
    {"title","servings","ingredients":[{"name","qty","unit"}],"steps":[...]}."""
    try:
        return _dump(recipes.save(Cache(), craving, recipe_list))
    except ValueError as e:
        return _dump({"error": str(e)})


@server.tool(structured_output=False)
def find_deals(
    craving: str | None = None,
    recipe_no: int = 1,
    home: list[str] | None = None,
    ingredients: list[dict] | None = None,
    links: bool = False,
) -> str:
    """Cheapest currently discounted offer per ingredient of a cached recipe
    (craving + recipe_no 1-3), or of explicit ingredients [{"name","qty","unit"}].
    home = what the user has at home (skipped). links=true adds offer URLs."""
    try:
        if ingredients is None:
            if not craving:
                raise ValueError("zadej craving nebo ingredients")
            found = recipes.lookup(Cache(), craving)
            if not found["hit"]:
                raise ValueError(f"recept '{craving}' není uložený, nejdřív recipe_save")
            lst = found["recipes"]
            if not 1 <= recipe_no <= len(lst):
                raise ValueError(f"recipe_no musí být 1..{len(lst)}")
            ingredients = lst[recipe_no - 1]["ingredients"]
        return _dump(_find_deals(ingredients, home, links=links))
    except ValueError as e:
        return _dump({"error": str(e)})


def main() -> None:
    server.run("stdio")


if __name__ == "__main__":
    main()
