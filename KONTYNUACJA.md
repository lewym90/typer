# Typer – notatka do kontynuacji pracy (stan na 3.12.2026, wersja 71)

Plik dla Claude'a (albo innej osoby), który przejmuje pracę nad Typerem na innym koncie. Przeczytaj go w całości przed pierwszą zmianą.

## Jak rozmawiać z właścicielem
- Po polsku, po koleżeńsku, na „Ty”, bez owijania w bawełnę.
- **Zero technicznego żargonu** w odpowiedziach (commity, hooki, gałęzie itp.). Mów, co się zmieniło w aplikacji i co z tego ma.
- Nie bądź zachowawczy – właściciel chce realnej, kreatywnej pracy (modelowanie, testy na danych), a nie listy ograniczeń.
- Zanim cokolwiek zrestartujesz na serwerze, zapytaj – na tym samym serwerze działają jego inne aplikacje. Nigdy `reboot`; Typer restartuje się przez `systemctl restart typer-ai`.

## Decyzje, które nie podlegają dyskusji
- AI **wyłącznie na darmowym kluczu Gemini**. Kaskada: najmocniejszy model, a gdy wyczerpie limit – następny (`ai_raport._pytaj`, `modele()`, `_ranga_modelu`). Limit dzienny to normalny stan, nie awaria. Brak wyszukiwania Google (darmowy plan).
- **Pewne** – stroją pod skuteczność. **Value** – stroją pod zysk.
- Podatek 12% – opcja w Ustawieniach, domyślnie wyłączona.
- Pokazujemy prawdziwą skuteczność z dziennika (stare hasło 78% / 328 257 meczów usunięte).

## Jak to działa
- Aplikacja (PWA): `docs/index.html`, publikowana na GitHub Pages: https://lewym90.github.io/typer
- Liczenie: Python w `typer/*.py`, uruchamiane przez `.github/workflows/typer.yml` co 30 min. Dane w `docs/data/*.json|csv`, archiwum w `docs/data/archiwum/` (kursy PL, Pinnacle rano/zamknięcie, rozliczone, składy, wyniki).
- Serwer (VPS, Ubuntu): https://188-68-247-201.sslip.io (adres **.201**, nie .55). Usługa `typer-ai.service` (`typer/serwer_ai.py`): analizy AI na żądanie jako zadania w tle (`POST /analiza` z `zadanie:1` → id, aplikacja odpytuje `GET /analiza/<id>` co 4 s do 8 min), kopia ustawień `/typer-kopia/<kod>`. Na serwerze działa też zbieracz kursów polskich bukmacherów (`zbieracz.py`, `kursy_vps.py` – pobierane z repo) → `docs/data/kursy_vps.json` dla listy `docs/data/lista_vps.json`.
- Źródła kursów: The Odds API (darmowe 500 kredytów/mies., `LIGI_DO_SKANU`, `budzet_dzienny`), Pinnacle guest API (darmowe, `typer/pinnacle.py`), polscy bukmacherzy z serwera.
- Numer wersji: `WERSJA` w `typer/core.py` i `WERSJA_APLIKACJI` w `docs/index.html` – zawsze zmieniać oba naraz. Teraz: **71**.

## Praca z repozytorium
- Serwer i bot `typer-bot` same zapisują do repo (czasem przepisując historię). Przed zmianą zawsze: `git fetch` → `git reset --hard origin/main` (swoje zmiany odłóż `git stash` i przywróć `git stash pop`). Nigdy force-push.
- **Budzik** (`.github/workflows/budzik.yml`, od wersji 71): GitHub gubi zaplanowane uruchomienia, więc osobne długie zadanie co minutę sprawdza, kiedy Typer ostatnio liczył, i uruchamia go, gdy minęło 30 min (6:00–23:59 czasu polskiego). Po ok. 5 h 45 min uruchamia swojego następcę; zapasowo GitHub wzbudza go co pół godziny (drugi budzik sam się kończy).
- Ręczne uruchomienie liczenia, gdy trzeba od razu:
  `gh api -X POST repos/lewym90/typer/actions/workflows/typer.yml/dispatches -f ref=main`
- Normalne liczenie trwa ok. 15–25 min (limit zadania 50 min). Po uruchomieniu sprawdź na żywo `docs/data/status.json` (pole `wersja`) i `dzis.json`.
- Nie dodawaj do repo `typer/__pycache__/`.

## Historia ostatnich wersji
- **63–66**: punkty 1–44 z listy pomysłów właściciela, pełny nowy wygląd wg jego makiet, ikona z lwem i 11 grafik, darmowe Gemini.
- **67**: pierwsza zmiana reguły Value.
- **68**: alarm „brak kursów bukmachera” liczy tylko mecze, które jeszcze się nie zaczęły (`zdrowie.py`).
- **69**: AI na serwerze jako zadania w tle (naprawa „Load failed” w Safari).
- **70**: nowa reguła Value (`typer/value_pl.py`): tylko wynik meczu i podwójna szansa (`1, X, 2, 1X, X2, 12`), polski kurs ≥10% powyżej uczciwego kursu Pinnacle, kurs 1,30–5,0, EV ≤40%, różnica szans ≤15 pkt. Pozostałe kandydaty zapisywane jako obserwacja (`obserwacja=1`). Tenis/walki bez zmian (pasmo 1,50–1,90). Zbieracz zapisuje też kursy na dokładny wynik (`'w'`). W Laboratorium: obserwacja „Outsiderzy w pucharach” od 2026-12-04 (`centrum.outsiderzy_puchary`).
- **71**: 36 dodatkowych lig (`LIGI_DODATKOWE` w `core.py`, nazwy w `NAZWY_LIG` w `run_daily.py`) – lista meczów z darmowej listy The Odds API, kursy zawsze z darmowego Pinnacle (zero kredytów), wyniki z darmowych źródeł (`wynik_z_danych`). Pierwszego dnia: 13 meczów zamiast 2. Do tego bezpiecznik AI (`_PRZECIAZENIE` w `ai_raport.py`): przy przeciążeniu Google (503/brak odpowiedzi) dwa modele w jednym pytaniu → koniec pytania; dwa takie pytania z rzędu → 10 min przerwy; w GitHubie AI ma łącznie maks. 12 min na uruchomienie. Wcześniej przeciążone AI zawieszało całe liczenie.

## Wnioski z analizy danych (archiwum)
- Model LightGBM na samych kursach nie daje zysku.
- Reguła „Pinnacle-edge” (polski kurs poranny na 1X2/podwójną szansę ≥10% nad uczciwym Pinnacle): ROI **+14%** (90% przedział +4…+24%) na 1086 zakładach; przy ≥15%: +29% na 486. Najmocniej przy kursach 3,2–5.
- Rynki goli: brak przewagi.
- Outsiderzy po kursach 8–20 wygrywają 5,2% (kurs sugeruje 9,6%). Outsiderzy w pucharach (kursy 5–15): 12% vs 13,9%, ROI −21% (535 zakładów).

## Do zrobienia
1. Po kilku tygodniach: przeanalizować zebrane kursy na dokładny wynik (`'w'` w archiwum) – właściciel pytał, czy dokładny wynik nie da lepszych typów.
2. Sprawdzić obserwację „Outsiderzy w pucharach” (od 4.12.2026).
3. Obserwować, ile typów Value daje reguła z wersji 70 przy większej liczbie lig (pierwszy dzień: 0 na 13 meczów – w weekendy powinno być więcej).
4. Pilnować czasu liczenia (teraz ok. 25 min przy limicie 50).
