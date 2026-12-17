"""Minimal MCP stdio client for testing the server like a chat client does.

Usage:
  python scripts/mcp_call.py --list
  python scripts/mcp_call.py <tool> '<json args>'
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SRC = str(Path(__file__).resolve().parents[1] / "src")


async def run(argv: list[str]) -> None:
    env = dict(os.environ, PYTHONPATH=SRC, PYTHONIOENCODING="utf-8")
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "vyhodny_nakup.server"], env=env
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            if argv[0] == "--list":
                print("INSTRUCTIONS:\n" + (init.instructions or ""))
                for t in (await session.list_tools()).tools:
                    print(f"\nTOOL {t.name}: {t.description}")
                    print("  params: " + json.dumps(t.input_schema.get("properties", {})))
                return
            args = json.loads(argv[1]) if len(argv) > 1 else {}
            res = await session.call_tool(argv[0], args)
            for c in res.content:
                print(getattr(c, "text", c))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit(2)
    asyncio.run(run(sys.argv[1:]))


if __name__ == "__main__":
    main()
