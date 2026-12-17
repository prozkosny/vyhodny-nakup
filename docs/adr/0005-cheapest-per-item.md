# 0005 – Nejlevněji po položkách

Stav: přijato (2026-12-17)

## Kontext
Nákup lze optimalizovat po položkách (každá nejlevněji), nebo po obchodech (minimum obchodů,
cena cesty). Druhé vyžaduje polohu uživatele a model nákladů na cestu.

## Rozhodnutí
Každá položka zvlášť nejlevněji. Porovnání podle ceny za počet balení potřebných na množství
z receptu a podle ceny za jednotku (Kč/kg, Kč/l, Kč/ks). Jen akce platné dnes; ceny jen
s kartou/aplikací jsou označené. Výstup seskupený podle obchodu. „Mám doma“ (seznam bez množství,
per volání) se odečte předem fuzzy matchem v Pythonu.

## Důsledky
- Výsledek může znamenat nákup v 5–6 obchodech; cestu aplikace nepočítá.
- Položky bez akce se vypíšou jako „není v akci“.
- Přesnost závisí na párování názvů a převodu jednotek/balení (největší zdroj chyb).
