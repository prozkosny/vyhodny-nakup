# 0004 – Pořadí zdrojů a sticky fallback

Stav: přijato (2026-12-17)

## Kontext
Tři agregátory letáků (akcniceny.cz, kupi.cz, letakomat.cz) mohou scraping kdykoli zablokovat.
robots.txt všech tří vyhledávací stránky povoluje (ověřeno 2026-12-17; akcniceny Crawl-delay 1).
Dotazování všech tří pro každou položku by ztrojnásobilo požadavky i zátěž webů.

## Rozhodnutí
- Pořadí: akcniceny.cz (primární) → kupi.cz → letakomat.cz.
- Blokace = HTTP 403/429/503, captcha, opakovaná síťová chyba. Pak přepnutí na další zdroj
  a zbytek běhu jede jen na něm (sticky). Blokace se pamatuje 6 h.
- „Nenalezeno“ přepnutí nespouští.
- Všechny blokované → stará cache s varováním „ceny z DD.MM.“.
- 1 req/s na host, neutrální User-Agent, žádné obcházení captchy.
- Každé přepnutí a jeho důvod jsou ve výstupu.

## Důsledky
- „Nejlevněji“ = v rámci aktivního zdroje, ne napříč všemi třemi weby.
- Jeden běh může mít ceny ze dvou zdrojů (před a po přepnutí); výstup uvádí zdroj per položka.
- Nový zdroj = nový adaptér + zařazení v `sources/chain.py`.
