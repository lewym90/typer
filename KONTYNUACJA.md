# Typer – notatka do kontynuacji pracy (stan na 4.12.2026, wersja 89)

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
- Numer wersji: `WERSJA` w `typer/core.py` i `WERSJA_APLIKACJI` w `docs/index.html` – zawsze zmieniać oba naraz. Teraz: **86**.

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

- **72**: (1) karta typu bez ostrzeżeń AI i etykiet ryzyka – test na 427 rozliczonych typach dnia: z „ryzykiem” AI weszło 86%, ze „zgodą” 85%, bez AI 80% (z kursów 77%) – ostrzeżenia nie przewidywały porażek; zostaje jeden procent. (2) **Niespodzianki** (`typer/niespodzianki.py`, zakładka w Typach, `docs/data/niespodzianki.json`, dziennik `typy_niespodzianki.csv`, powiadomienie Telegram): cała oferta Fortuny i Superbetu z serwera (`archiwum/kursy/<dzień>_*.json.gz`, godziny w UTC) dopasowana do bieżącej oferty Pinnacle; typ = 1/X/2 przy kursie 4–15 i kursie PL ≥15% ponad uczciwy Pinnacle. Liczone w `kursy_pl.main` (co ok. 2 h). Archiwum 62 dni: 298 typów, weszło 23%, średni kurs ~7, ROI +42% na kursie porannym (90%: +15…+66%), obie połowy okresu na plusie; do meczu kursy spadają średnio o 14% (ROI na kursie przed meczem ~+19%) – grać od razu. Kurs 14–25 już nie zarabiał.

- **73**: Niespodzianki biorą świeżą ofertę Superbetu pobieraną w każdym liczeniu (ok. 1300 meczów piłki zamiast porannego pliku) – test 3.12: kurs PL porównany z późniejszym (zamknięcie) kursem Pinnacle zarabia najwięcej (4–15, ≥20%: +56% na 312), więc liczy się świeżość obu stron. Sprawdzone i odrzucone tego dnia: rynki goli (brak przewagi), sama różnica Fortuna vs Superbet bez Pinnacle (niestabilna), tenis/hokej/siatkówka/ręczna vs Pinnacle (za mało przypadków, bez stałego zysku), kursy tuż przed meczem vs zamknięcie Pinnacle (strata).

- **74**: Niespodzianki biorą też STS i Betclic z serwera (tylko mecze z listy Typera) + **kupon podwójny** (2 typy z największą przewagą; test: 1301 par z tego samego dnia, weszło 6,6%, średni kurs ~52, zysk +132%).
- **75**: rynki łączone w Niespodziankach – uczciwa cena z modelu dokładnych wyników (Poisson + Dixon-Coles) dopasowanego do Pinnacle (1, 2, powyżej 2,5); model dobrze skalibrowany na 196 tys. kursów. Reguły: „wynik & gole” kurs 4–8, przewaga ≥20% (74 typy, +53%, obie połowy +48%/+56%); „obie strzelą” 2,5–4, ≥20% (49 typów, +49%). Sprawdzone i odrzucone: handicapy i gole drużyny vs Pinnacle (brak zysku), w dużych ligach (football-data, 10 sezonów) miękki bukmacher vs Pinnacle przy kursach 8+ traci (−30%) – zysk z wysokich kursów jest tylko w egzotycznych ligach, w dużych ligach działa przedział 4–8.

- **76**: druga metoda – model LightGBM (`typer/model_niespodzianki.txt`, cechy: przewaga, log kursu, szansa Pinnacle, Superbet?, puchar, młodzież/kobiety, godzina, dzień tygodnia, strona) przewiduje, czy przewaga polskiego kursu utrzyma się do zamknięcia Pinnacle (cel bez szumu wyniku). Test na późniejszych 45% dni: AUC 0,73. Niespodzianki 1X2: przewaga ≥15% ALBO (≥10% i ocena ≥0,6) → 137 typów zamiast 109 przy tym samym zysku (+50%). Uwaga: w starym zbiorze `prep.py` kolumny `k`, `ruch`, `roznica_firm`, `roz_pin` liczone z kursu przed meczem (przyszłość) – nie używać jako cech. Value (wersja 76): wynik meczu 1/X/2 z przewagą 0–10% wchodzi, gdy ocena modelu ≥0,7 (test 1,3–5: 346 typów, weszło 45%, +24% ±13%; sama reguła ≥10%: 169 typów).

