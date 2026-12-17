"""End-to-end over real MCP stdio, like Claude Desktop talks to the server."""

import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SRC = str(Path(__file__).resolve().parents[1] / "src")


async def _session_run(home: str, calls: list[tuple[str, dict]]) -> tuple[list[str], list[dict]]:
    env = dict(os.environ, PYTHONPATH=SRC, VYHODNY_NAKUP_HOME=home)
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "vyhodny_nakup.server"], env=env
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as s:
            init = await s.initialize()
            assert "recipe_lookup" in (init.instructions or "")
            names = [t.name for t in (await s.list_tools()).tools]
            out = []
            for tool, args in calls:
                res = await s.call_tool(tool, args)
                out.append(json.loads(res.content[0].text))
            return names, out


def test_server_tools_and_recipe_roundtrip(tmp_path):
    recipe = {
        "title": "Svíčková na smetaně",
        "ingredients": [{"name": "hovězí maso", "qty": 800, "unit": "g"}],
    }
    names, out = asyncio.run(
        _session_run(
            str(tmp_path),
            [
                ("recipe_lookup", {"craving": "svíčková na smetaně"}),
                ("recipe_save", {"craving": "svíčková na smetaně", "recipe_list": [recipe]}),
                ("recipe_lookup", {"craving": "Svíčková na smetaně"}),
                ("recipe_save", {"craving": "x", "recipe_list": []}),
                ("find_deals", {"craving": "neexistuje"}),
            ],
        )
    )
    assert set(names) == {"recipe_lookup", "recipe_save", "find_deals"}
    assert out[0]["hit"] is False
    assert out[1]["saved"] == 1
    assert out[2]["hit"] is True
    assert "error" in out[3]
    assert "error" in out[4]
