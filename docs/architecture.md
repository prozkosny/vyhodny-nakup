# Architektura

Dva vstupy nad jedním jádrem a jednou SQLite cache:

| Kde | Vstupní vrstva | Jak se volá |
|---|---|---|
| Claude Desktop – běžný chat (jen tento počítač) | MCP server `server.py` (Python, stdio, lokální) | nástroje `recipe_lookup`, `recipe_save`, `find_deals`; postup v `instructions` serveru |
| Claude Code | CLI `cli.py` (`vyhodny-nakup`) | skill `/vyhodny-nakup` přes Bash |

Obě vrstvy jsou tenké (argumenty → jádro → kompaktní JSON) a nevolají LLM; jediný LLM je Claude
v chatu. Registrace MCP serveru v Claude Desktop: viz README, rozhodnutí: ADR 0001 a 0006.

## Tok

Níže pro Claude Code (CLI). V Desktop chatu je tok stejný, jen místo příkazů CLI volá Claude
nástroje MCP: `recept` → `recipe_lookup`, `ulozit-recept` → `recipe_save`,
`akce --recept --cislo --doma` → `find_deals(craving, recipe_no, home)`.

```mermaid
sequenceDiagram
  actor U as Uživatel
  participant C as Claude (chat + skill)
  participant X as CLI vyhodny-nakup
  participant DB as SQLite cache
  participant S as Zdroj (akcniceny/kupi/letakomat)

  U->>C: /vyhodny-nakup svíčková
  C->>X: Bash: vyhodny-nakup recept "svíčková"
  X->>DB: hledej (normalizovaný klíč, fuzzy)
  alt cache hit
    X-->>C: recepty (JSON)
  else cache miss
    X-->>C: {"hit": false, "key": ...}
    C->>C: vygeneruje 1–3 recepty
    C->>X: Bash: vyhodny-nakup ulozit-recept "svíčková" --json '...'
    X->>DB: validuj a ulož trvale
  end
  C-->>U: nabídka receptů
  U->>C: vybírám 1, doma mám mrkev
  C->>X: Bash: vyhodny-nakup akce --recept "svíčková" --cislo 1 --doma "mrkev"
  X->>DB: načti ingredience receptu 1
  X->>X: odečet „doma“ (fuzzy)
  loop každá ingredience
    X->>DB: nabídky v cache?
    opt miss / expirováno
      X->>S: vyhledání (1 req/s)
      S-->>X: HTML
      X->>X: parse → Offer[]
      X->>DB: ulož (TTL)
    end
  end
  X->>X: nejlevnější per položka
  X-->>C: kompaktní JSON (zdroj, varování, položky)
  C-->>U: nákupní seznam podle obchodů
```

## CLI

| Příkaz | Výstup |
|---|---|
| `recept "<chuť>"` | recepty z cache, nebo `{"hit": false, "key": ...}` |
| `ulozit-recept "<chuť>" --json '<recepty>'` | potvrzení, nebo chybový JSON při nevalidní struktuře |
| `akce --recept "<chuť>" --cislo N [--doma "..."] [--odkazy]` | nejlevnější akce pro uložený recept N |
| `akce --ingredience '<json>' [--doma "..."] [--odkazy]` | totéž pro seznam `[{"name","qty","unit"}]` |

`--recept --cislo` šetří tokeny: Claude neposílá ingredience znovu. URL nabídek jen s `--odkazy`.

## MCP server (Claude Desktop chat)

Spuštění: `python -m vyhodny_nakup.server` (entry point `vyhodny-nakup-mcp`), stdio — Claude
Desktop ho spouští jako podproces, nic neposlouchá na síti.

| Nástroj | Výstup |
|---|---|
| `recipe_lookup(craving)` | recepty z cache, nebo `{"hit": false, "key": ...}` |
| `recipe_save(craving, recipe_list)` | potvrzení, nebo `{"error": ...}` |
| `find_deals(craving, recipe_no=1, home=None, ingredients=None, links=False)` | nejlevnější akce pro uložený recept (nebo explicitní `ingredients`) |

Výstup je kompaktní JSON jako text (`structured_output=False`). Ruční test:
`python scripts/mcp_call.py --list`, `python scripts/mcp_call.py <tool> '<json args>'`.

## Cache (SQLite)

Soubor `~/.vyhodny-nakup/cache.sqlite` (adresář lze změnit `VYHODNY_NAKUP_HOME`).