- **77**: błąd z 3.12 wieczór: typ „Al Nasr SC wygra i powyżej 2,5” @4,50 – w Superbecie było 2,62/2,75. Przyczyna: scalanie świeżej oferty z plikiem po 6 literach nazwy + godzinie pomieszało „Al Nasr SC” z „Al Nasr Salalah” (ta sama godzina). Naprawa: scalanie po pełnych nazwach + **każdy typ Superbetu sprawdzany na żywo w ofercie meczu tuż przed publikacją** (`sprawdz_na_zywo`, kurs i przewaga od nowa; bez kursu lub poniżej progu → wypada). Karta pokazuje „kurs sprawdzony na żywo o HH:MM” albo „kurs z odczytu o HH:MM – mógł się zmienić” (Fortuna). Sprawdzone i odrzucone: dokładny wynik i dokładna liczba goli (519 tys. kursów Superbetu, model z Pinnacle świetnie skalibrowany, ale polskie kursy prawie nigdy nie są powyżej uczciwych).

- **78**: 🏀 koszykówka – handicap z dogrywką vs Pinnacle (ta sama linia), przewaga ≥12% (`licz_kosz` w niespodzianki.py, `pinnacle.SPORT_PIN` + basketball). Test: 3698 meczów dopasowanych, ≥12%: 69 typów, weszło 55%, +22% (obie połowy +24%/+20%); ≥8%: 118, +10%; sumy punktów bez zysku. Rozliczenie z `rozliczone_inne`. Superbet sprawdzany na żywo.

- Od 3.12 wieczór: zapis kursów 1X2 Pinnacle przy każdym liczeniu Niespodzianek → `archiwum/pinnacle_ruch/<dzień>.json.gz` (materiał do metody „ruch Pinnacle w ciągu dnia”; test po kilku tygodniach). Pewne (427 typów dnia): trafność 83% w paśmie 76–80% szansy; żadna cecha (rynek, kurs PL vs uczciwy, AI) nie podnosi trafności istotnie – wyższa trafność = wyższa szansa = niższy kurs.

- **79**: typy nie znikają bez słowa – `dzisiejsze_wczesniejsze`: typy z dziennika na dziś (mecz jeszcze nie ruszył), których nie ma już na liście, pokazane w sekcji „Wcześniej dziś” z kursem teraz (Superbet – na żywo; Fortuna – z ostatniego pliku oferty), „graj od” i oceną „nadal warto / kurs spadł”. Kolumna `eid` w dzienniku (id zdarzenia Superbetu).

- **80**: (1) serwer: 4 dodatkowe szybkie odczyty piłki z Fortuny (11:30, 13:30, 18:30, 20:30; mecze w ciągu 12 h, do 10 min) → `archiwum/kursy/<dzień>_pilka<HHMM>.json.gz` (`kursy_vps.PILKA_GODZ`, `zbieracz.pilka_szybko`). (2) **Powiadomienia push z serwera**: `typer/push_serwer.py` (serwer sam doinstalowuje pywebpush, tworzy klucze VAPID w /opt/typer/push/, co 2 min czyta kolejkę `docs/data/powiadomienia.json` i wysyła nowe pozycje), trasy `/push/klucz`, `/push/zapisz`, `/push/test`, `/push/wypisz` w `serwer_ai.py`; aplikacja: `docs/sw.js` + Ustawienia → „Włącz powiadomienia”. Program dodaje powiadomienia przez `powiadomienia.dodaj_push(tytul, tresc, url, tag)` – na razie nowe Niespodzianki; co ma przychodzić – do ustalenia z właścicielem. Serwer pobiera nowy kod przy restarcie o 5:30 (start.sh + `_dociagnij`).

