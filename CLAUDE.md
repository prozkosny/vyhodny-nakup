# CLAUDE.md – vyhodny-nakup

## Účel
Chuť → 1–3 recepty → nejlevnější aktuální akce ingrediencí z akcniceny.cz / kupi.cz /
letakomat.cz. Hlavní cíl: minimum tokenů na běh. Claude v chatu dělá jen recepty; vše ostatní
je deterministický Python, který vrací kompaktní JSON. Dva vstupy nad jedním jádrem:
skill v Claude Code volá CLI `vyhodny-nakup` přes Bash; běžný chat v Claude Desktop volá
lokální MCP server (`server.py`, stdio, ADR 0006).

## Layout
```
.claude-plugin/plugin.json, marketplace.json   # plugin manifest + marketplace
skills/vyhodny-nakup/SKILL.md                  # instrukce pro Claude: pořadí příkazů, formát výstupu
src/vyhodny_nakup/
  models.py        # datové kontrakty (Ingredient, Recipe, Offer, SourceBlocked)
  cli.py           # příkazy recept, ulozit-recept, akce (entry point vyhodny-nakup)
  server.py        # lokální MCP server (stdio) pro Claude Desktop chat: recipe_lookup,
                   # recipe_save, find_deals + workflow v instructions (entry point vyhodny-nakup-mcp)
  __main__.py      # python -m vyhodny_nakup
  recipes.py       # cache receptů, normalizace klíče, fuzzy match, validace
  pantry.py        # fuzzy odečet „mám doma“ (per volání, nic se neukládá)
  ingredients.py   # synonyma, jednotky, balení
  optimizer.py     # nejlevnější nabídka per položka
  deals.py         # orchestrace příkazu akce
  cache.py         # SQLite (~/.vyhodny-nakup/cache.sqlite, env VYHODNY_NAKUP_HOME)
  data/synonyms.yaml
  sources/
    http.py        # sdílený HTTP klient: rate limit, User-Agent, detekce blokace
    base.py        # rozhraní zdroje
    akcniceny.py, kupi.py, letakomat.py   # adaptéry (parsery)
    chain.py       # pořadí zdrojů + sticky fallback
scripts/mcp_call.py  # MCP stdio klient pro ruční test serveru
tests/             # core/, sources/ (+ HTML fixtures)
docs/              # architecture.md, c4/, adr/
```

## Příkazy
```bash
pip install -e ".[dev]"
python -m pytest
python -m ruff check src tests
vyhodny-nakup recept "svíčková"     # ruční test CLI
python scripts/mcp_call.py --list                                # instructions + nástroje MCP serveru
python scripts/mcp_call.py recipe_lookup '{"craving": "svíčková"}'  # ruční test MCP serveru
```

## Invarianty (neporušovat)
1. **CLI ani MCP server nikdy nevolají LLM** a nepotřebuje API klíče. Jediný LLM je Claude v chatu.
2. **Každý fallback je vidět ve výstupu**: přepnutí zdroje (+ důvod), stará cache (+ datum),
   „není v akci“, chybový JSON při nevalidním vstupu. Žádný tichý no-op.
3. **Žádné secrets v repu** (repo je veřejné).
4. **Slušný scraping**: respektovat robots.txt, max 1 req/s na host, neutrální User-Agent,
   žádné obcházení captchy. Captcha = blokace = přepnutí zdroje.
5. **Každý parser má fixture testy** (uložené HTML v `tests/`), žádné živé HTTP v testech.
6. **Výstup CLI i nástrojů MCP je kompaktní JSON** (MCP jako text, `structured_output=False`):
   krátké klíče, žádné HTML, žádná zbytečná pole, URL jen s `--odkazy` / `links=true`. Každý token ve výstupu platí uživatel při každém běhu.
7. Pořadí zdrojů akcniceny → kupi → letakomat; po blokaci zbytek běhu na dalším zdroji;
   „nenalezeno“ přepnutí nespouští.
8. **Dvě tenké vstupní vrstvy nad jedním jádrem**: `cli.py` (pro skill v Claude Code)
   a `server.py` (MCP pro Claude Desktop chat). Žádná business logika v nich — jen argumenty,
   volání jádra a serializace. MCP server je jen lokální přes stdio (žádný síťový port).

## Přidání nového zdroje
1. `sources/<nazev>.py`: adaptér podle `sources/base.py`, HTTP jen přes `sources/http.py`.
2. Vrací `list[Offer]` (`models.py`); blokaci hlásí výjimkou `SourceBlocked`.
3. Ověřit robots.txt (datum ověření zapsat do README).
4. Fixture HTML do `tests/sources/` + test parseru (cena, obchod, gramáž, platnost, příznak karty).
5. Zařadit do pořadí v `sources/chain.py`; aktualizovat README, `docs/architecture.md`,
   `docs/c4/` a ADR 0004.

## Git
- Necommitovat ani nepushovat bez výslovného požadavku.
- Commitovat jen vlastní soubory (`git add <cesty>`), ne `git add -A`.
- Commit messages a komentáře v kódu anglicky; dokumentace česky.
