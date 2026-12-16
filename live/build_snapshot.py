#!/usr/bin/env python3
"""Buduje lekką migawkę pozycji pociągów na żywo (pozycje-na-zywo.json)
z publicznego feedu GTFS-Realtime mkuran.pl (dane ruchu PKP PLK).

Tylko biblioteka standardowa. Uruchamiany cyklicznie przez GitHub Actions
(.github/workflows/pozycje-na-zywo.yml), może też działać lokalnie.

Format wyjściowy (JSON, klucze krótkie ze względu na rozmiar):
  g   - czas wygenerowania migawki (epoch, s)
  f   - czas feedu źródłowego (epoch, s) — to jest wiek danych na żywo
  ds  - epoch północy Europe/Warsaw z dnia generowania (baza czasów)
  t   - lista kursów:
        n - numery pociągu (lista, np. ["5424", "5425"])
        d - data startu kursu (start_date z feedu, YYYY-MM-DD)
        a - kod przewoźnika (agency_id)
        s - przystanki: [stop_sequence, arr, dep] albo [stop_sequence, arr, dep, 1]
            arr/dep = minuty od północy Europe/Warsaw (baza ds), null gdy brak;
            czwarty element 1 występuje tylko, gdy czas w feedzie był
            potwierdzony (confirmed = czas faktyczny, nie prognoza).

Filtrowanie: kursy ze start_date wczoraj/dziś/jutro (Europe/Warsaw), których
przedział czasu przecina okno [teraz-2h, teraz+24h]. Plik docelowo < 3 MB.

Plik jest nadpisywany tylko, gdy zmieniła się treść kursów — dzięki temu
cykliczny commit w GitHub Actions powstaje wyłącznie przy realnej zmianie.
"""

import json
import math
import os
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

FEED_URL = "https://mkuran.pl/gtfs/polish_trains/updates.json"
OUT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pozycje-na-zywo.json")


def warsaw_tz():
    """Europe/Warsaw: zoneinfo, a w razie braku tzdata — reguły UE (CET/CEST)."""
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo("Europe/Warsaw")
    except Exception:
        from datetime import tzinfo

        class WarsawFallback(tzinfo):
            @staticmethod
            def _last_sunday(year, month):
                d = datetime(year, month, 31)
                while d.weekday() != 6:
                    d -= timedelta(days=1)
                return d

            def _is_dst(self, dt):
                if dt is None:
                    return False
                start = self._last_sunday(dt.year, 3).replace(hour=2)
                end = self._last_sunday(dt.year, 10).replace(hour=3)
                naive = dt.replace(tzinfo=None)
                return start <= naive < end

            def utcoffset(self, dt):
                return timedelta(hours=2) if self._is_dst(dt) else timedelta(hours=1)

            def dst(self, dt):
                return timedelta(hours=1) if self._is_dst(dt) else timedelta(0)

            def tzname(self, dt):
                return "CEST" if self._is_dst(dt) else "CET"

        return WarsawFallback()


def parse_iso(s):
    if not s:
        return None
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def fetch_feed():
    """Pobranie feedu z ponowieniami (poprawka 2026-12-16).

    Serwer potrafi urwać transmisję w połowie odpowiedzi
    (http.client.IncompleteRead przy ~4 MB JSON-a) — pojedyncza próba
    bez ponowienia kończyła wtedy cały przebieg błędem i mailem
    z GitHuba. Ponawiamy do 4 razy z rosnącą przerwą; dopiero kompletny,
    poprawnie sparsowany JSON kończy pobieranie. Po 4 niepowodzeniach
    wyjątek przerywa przebieg jak dotąd (prawdziwa awaria źródła ma
    być widoczna, nie ukrywana)."""
    last_exc = None
    for attempt, delay in enumerate((0, 5, 15, 30)):
        if delay:
            time.sleep(delay)
        try:
            req = urllib.request.Request(FEED_URL, headers={"User-Agent": "nawigacja-kolejowa-migawka/1.0"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                raw = resp.read()
            return json.loads(raw.decode("utf-8"))
        except Exception as exc:  # IncompleteRead, URLError, błąd JSON, ...
            last_exc = exc
            print(f"próba {attempt + 1}/4 pobrania feedu nieudana: {exc!r}")
    raise last_exc


def main():
    tz = warsaw_tz()
    now = datetime.now(tz)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    days = {
        (now - timedelta(days=1)).date().isoformat(),
        now.date().isoformat(),
        (now + timedelta(days=1)).date().isoformat(),
    }
    win_lo = now - timedelta(hours=2)
    win_hi = now + timedelta(hours=24)

    feed = fetch_feed()

    feed_dt = parse_iso(feed.get("timestamp"))

    def mins(dt):
        if dt is None:
            return None
        return math.floor((dt - midnight).total_seconds() / 60 + 0.5)

    trips = []
    for t in feed.get("trip_updates") or []:
        if t.get("start_date") not in days:
            continue
        sts = t.get("stop_times") or []
        times = [parse_iso(x) for st in sts for x in (st.get("arrival"), st.get("departure")) if x]
        times = [x for x in times if x is not None]
        if not times:
            continue
        if max(times) < win_lo or min(times) > win_hi:
            continue
        stops = []
        for st in sts:
            row = [st.get("stop_sequence"), mins(parse_iso(st.get("arrival"))), mins(parse_iso(st.get("departure")))]
            if st.get("confirmed"):
                row.append(1)
            stops.append(row)
        trips.append({"n": t.get("numbers") or [], "d": t.get("start_date"), "a": t.get("agency_id"), "s": stops})

    payload = {
        "g": int(now.timestamp()),
        "f": int(feed_dt.timestamp()) if feed_dt else int(now.timestamp()),
        "ds": int(midnight.timestamp()),
        "t": trips,
    }

    # Nadpisuj tylko przy realnej zmianie treści kursów (stabilny znacznik czasu
    # przy braku zmian -> brak pustych commitów w Actions).
    if os.path.exists(OUT_PATH):
        try:
            old = json.load(open(OUT_PATH, encoding="utf-8"))
            if old.get("t") == trips and old.get("ds") == payload["ds"]:
                print("brak zmian w kursach — plik bez zmian")
                return 0
        except Exception:
            pass

    text = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    with open(OUT_PATH, "w", encoding="utf-8") as fh:
        fh.write(text)
    print(f"zapisano {OUT_PATH}: {len(trips)} kursów, {len(text.encode('utf-8'))} B")
    return 0


if __name__ == "__main__":
    sys.exit(main())