- **81**: 🔬 **Odkrywca** (`typer/odkrywca.py`, krok w typer.yml, raz dziennie): dopasowuje WSZYSTKIE rozliczone kursy PL (piłka: 1X2, DC, gole, handicapy, gole drużyn; tenis; hokej; ręczna; siatkówka; koszykówka handicap/suma) do porannego Pinnacle → `archiwum/przewagi/<dzień>.csv.gz`, skanuje sport × rynek × pasmo kursu × próg przewagi, kandydat = n≥80, zysk w obu połowach, dolna granica 90% (bootstrap) > 0 → `docs/data/odkrycia.json`, Laboratorium w aplikacji, Telegram + push przy nowym kandydacie. Pierwszy przebieg (62 dni, 408 tys. kursów): kandydaci tylko w piłce 1X2 (3,2–5 ≥20%: +84%; 1,6–2,2 ≥5%: +24%; 5–8 ≥20%: +60%; 2,2–3,2 ≥10%: +15%). Także sprawdzone 3.12: skaner składów (11 949 meczów) – osłabienia są w kursie, gra na rywala −9…−13%; niezależny model siły drużyn (Elo + celne strzały, 10 sezonów) – im mocniej model widzi niespodziankę, tym rzadziej ona wchodzi.

- **82**: filtr „druga firma przeczy” (Niespodzianki 1X2 i Value): gdy druga z pary Fortuna/Superbet ma ten sam wynik wyceniony < 5% ponad Pinnacle, typ odpada. Test na późniejszych dniach (model uczony na wcześniejszych): odrzucane typy 1,3–5: 26, weszło 19%, −41%; 4–15: 23, 13%, −30%. Po filtrze 1,3–5: 135 typów, weszło 46%, +48% (było 42%, +34%); 4–15: 126, weszło 25%, +30% (było 23%, +21%). Sprawdzone też: arbitraż Fortuna/Superbet – ok. 1 dziennie, mediana +2,3% przed podatkiem (za mało).

- **83**: dwa kupony podwójne z Niespodzianek (tylko 1X2, po filtrach): „większa szansa” (2 typy z najwyższą szansą Pinnacle; test na późniejszych dniach: 14 dni, weszły 4, średni kurs ~24) i „większy kurs” (największa przewaga; 2 z 14, kurs ~53). Wszystkie pary dnia: 590, weszło 47, +162%. OddsPortal z tej chmury pokazuje tylko bukmacherów USA (BetMGM, bet365.us) – historyczne kursy polskich firm trzeba by zbierać z polskiego IP (serwer).

- **84**: właściciel nie chce nic wybierać → w Niespodziankach na górze jeden **KUPON DNIA** (`kupon_szansa`: 2 typy 1X2 z najwyższą szansą Pinnacle, oba u TEGO SAMEGO bukmachera, żeby dało się je postawić na jednym kuponie; gdy jest tylko jeden typ – pojedynczy). Nowy kupon dnia → Telegram + push. Drugi kupon („większy kurs”) usunięty z widoku.

- **85**: Niespodzianki i Value bez remisów (X) i bez meczów młodzieżowych/kobiecych/rezerw. Archiwum (typy po filtrach z v82): remis n=35, −25%; młodzież/kobiety n=95, −14% (test −6%). Po wykluczeniu: uczenie 29%→32% trafień, +18%→+34%; test 36%→37%, +41%→+53%; kurs 4–15 w teście: 104 typy, weszło 30%, +66%.

- **86**: nocne zbieranie HISTORII kursów z OddsPortal z polskiego IP (serwer): `typer/oddsportal_vps.py` (pobierany przy każdym kroku), `kursy_vps._oddsportal_cron` (wersja 87: 0:15–6:30, kroki po 40 min jeden za drugim, nice 19 – najniższy priorytet procesora; najpierw sezon 2024/25 wszystkich 20 lig, potem starsze; osobne środowisko /opt/typer/op z OddsHarvester, nie rusza /opt/typer/pw). Najpierw rozpoznanie: które firmy widać z Polski → `surowe/oddsportal/rozpoznanie.json`; jeśli ≥3 firmy – zbiera 20 lig × 3 sezony (egzotyczne, gdzie Niespodzianki znajdują błędy + kontrolne) → `docs/data/archiwum/oddsportal/<liga>_<sezon>.json.gz` (kursy 1X2 każdej firmy + wynik). Stan i błędy: `surowe/oddsportal/stan.json`. Cel: sprawdzić reguły Niespodzianek na latach danych zamiast 62 dni. Z chmury (USA) OddsPortal pokazuje tylko BetMGM/bet365.us.

