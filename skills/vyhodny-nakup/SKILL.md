---
name: vyhodny-nakup
description: Use when the user says what they feel like eating (e.g. "mám chuť na svíčkovou", "dal bych si smažák") or asks where to buy recipe ingredients cheapest in Czech shops' current discounts.
---

# Výhodný nákup

Goal: fewest tokens. The `vyhodny-nakup` CLI (run via Bash, prints compact JSON) does all lookups; you only write recipes on a cache miss and present results. Reply in Czech, briefly. If the command is missing, tell the user to run `pip install -e <plugin folder>`.

1. `vyhodny-nakup recept "<chuť>"`
   - `"hit":true` → show recipe titles (1 line each), let the user pick. Do NOT write new recipes.
   - `"hit":false` → write 1–3 recipes and save them ONCE:
     `vyhodny-nakup ulozit-recept "<chuť>" --json '[{"title":..,"servings":4,"ingredients":[{"name":..,"qty":..,"unit":..}],"steps":[..]}]'`
     Rules: ingredient `name` = generic Czech shop product ("hovězí maso", "smetana ke šlehání", "kořenová zelenina", no brands), `qty` number or null, `unit` g/kg/ml/l/ks or null, max 6 short steps. On `{"error":..}` fix and resend. Then show titles.
2. After the pick, ask in one line what they have at home for this recipe (unless they already said). Never assume pantry items.
3. `vyhodny-nakup akce --recept "<chuť>" --cislo <N> --doma "<co má doma, čárkami>"` (add `--odkazy` only if the user wants links).
4. Present: table per shop (product, packs × price, until, 💳 if `club`), shop subtotals, total; then one line "Není v akci: …" from `not_on_sale`; `home` as skipped. Always show `events` and `stale` verbatim — never hide a source switch or old data. Say which source the prices are from.
5. Show recipe steps only if the user asks.
