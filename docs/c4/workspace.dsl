workspace "vyhodny-nakup" "Recept z chuti a nejlevnější akční ceny ingrediencí." {

    !identifiers hierarchical

    model {
        user = person "Uživatel" "Chce uvařit jídlo a nakoupit ingredience co nejlevněji."

        claude = softwareSystem "Anthropic Claude model" "LLM v chatu; generuje recepty." {
            tags "External"
        }
        akcniceny = softwareSystem "akcniceny.cz" "Agregátor letáků (primární zdroj)." {
            tags "External"
        }
        kupi = softwareSystem "kupi.cz" "Agregátor letáků (fallback 1)." {
            tags "External"
        }
        letakomat = softwareSystem "letakomat.cz" "Agregátor letáků (fallback 2)." {
            tags "External"
        }

        app = softwareSystem "vyhodny-nakup" "Recepty a nejlevnější akce; Claude Desktop chat přes lokální MCP, Claude Code přes CLI." {
            desktop = container "Claude Desktop – chat" "Běžný chat na tomto počítači; postup z instructions MCP serveru; recepty jen při cache miss." "Claude Desktop"
            chat = container "Claude Code chat + skill" "Rozhraní; generuje recepty jen při cache miss." "Claude Code, SKILL.md"
            mcp = container "MCP server (Python, stdio, lokální)" "Tenká vrstva: nástroje recipe_lookup, recipe_save, find_deals; instructions s postupem. Nevolá LLM." "Python, stdio; server.py"
            cli = container "CLI vyhodny-nakup" "Tenká vrstva: příkazy recept, ulozit-recept, akce; tiskne kompaktní JSON. Nevolá LLM." "Python; cli.py"
            db = container "SQLite cache" "Recepty (trvale), nabídky (TTL), blokace zdrojů." "SQLite" {
                tags "Database"
            }
            core = container "Jádro" "Sdílená deterministická logika pro CLI i MCP server; kompaktní JSON." "Python" {
                recipes = component "recipes" "Normalizace chuti, fuzzy lookup, validace receptů." "recipes.py"
                deals = component "deals" "Orchestrace hledání akcí." "deals.py"
                pantry = component "pantry" "Fuzzy odečet mám doma." "pantry.py"
                ingredients = component "ingredients" "Synonyma, jednotky, balení." "ingredients.py, data/synonyms.yaml"
                optimizer = component "optimizer" "Nejlevnější platná nabídka per položka." "optimizer.py"
                cache = component "cache" "Přístup k SQLite." "cache.py"
                chain = component "chain" "Pořadí zdrojů a sticky fallback." "sources/chain.py"
                adapters = component "source adapters" "Parsery výsledků vyhledávání." "sources/akcniceny.py, kupi.py, letakomat.py"
                http = component "http" "HTTP klient, 1 req/s na host, detekce blokace." "sources/http.py"
            }
        }

        user -> app.desktop "Píše jídlo a co má doma"
        user -> app.chat "Píše chuť a co má doma"
        app.desktop -> claude "Inference"
        app.chat -> claude "Inference"
        app.desktop -> app.mcp "Volá nástroje" "MCP stdio"
        app.chat -> app.cli "Spouští příkazy" "Bash"

        app.mcp -> app.core.recipes "recipe_lookup, recipe_save"
        app.mcp -> app.core.deals "find_deals"
        app.cli -> app.core.recipes "recept, ulozit-recept"
        app.cli -> app.core.deals "akce"
        app.core.recipes -> app.core.cache "Čte/zapisuje recepty"
        app.core.deals -> app.core.recipes "Načte ingredience receptu N"
        app.core.deals -> app.core.pantry "Odečte mám doma"
        app.core.deals -> app.core.chain "Hledá nabídky"
        app.core.deals -> app.core.optimizer "Vybere nejlevnější"
        app.core.deals -> app.core.cache "Čte/zapisuje nabídky"
        app.core.optimizer -> app.core.ingredients "Jednotky a balení"
        app.core.pantry -> app.core.ingredients "Synonyma"
        app.core.chain -> app.core.adapters "Volá aktivní zdroj"
        app.core.chain -> app.core.cache "Paměť blokací"
        app.core.adapters -> app.core.http "Stahuje stránky"
        app.core.cache -> app.db "SQL"
        app.core.http -> akcniceny "Vyhledávání" "HTTPS"
        app.core.http -> kupi "Vyhledávání" "HTTPS"
        app.core.http -> letakomat "Vyhledávání" "HTTPS"
    }

    views {
        systemContext app "Context" {
            include *
            autolayout lr
        }

        container app "Containers" {
            include *
            autolayout lr
        }

        component app.core "Components" {
            include *
            autolayout lr
        }

        styles {
            element "Person" {
                shape Person
                background #08427b
                color #ffffff
            }
            element "Software System" {
                background #1168bd
                color #ffffff
            }
            element "Container" {
                background #438dd5
                color #ffffff
            }
            element "Component" {
                background #85bbf0
                color #000000
            }
            element "Database" {
                shape Cylinder
            }
            element "External" {
                background #999999
                color #ffffff
            }
        }
    }
}
