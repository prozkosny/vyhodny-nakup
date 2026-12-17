# 0006 – Lokální MCP server pro běžný chat v Claude Desktop

Stav: přijato (2026-12-17); částečně nahrazuje [0001](0001-cli-via-bash-instead-of-mcp.md)
pro chat v Claude Desktop

## Kontext
Uživatel chce aplikaci používat i v běžném chatu aplikace Claude Desktop (záložka Chat) na svém
počítači, bez instalace čehokoli dalšího (Python a závislosti už na počítači jsou). Běžný chat
nemá skilly ani Bash, takže cesta z ADR 0001 (skill → CLI přes Bash) tam nefunguje.
Jediný způsob, jak dát běžnému chatu lokální nástroje, je MCP server zaregistrovaný
v `claude_desktop_config.json`.

## Rozhodnutí
Lokální MCP server přes stdio: `src/vyhodny_nakup/server.py`, spouštěný
`python -m vyhodny_nakup.server` (entry point `vyhodny-nakup-mcp`). Claude Desktop ho spouští
jako podproces podle `mcpServers` v `claude_desktop_config.json` (`PYTHONPATH` na `src/`).

- Nástroje: `recipe_lookup(craving)`, `recipe_save(craving, recipe_list)`,
  `find_deals(craving, recipe_no=1, home=None, ingredients=None, links=False)`.
  `find_deals` načte ingredience z uloženého receptu, Claude je neposílá znovu.
- Nástroje vrací kompaktní JSON jako text (`structured_output=False`), aby se data v kontextu
  nezdvojovala.
- Postup (pořadí nástrojů, formát odpovědi) je v `instructions` serveru, protože běžný chat
  nemá skill.
- Server je tenká vrstva nad stejným jádrem a stejnou SQLite cache jako CLI; nevolá LLM.
- Claude Code dál používá skill + CLI (ADR 0001).

## Důsledky
- V Desktop chatu stačí napsat jídlo (např. „svíčková na smetaně“); jednorázově upravit config
  a restartovat Claude Desktop.
- Funguje jen v desktopové aplikaci na tomto počítači, ne na claude.ai (web, mobil).
- Schémata 3 nástrojů + instructions jsou v kontextu každé konverzace Desktop chatu, i když se
  aplikace nepoužije (malá, ale trvalá režie).
- Dvě vstupní vrstvy (`cli.py`, `server.py`) — business logika musí zůstat v jádru, jinak se
  rozjedou.
- Ruční test serveru bez Claude Desktop: `scripts/mcp_call.py` (MCP stdio klient).
- Nová závislost `mcp` v `pyproject.toml`.
