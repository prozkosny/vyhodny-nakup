# C4 diagramy

Zdroj pravdy: [`workspace.dsl`](workspace.dsl) (Structurizr DSL). Mermaid níže je kopie pro GitHub;
při změně upravit obojí.

## Vykreslení (Structurizr Lite)

```bash
docker run -it --rm -p 8080:8080 -v "$(pwd)/docs/c4:/usr/local/structurizr" structurizr/lite
```

Pak otevřít http://localhost:8080.

## Úroveň 1 – System Context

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

## Úroveň 2 – Containers

```mermaid
C4Container
  title vyhodny-nakup – Containers
  Person(user, "Uživatel")
  System_Ext(claude, "Anthropic Claude model")
  System_Ext(akc, "akcniceny.cz")
  System_Ext(kupi, "kupi.cz")
  System_Ext(let, "letakomat.cz")
  System_Boundary(app, "vyhodny-nakup") {
    Container(desk, "Claude Desktop – chat", "Claude Desktop", "Běžný chat; postup z instructions MCP serveru")
    Container(chat, "Claude Code chat + skill", "Claude Code, SKILL.md", "Rozhraní, recepty při cache miss")
    Container(mcp, "MCP server", "Python, stdio, lokální", "recipe_lookup, recipe_save, find_deals")
    Container(cli, "CLI vyhodny-nakup", "Python", "recept, ulozit-recept, akce")
    Container(core, "Jádro", "Python", "Deterministická logika, kompaktní JSON, nevolá LLM")
    ContainerDb(db, "SQLite cache", "SQLite", "Recepty (trvale), nabídky (TTL), blokace")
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
  Rel(core, akc, "Vyhledávání", "HTTPS")
  Rel(core, kupi, "Vyhledávání", "HTTPS")
  Rel(core, let, "Vyhledávání", "HTTPS")
```

## Úroveň 3 – Components (jádro)

```mermaid
C4Component
  title vyhodny-nakup – vstupní vrstvy nad sdíleným jádrem
  Container(mcp, "MCP server", "server.py, stdio", "Pro Claude Desktop chat")
  Container(cli, "CLI vyhodny-nakup", "cli.py", "Pro skill v Claude Code")
  ContainerDb(db, "SQLite cache", "SQLite")
  System_Ext(sites, "akcniceny.cz / kupi.cz / letakomat.cz")
  Container_Boundary(coreB, "Jádro") {
    Component(recipes, "recipes", "recipes.py", "Normalizace, fuzzy lookup, validace")
    Component(deals, "deals", "deals.py", "Orchestrace hledání akcí")
    Component(pantry, "pantry", "pantry.py", "Odečet mám doma")
    Component(ingredients, "ingredients", "ingredients.py", "Synonyma, jednotky, balení")
    Component(optimizer, "optimizer", "optimizer.py", "Nejlevnější per položka")
    Component(cache, "cache", "cache.py", "SQLite přístup")
    Component(chain, "chain", "sources/chain.py", "Pořadí zdrojů, sticky fallback")
    Component(adapters, "source adapters", "sources/*.py", "Parsery")
    Component(http, "http", "sources/http.py", "1 req/s, detekce blokace")
  }
  Rel(mcp, recipes, "recipe_lookup/recipe_save")
  Rel(mcp, deals, "find_deals")
  Rel(cli, recipes, "recept/ulozit-recept")
  Rel(cli, deals, "akce")
  Rel(recipes, cache, "recepty")
  Rel(deals, recipes, "ingredience receptu N")
  Rel(deals, pantry, "odečet")
  Rel(deals, chain, "nabídky")
  Rel(deals, optimizer, "výběr")
  Rel(deals, cache, "nabídky")
  Rel(optimizer, ingredients, "jednotky")
  Rel(pantry, ingredients, "synonyma")
  Rel(chain, adapters, "aktivní zdroj")
  Rel(chain, cache, "blokace")
  Rel(adapters, http, "GET")
  Rel(cache, db, "SQL")
  Rel(http, sites, "HTTPS")
```
