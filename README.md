# ⚽🎾🥊 Typer – aplikacja z typami (piłka, tenis, MMA, boks)

Program codziennie rano sam liczy typy (Value w Betclic, 5 najpewniejszych, dziennik),
a aplikacja na telefonie pokazuje wyniki i pozwala przeanalizować dowolny mecz.

## Instalacja (z telefonu)
Aplikacja to pliki w tym repozytorium; `.github/workflows/typer.yml` tylko ją uruchamia.
1. Sekret `ODDS_API_KEY` (Settings → Secrets and variables → Actions). Opcjonalnie: `BSD_API_KEY` (sports.bzzoiro.com – nieobecni zawodnicy i składy, za darmo), `BIGBALLS_KEY` (bigballsdata.com – kontuzje w 5 ligach i MLS), `GEMINI_API_KEY` (aistudio.google.com – raport przedmeczowy po polsku pisany przez AI). `API_FOOTBALL_KEY` działa tylko w planie płatnym – wtedy dodaj zmienną `API_FOOTBALL_PRO=1`.
2. Settings → Pages → Source: **GitHub Actions**.
3. Add file → Create new file → `.github/workflows/typer.yml` → wklej zawartość → Commit.
4. Po ok. 10 minutach aplikacja działa pod adresem `https://TWÓJ-LOGIN.github.io/typer/`.

Typy liczą się same codziennie ok. 7:10 (wiadomość na Telegram ok. 8:00; doba: mecze zaczynające się od 8:00 do 6:00), a co 30 minut program sprawdza składy i kursy przed meczami.
Opcjonalnie sekret `TELEGRAM_TOKEN` (bot z @BotFather) – powiadomienia; wyślij botowi /start.

Typy liczą się same codziennie ok. 7:10. Ręcznie: Actions → Typer → Run workflow.
Aktualizacja programu = zapis zmian w repozytorium (od wersji 64 `typer.yml` nie zawiera już kopii plików).

## Wszystkie dyscypliny (od wersji 6)
Zakładki Value i Pewne wybierają najlepsze typy ze wszystkich sportów (`typer/wspolne.py`, `docs/data/glowne.json`). Zakładka 🏟️ Sporty: każda dyscyplina ma Pewne, Value, Analizę i Dziennik.

## Tenis i walki (od wersji 5)
Zakładka „🎾 Tenis·MMA”: typy z kursów Pinnacle/Betfair (mecze bez nich są pomijane), osobne listy Pewne, Value, dziennik (`docs/data/typy_inne.csv`, `inne.json`). Maks. 16 kredytów Odds API dziennie, po piłce.
- `typer/sporty.py` – pobieranie, typy, dziennik, Telegram, na żywo
- `typer/tenis.py`, `typer/walki.py` – modele (sety w tenisie; kalibracja i sposób zwycięstwa w MMA)

## Pliki
- `typer/core.py` – model, pobieranie danych, kursy, dziennik
- `typer/run_daily.py` – codzienne uruchomienie, zapis do `docs/data/`
- `docs/index.html` – aplikacja
- `docs/grafika/` – grafiki aplikacji (zwykłe pliki w repo)
- `typer/centrum.py` – przejrzystość, historia prognoz i kursów, alerty, raport dzienny
- `.github/workflows/typer.yml` – harmonogram

## Plan płatny The Odds API (opcjonalnie)
Settings → Secrets and variables → Actions → zakładka Variables → „New repository variable”:
`PLATNY_PLAN` = `1`. Włącza pomiar CLV w dzienniku.

⚠ Repozytorium jest publiczne: każdy z linkiem zobaczy aplikację i kod (ale **nie** Twój klucz API).
Tylko dla osób pełnoletnich. Program liczy prawdopodobieństwa – nie daje pewnych typów.


## Powiadomienia na żywo
Gdy zbliża się mecz z zakładek Pewne lub Value, program sam uruchamia zadanie „Na żywo” (Actions): co minutę sprawdza wyniki w ESPN i wysyła na Telegram start, gole, gole anulowane i koniec, a po ostatnim meczu podsumowanie dnia. Dzwonek 🔔 w zakładce Na żywo dodaje inne mecze (przez bota Telegram – dotknij Start).

> **Kontynuujesz pracę?** Zacznij od pliku [KONTYNUACJA.md](KONTYNUACJA.md) – stan projektu, decyzje i lista rzeczy do zrobienia.