- **88**: porządki w wyglądzie: bez pustego pasa u góry (`:root{padding:0}`), dolny pasek przyklejony (`min-height:100dvh`, `nav{bottom:0}`), krótka stopka; Niespodzianki: krótki wstęp → Kupon dnia (`kuponDnia()`, wspólny z zakładką Kupon) → typy (piłka + koszykówka razem) → Wcześniej dziś → Wyniki (historia zwinięta); zakładka Kupon: Kupon dnia na górze, pod nim kupon użytkownika; pulpit: krótkie tytuły (Pewne / Value / Kupon dnia → Niespodzianki), „Piłka”; skrócone opisy Value; kwoty bez łamania wiersza. Właściciel chce: schludnie, mało tekstu, nic zbędnego.
- **89**: Niespodzianki tylko kursy **3,2–5** (było 4–15) – Odkrywca: 3,2–5 ≥15% weszło 41%, +69%, obie połowy na plus; 8–15 weszło 13%, niestabilne (pierwsza połowa na minusie), 5–8 pierwsza połowa −9%. Pierwsze 2 typy 4–15 (kursy 15 i 4,95) przegrały. Nagłówek z pełnym tłem (treść nie prześwituje przy przewijaniu); „Wcześniej dziś” pokazuje zapisany kurs, gdy brak świeżego. OddsPortal: noc 3/4.12 nic nie zebrała – rozpoznanie dało 0 meczów (z chmury ta sama komenda działa: 50 meczów) i blokowało dalsze kroki. Teraz: do 8 prób rozpoznania, pełny log, diagnoza strony z serwera (`surowe/oddsportal/diagnoza.json` + `diagnoza.png`), w dzień krótki test co 90 min (7–23) aż przejdzie; zbieranie lig nadal tylko nocą.
## Wnioski z analizy danych (archiwum)
- Model LightGBM na samych kursach nie daje zysku.
- Reguła „Pinnacle-edge” (polski kurs poranny na 1X2/podwójną szansę ≥10% nad uczciwym Pinnacle): ROI **+14%** (90% przedział +4…+24%) na 1086 zakładach; przy ≥15%: +29% na 486. Najmocniej przy kursach 3,2–5.
- Rynki goli: brak przewagi.
- Outsiderzy po kursach 8–20 wygrywają 5,2% (kurs sugeruje 9,6%). Outsiderzy w pucharach (kursy 5–15): 12% vs 13,9%, ROI −21% (535 zakładów).

- **Duży test 3.12.2026 (wersja 72)** – football-data.co.uk: 20 lig × 10 sezonów (73 tys. meczów, Pinnacle otwarcie/zamknięcie, najlepszy kurs), uczenie 2015–2022, test 2022–2026; OddsPortal (lista wyników, szybki skrypt Playwright – GitHub Actions jest tam blokowany): 17 pucharów krajowych + LM/LE/LK × 16 sezonów (5,3 tys. meczów). Wynik: forma, zmęczenie faworyta, końcówka sezonu, ruch kursu, gospodarz-outsider w pucharze, model LightGBM poprawiający rynek – **żadne nie zarabia w teście** (wiele wyglądało świetnie w uczeniu i padało w teście, np. „szansa outsidera rośnie” +13% → −24%). Outsiderzy 8–15 po kursach Pinnacle: −25%; w pucharach Europy −59%. Trop „gospodarz-outsider w pucharze +18%” z 2 miesięcy archiwum nie potwierdził się na 16 sezonach (−4…−17%). Jedyne stałe źródło zysku: błędy wyceny polskich bukmacherów względem Pinnacle (Value i Niespodzianki).

## Do zrobienia
1. Po kilku tygodniach: przeanalizować zebrane kursy na dokładny wynik (`'w'` w archiwum) – właściciel pytał, czy dokładny wynik nie da lepszych typów.
2. Sprawdzić obserwację „Outsiderzy w pucharach” (od 4.12.2026).
3. Obserwować, ile typów Value daje reguła z wersji 70 przy większej liczbie lig (pierwszy dzień: 0 na 13 meczów – w weekendy powinno być więcej).
4. Pilnować czasu liczenia (teraz ok. 25 min przy limicie 50).
5. Sprawdzić `surowe/oddsportal/rozpoznanie.json` i zebraną historię (`archiwum/oddsportal/`) – test reguł Niespodzianek (polska firma vs Pinnacle/średnia rynku) na latach danych.
6. Niespodzianki: po ok. 100 rozliczonych typach porównać wynik z testem (+42% rano / +19% przed meczem); rozważyć dopasowanie kursów STS/Betclic z serwera i częstsze odczyty całej oferty (świeższe kursy = mniej typów, które już zniknęły).
