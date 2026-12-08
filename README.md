# Nawigacja kolejowa — lustro magazynu danych

Publiczne lustro magazynu danych aplikacji **Nawigacja kolejowa**. Aplikacja czyta stąd
manifest i pakiety danych, ponieważ `raw.githubusercontent.com` wysyła nagłówek
`Access-Control-Allow-Origin: *` (Google Drive, gdzie leży magazyn główny, tego nie robi,
więc przeglądarka nie może go odczytać bezpośrednio).

Zawartość:

- `manifest.json` — spis pakietów z sumami SHA-256, datami i źródłami.
- `wos-cala-siec.json` — Wykaz Ostrzeżeń Stałych (Dodatek 2) dla całej sieci PLK.
- `wos-prawdziwy-katowice-warszawa.json` — WOS korytarza pilota Katowice — Warszawa.
- `predkosci-drogowe-cala-siec.json` — prędkości drogowe, załącznik 2.1 Regulaminu sieci PLK.
- `rozklady-gtfs-kompakt.json` — indeks rozkładów jazdy (GTFS „Polish Trains”).
- `rozklad-od-13-12-2026.json` — status rozkładu od 13.12.2026.
- `mapowanie-linii.json` — przypisanie kursów do linii i kilometrażu (zał. 2.6 PLK).

Wszystkie dane pochodzą wyłącznie ze źródeł publicznych (PKP PLK, portalwos.pl, mkuran.pl).
Magazyn główny: folder „Nawigacja kolejowa — dane aplikacji” na Google Drive.
Aktualizacją zajmuje się automatyczny kolektor — publikuje w oba miejsca jednocześnie.
