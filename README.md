# vyhodny-nakup

Napíšete, na co máte chuť, dostanete 1–3 recepty a pro vybraný recept nejlevnější aktuální
akční ceny ingrediencí z českých agregátorů letáků (akcniceny.cz, kupi.cz, letakomat.cz).

Dva způsoby použití nad stejným jádrem a stejnou cache:
1. **Běžný chat v aplikaci Claude Desktop** — přes lokální MCP server (viz níže).
2. **Claude Code** — skill `/vyhodny-nakup`, který volá CLI.

Neoficiální nástroj pro osobní použití. Není spojen s žádným z uvedených webů.

## Jak to vypadá

```
Vy:     /vyhodny-nakup chci svíčkovou
Claude: 1) Svíčková na smetaně (klasická)  2) Rychlá svíčková z vepřové panenky
Vy:     jedničku, doma mám mrkev, cibuli a vejce
Claude: Nákup podle obchodů (zdroj: akcniceny.cz, ceny platné k 17.12.)
        Albert   hovězí zadní 1 kg ............ 249,90 Kč (do 21.12.)
        Lidl     smetana ke šlehání 2× 250 ml .. 59,80 Kč (Lidl Plus)
        Kaufland celer bulva 1 ks ............. 19,90 Kč
        Není v akci: kořenová petržel, nové koření
        Celkem v akci: 329,60 Kč
```

(Ilustrativní výstup, ne skutečné ceny.)

## Použití v běžném chatu (Claude Desktop)

Funguje jen v desktopové aplikaci Claude na tomto počítači (ne na claude.ai na webu ani v mobilu).
Nic se neinstaluje — stačí Python se závislostmi, který už na počítači je.

Jednorázové nastavení: Claude Desktop → Settings → Developer → Edit Config
(`claude_desktop_config.json`), doplnit:

```json
"mcpServers": {
  "vyhodny-nakup": {
    "command": "python",
    "args": ["-m", "vyhodny_nakup.server"],
    "env": { "PYTHONPATH": "C:\\dev\\vyhodny-nakup\\src" }
  }
}
```

Pak Claude Desktop restartovat. V záložce Chat stačí napsat jídlo:

```
Vy:     svíčková na smetaně
Claude: Mám recept „Svíčková na smetaně (klasická)“. Co máte doma?
Vy:     mrkev, cibuli, vejce
Claude: Nákup podle obchodů (zdroj: akcniceny.cz) … Celkem v akci: 329,60 Kč
```

Lokální MCP server (`python -m vyhodny_nakup.server`, po `pip install -e .` také
`vyhodny-nakup-mcp`) komunikuje přes stdio — Claude Desktop ho sám spouští jako podproces,
nic neposlouchá na síti. Postup (dřív ve skillu) nese server v `instructions`, protože běžný chat
skill nemá. Nástroje:

| Nástroj | Účel |
|---|---|
| `recipe_lookup(craving)` | recepty z cache; miss → `{"hit": false, "key": ...}` |
| `recipe_save(craving, recipe_list)` | uloží 1–3 recepty od Clauda; nevalidní → `{"error": ...}` |
| `find_deals(craving, recipe_no=1, home=None, ingredients=None, links=False)` | nejlevnější akce; ingredience načte z uloženého receptu |

Ruční test bez Claude Desktop: `python scripts/mcp_call.py --list`,
`python scripts/mcp_call.py recipe_lookup '{"craving": "svíčková"}'`.

## Použití v Claude Code (skill + CLI)

Požadavky: Python ≥ 3.11, Claude Code.

```bash
pip install -e .          # dá příkaz vyhodny-nakup na PATH
```

V Claude Code:

```
/plugin marketplace add <cesta-k-repu-nebo-github-repo>
/plugin install vyhodny-nakup@vyhodny-nakup
```

Plugin obsahuje jen skill `/vyhodny-nakup`; ten volá CLI přes Bash. Nepotřebuje žádné API klíče —
jediný LLM je Claude ve vašem chatu.

## Jak šetří tokeny

- Recept generuje Claude **jen při cache miss** a uloží ho trvale do SQLite
  (`~/.vyhodny-nakup/cache.sqlite`, adresář lze změnit proměnnou `VYHODNY_NAKUP_HOME`).
- Stahování, parsování, odečet „mám doma“ a výběr nejlevnější nabídky dělá deterministický Python
  a vrací Claudovi kompaktní JSON, ne HTML.
- MCP server jen lokálně pro chat v Claude Desktop (3 malé nástroje, kompaktní JSON jako text);
  Claude Code používá CLI přes Bash → žádná schémata nástrojů v kontextu jeho konverzací.
- Ingredience se načítají z uloženého receptu (`--recept --cislo`, resp. `find_deals(craving,
  recipe_no)`), Claude je neposílá znovu.
- Cíl: opakovaný dotaz < 2k tokenů, nové jídlo < 4k tokenů.

Příkazy CLI (lze spouštět i ručně):

| Příkaz | Účel |
|---|---|
| `vyhodny-nakup recept "<chuť>"` | recepty z cache; miss → `{"hit": false, "key": ...}` |
| `vyhodny-nakup ulozit-recept "<chuť>" --json '<recepty>'` | uloží 1–3 recepty od Clauda; nevalidní → chybový JSON |
| `vyhodny-nakup akce --recept "<chuť>" --cislo N --doma "mrkev, vejce"` | nejlevnější akce pro recept N |
| `vyhodny-nakup akce --ingredience '<json>' [--doma ...]` | totéž pro libovolný seznam `[{"name","qty","unit"}]` |