| Data | Klíč | Platnost |
|---|---|---|
| recepty | normalizovaná chuť (malá písmena, bez diakritiky, aliasy) | trvale |
| nabídky | zdroj + hledaný výraz | 24 h, nejdéle do konce platnosti akce |
| prázdné výsledky | zdroj + hledaný výraz | 12 h |
| blokace zdrojů | zdroj | 6 h |

Prošlé nabídky se nemažou hned — slouží jako poslední záchrana, když jsou blokované všechny zdroje
(výstup pak nese varování „ceny z DD.MM.“).

## Fallback zdrojů

Pořadí akcniceny.cz → kupi.cz → letakomat.cz. Blokace = HTTP 403/429/503, captcha, opakovaná
síťová chyba. „Nenalezeno“ není blokace.

```mermaid
stateDiagram-v2
  [*] --> Akcniceny: akcniceny není blokovaný (6 h)
  [*] --> Kupi: akcniceny blokovaný
  [*] --> Letakomat: akcniceny i kupi blokované
  [*] --> StaleCache: všechny blokované
  Akcniceny --> Akcniceny: nalezeno / nenalezeno
  Akcniceny --> Kupi: blokace (zapsat na 6 h)
  Kupi --> Kupi: nalezeno / nenalezeno
  Kupi --> Letakomat: blokace (zapsat na 6 h)
  Letakomat --> Letakomat: nalezeno / nenalezeno
  Letakomat --> StaleCache: blokace (zapsat na 6 h)
  StaleCache --> [*]: výstup + varování „ceny z DD.MM.“
  Akcniceny --> [*]: konec běhu
  Kupi --> [*]: konec běhu (+ důvod přepnutí)
  Letakomat --> [*]: konec běhu (+ důvod přepnutí)
```

Přepnutí je „sticky“: v rámci běhu se k předchozímu zdroji nevrací.

## Tokenový rozpočet

| Krok | Opakovaný dotaz | Nové jídlo |
|---|---|---|
| Skill (Claude Code; načte se jen při použití) | ~500 | ~500 |
| `recept` (příkaz + výstup) | ~250 (hit) | ~80 (miss) |
| Generování receptů Claudem | 0 | ~1 200 |
| `ulozit-recept` (příkaz s JSON) | 0 | ~600 |
| `akce` (příkaz + výstup) | ~400–800 | ~400–800 |
| **Celkem (cíl)** | **< 2 000** | **< 4 000** |

Odhady pro Claude Code; ověřit měřením přes `/cost`. V Desktop chatu místo skillu
`instructions` + schémata 3 nástrojů, ty jsou v kontextu každé konverzace.

## Datový model

Definice v `src/vyhodny_nakup/models.py`.

- **Ingredient** — `name` (obecný obchodní název), `qty`, `unit` (g, kg, ml, l, ks, lžíce…).
- **Recipe** — `title`, `ingredients`, `servings`, `steps`.
- **Offer** — `source`, `product`, `shop`, `price` (Kč za balení), `pack_qty`, `pack_unit`
  (g/ml/ks), `valid_to`, `club_only` (karta/aplikace), `url`; odvozená `unit_price` (Kč/kg, l, ks).
- **SourceBlocked** — výjimka adaptéru při blokaci; spouští přepnutí zdroje.

## Moduly

| Modul | Odpovědnost |
|---|---|
| `cli.py` | vstup pro Claude Code: argumenty příkazů, serializace do kompaktního JSON |
| `server.py` | vstup pro Claude Desktop chat: lokální MCP server (stdio), nástroje + `instructions` |
| `recipes.py` | normalizace klíče, fuzzy lookup, validace a uložení receptů |
| `pantry.py` | fuzzy odečet „mám doma“ |
| `ingredients.py` | synonyma (`data/synonyms.yaml`), jednotky, přepočet balení |
| `optimizer.py` | výběr nejlevnější platné nabídky per položka |
| `deals.py` | orchestrace hledání akcí (`akce` / `find_deals`) |
| `cache.py` | SQLite úložiště |
| `sources/http.py` | HTTP klient, 1 req/s na host, detekce blokace |
| `sources/{akcniceny,kupi,letakomat}.py` | parsery výsledků vyhledávání |
| `sources/chain.py` | pořadí zdrojů, sticky fallback, paměť blokací |
