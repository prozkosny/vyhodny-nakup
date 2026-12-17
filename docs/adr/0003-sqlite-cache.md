# 0003 – SQLite jako cache

Stav: přijato (2026-12-17)

## Kontext
Potřebujeme ukládat recepty (trvale), nabídky (s TTL) a stav blokací zdrojů. Aplikace běží lokálně
u jednoho uživatele, bez serveru.

## Rozhodnutí
Jeden soubor SQLite `~/.vyhodny-nakup/cache.sqlite` (adresář přes `VYHODNY_NAKUP_HOME`).
Platnost: recepty trvale; nabídky 24 h, nejdéle do konce platnosti akce; prázdné výsledky 12 h;
blokace zdroje 6 h. Prošlé nabídky slouží jako záloha, když jsou blokované všechny zdroje.

## Důsledky
- Bez závislostí navíc (sqlite3 je ve standardní knihovně), funguje na Windows i Linuxu.
- Žádná sdílená cache mezi uživateli.
- Schéma se mění ručně; při nekompatibilní změně lze cache smazat (recepty se pak generují znovu).
