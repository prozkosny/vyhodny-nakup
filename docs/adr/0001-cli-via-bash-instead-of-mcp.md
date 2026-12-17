# 0001 – CLI přes Bash místo MCP serveru

Stav: přijato (2026-12-17); částečně nahrazeno [0006](0006-local-mcp-for-desktop-chat.md)
— pro běžný chat v Claude Desktop se používá lokální MCP server. Pro Claude Code platí dál.

## Kontext
Aplikace běží v chatu Claude Code. Možnosti:
1. Claude stahuje stránky s akcemi sám (web fetch) — každá stránka přidá tisíce tokenů HTML,
   běh by stál desítky tisíc tokenů a parsování modelem je nedeterministické.
2. Lokální MCP server — schémata jeho nástrojů se načítají do kontextu každé konverzace
   (i když se aplikace nepoužije) a běží jako dlouhodobý proces.
3. Python CLI volané přes Bash ze skillu.

## Rozhodnutí
Python CLI `vyhodny-nakup` (také `python -m vyhodny_nakup`), které Claude volá přes Bash ze skillu
`/vyhodny-nakup`. Příkazy `recept`, `ulozit-recept`, `akce` tisknou kompaktní JSON.
Scraping, parsování, párování a optimalizaci dělá Python. CLI nikdy nevolá LLM
a nepotřebuje API klíče. Plugin obsahuje jen skill.

## Důsledky
- Žádné schéma nástrojů v kontextu konverzací, které aplikaci nepoužijí; běh stojí stovky tokenů.
- Žádný dlouhodobý proces; každé volání je samostatné.
- Snadné ruční testování z terminálu a unit testy (fixture testy parserů, optimalizátor).
- Vyžaduje lokální Python ≥ 3.11 a `vyhodny-nakup` na PATH (`pip install -e .`).
- Claude musí mít povolené spouštění tohoto příkazu přes Bash.
- Parsery HTML jsou křehké a je nutné je udržovat.
