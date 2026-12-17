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

        app = softwareSystem "vyhodny-nakup" "Claude Code plugin: recepty a nejlevnější akce." {
            chat = container "Claude Code chat + skill" "Rozhraní; generuje recepty jen při cache miss." "Claude Code, SKILL.md"
            db = container "SQLite cache" "Recepty (trvale), nabídky (TTL), blokace zdrojů." "SQLite" {
                tags "Database"
            }
            cli = container "CLI vyhodny-nakup" "Deterministická logika; tiskne kompaktní JSON. Nevolá LLM." "Python" {
                main = component "cli" "Příkazy recept, ulozit-recept, akce." "cli.py"
                recipes = component "recipes" "Normalizace chuti, fuzzy lookup, validace receptů." "recipes.py"
                deals = component "deals" "Orchestrace příkazu akce." "deals.py"
                pantry = component "pantry" "Fuzzy odečet mám doma." "pantry.py"
                ingredients = component "ingredients" "Synonyma, jednotky, balení." "ingredients.py, data/synonyms.yaml"
                optimizer = component "optimizer" "Nejlevnější platná nabídka per položka." "optimizer.py"
                cache = component "cache" "Přístup k SQLite." "cache.py"
                chain = component "chain" "Pořadí zdrojů a sticky fallback." "sources/chain.py"
                adapters = component "source adapters" "Parsery výsledků vyhledávání." "sources/akcniceny.py, kupi.py, letakomat.py"
                http = component "http" "HTTP klient, 1 req/s na host, detekce blokace." "sources/http.py"
            }
        }

        user -> app.chat "Píše chuť a co má doma"
        app.chat -> claude "Inference"
        app.chat -> app.cli.main "Spouští příkazy" "Bash"

        app.cli.main -> app.cli.recipes "recept, ulozit-recept"
        app.cli.main -> app.cli.deals "akce"
        app.cli.recipes -> app.cli.cache "Čte/zapisuje recepty"
        app.cli.deals -> app.cli.recipes "Načte ingredience receptu N"
        app.cli.deals -> app.cli.pantry "Odečte mám doma"
        app.cli.deals -> app.cli.chain "Hledá nabídky"
        app.cli.deals -> app.cli.optimizer "Vybere nejlevnější"
        app.cli.deals -> app.cli.cache "Čte/zapisuje nabídky"
        app.cli.optimizer -> app.cli.ingredients "Jednotky a balení"
        app.cli.pantry -> app.cli.ingredients "Synonyma"
        app.cli.chain -> app.cli.adapters "Volá aktivní zdroj"
        app.cli.chain -> app.cli.cache "Paměť blokací"
        app.cli.adapters -> app.cli.http "Stahuje stránky"
        app.cli.cache -> app.db "SQL"
        app.cli.http -> akcniceny "Vyhledávání" "HTTPS"
        app.cli.http -> kupi "Vyhledávání" "HTTPS"
        app.cli.http -> letakomat "Vyhledávání" "HTTPS"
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

        component app.cli "Components" {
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
