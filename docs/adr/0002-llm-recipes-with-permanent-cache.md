# 0002 – Recepty z LLM s trvalou cache

Stav: přijato (2026-12-17)

## Kontext
Recept podle chuti potřebuje porozumění jazyku. Scraping receptových webů by přidal další křehké
parsery a právní nejistotu. Generování receptu modelem stojí ~1–2k tokenů pokaždé.

## Rozhodnutí
Recepty generuje Claude v chatu, ale jen když `vyhodny-nakup recept` vrátí `"hit": false`.
`vyhodny-nakup ulozit-recept` je validuje (struktura: název, ingredience, množství, jednotka)
a uloží trvale pod normalizovaným klíčem chuti (malá písmena, bez diakritiky, aliasy).
Lookup hledá přesně i fuzzy. `akce --recept --cislo N` načte ingredience z uloženého receptu,
takže je Claude nemusí posílat znovu.

## Důsledky
- Opakovaný dotaz na stejné jídlo negeneruje nic.
- Množství z LLM mohou být kuchařsky nepřesná; validuje se jen struktura.
- Nevalidní recept `ulozit-recept` odmítne s chybovým JSON (žádný tichý výpadek).
- Cache receptů nemá expiraci; oprava = ruční smazání záznamu.