Přepínač `--odkazy` přidá k položkám URL nabídek. Alternativně `python -m vyhodny_nakup ...`.

## Zdroje a fallback

Pořadí: **akcniceny.cz → kupi.cz → letakomat.cz**.

- Při blokaci (HTTP 403/429/503, captcha, opakovaná síťová chyba) se přepne na další zdroj
  a zbytek běhu už jede jen na něm. Blokace se pamatuje 6 h.
- „Položka není v akci“ přepnutí nespouští.
- Všechny zdroje blokované → ceny ze staré cache s viditelným varováním („ceny z DD.MM.“).
- Cache nabídek: 24 h (prázdný výsledek 12 h), nejdéle do konce platnosti akce.
- Výstup vždy uvádí zdroj cen a důvod případného přepnutí.

Slušnost: robots.txt všech tří webů vyhledávací stránky povoluje (ověřeno 2026-12-17);
dodržujeme 1 požadavek/s na web, neutrální User-Agent, žádné obcházení captchy.

## Jak vybírá „nejlevněji“

- Každá položka zvlášť nejlevněji — může to znamenat více obchodů; cestu mezi nimi aplikace nepočítá.
- Porovnává cenu za počet balení potřebných na množství z receptu a cenu za jednotku (Kč/kg, Kč/l, Kč/ks).
- Jen akce platné dnes; ceny jen s kartou/aplikací jsou označené.
- „Mám doma“ se zadává u každého dotazu (seznam bez množství), nic se neukládá.

## Omezení

1. **Párování ingrediencí** — „hovězí zadní“ vs. názvy produktů v letácích; největší zdroj nepřesnosti.
2. **Jednotky a balení** — 200 ml v receptu vs. multipack 4× 250 ml.
3. **Region** — regionální a online-only akce v1 nerozlišuje.
4. **Většina položek nebývá v akci** — výstup to přizná řádkem „není v akci“.
5. **Křehké parsery** — změna HTML webu rozbije parser; testy nad fixtures to odhalí.
6. **Recepty z LLM** — kontroluje se struktura, ne kuchařská správnost množství.
7. „Nejlevněji“ = v rámci aktivního zdroje (agreguje více obchodů), ne napříč všemi třemi weby.

## Architektura

```mermaid
C4Context
  title vyhodny-nakup – System Context
  Person(user, "Uživatel", "Chce uvařit jídlo a nakoupit levně")
  System(app, "vyhodny-nakup", "Recepty + nejlevnější akce (Desktop chat přes MCP, Claude Code přes CLI)")
  System_Ext(claude, "Anthropic Claude model", "LLM v chatu, generuje recepty")
  System_Ext(akc, "akcniceny.cz", "Agregátor letáků (primární)")
  System_Ext(kupi, "kupi.cz", "Agregátor letáků (fallback 1)")
  System_Ext(let, "letakomat.cz", "Agregátor letáků (fallback 2)")
  Rel(user, app, "Píše chuť, co má doma")
  Rel(app, claude, "Konverzace, generování receptu")
  Rel(app, akc, "Vyhledává akce", "HTTPS")
  Rel(app, kupi, "Vyhledává akce", "HTTPS")
  Rel(app, let, "Vyhledává akce", "HTTPS")
```

```mermaid
C4Container
  title vyhodny-nakup – Containers
  Person(user, "Uživatel")
  System_Ext(claude, "Anthropic Claude model")
  System_Ext(sites, "akcniceny.cz / kupi.cz / letakomat.cz", "Agregátory letáků")
  System_Boundary(app, "vyhodny-nakup") {
    Container(desk, "Claude Desktop – chat", "Claude Desktop", "Běžný chat; postup z instructions MCP serveru")
    Container(chat, "Claude Code chat + skill", "Claude Code, SKILL.md", "Rozhraní, generuje recepty při cache miss")
    Container(mcp, "MCP server", "Python, stdio, lokální", "recipe_lookup / recipe_save / find_deals")
    Container(cli, "CLI vyhodny-nakup", "Python", "recept / ulozit-recept / akce")
    Container(core, "Jádro", "Python", "Cache, scraping, párování, optimalizace; kompaktní JSON")
    ContainerDb(db, "SQLite cache", "SQLite", "Recepty (trvale), nabídky, blokace zdrojů")
  }
  Rel(user, desk, "Píše")
  Rel(user, chat, "Píše")
  Rel(desk, claude, "Inference")
  Rel(chat, claude, "Inference")
  Rel(desk, mcp, "Volá nástroje", "MCP stdio")
  Rel(chat, cli, "Spouští příkazy", "Bash")
  Rel(mcp, core, "Volá")
  Rel(cli, core, "Volá")
  Rel(core, db, "Čte/zapisuje")
  Rel(core, sites, "Vyhledávání, 1 req/s", "HTTPS")
```

Podrobnosti: [docs/architecture.md](docs/architecture.md), [C4 diagramy](docs/c4/README.md),
[rozhodnutí (ADR)](docs/adr/).

## Vývoj

```bash
pip install -e ".[dev]"
python -m pytest
python -m ruff check src tests
```

## Disclaimer

Neoficiální nástroj. Data o cenách patří provozovatelům webů akcniceny.cz, kupi.cz a letakomat.cz
a obchodním řetězcům. Určeno jen pro osobní použití; ceny ověřte v obchodě.

## Licence

[MIT](LICENSE)
