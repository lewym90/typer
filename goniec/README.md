# Goniec – bot WhatsApp

Twój własny bot WhatsApp na serwerze (obok Łącznika i innych aplikacji). Każda aplikacja ma **swój kanał = osobną grupę
w WhatsAppie** (Ty + bot). Aplikacje wysyłają do Gońca powiadomienia, a on wrzuca je do właściwej grupy. Do każdej grupy
możesz dodać inne osoby – wtedy też dostają powiadomienia.

> Tymczasowo Goniec mieszka w repozytorium Typera (folder `goniec/`), bo z czatu nie dało się założyć nowego repozytorium.
> Po przeniesieniu do własnego repozytorium wystarczy zmienić adres w `install.sh` i `goniec.sh` (zmienna `GONIEC_ZRODLO`).

## Jak to działa
- Numer **bota** (Twój drugi numer) jest połączony z serwerem jak WhatsApp na komputerze („Połączone urządzenia”).
- Telefon z WhatsAppem bota musi połączyć się z internetem **co najmniej raz na 14 dni** (inaczej WhatsApp odłączy serwer).
- Gdy serwer chwilowo nie ma połączenia, wiadomości czekają w kolejce (do 48 h) i wychodzą później.
- To nieoficjalny sposób łączenia z WhatsAppem – dlatego bot ma osobny numer, nie Twój.

## Instalacja (raz, na serwerze, jako root)
```bash
curl -fsSL https://raw.githubusercontent.com/lewym90/typer/main/goniec/serwer/install.sh | sudo bash
sudo goniec paruj 48NUMER_BOTA        # pokaże kod; na telefonie BOTA: Ustawienia → Połączone urządzenia →
                                      # Połącz urządzenie → „Połącz przy użyciu numeru telefonu” → wpisz kod
sudo goniec wlasciciel 48TWOJ_NUMER   # Ty – trafisz do każdej grupy jako administrator
sudo goniec kanal typer "Typer"       # kanał dla Typera – zapisz klucz (pokazuje się tylko raz)
sudo goniec test typer                # w WhatsAppie pojawi się grupa „Typer” z wiadomością próbną
```
Instalator dotyka tylko swoich rzeczy (`/opt/goniec`, `/var/lib/goniec`, usługa `goniec`, polecenie `goniec`, trasa
Caddy `goniec.caddy`). Nie zmienia Caddyfile ani plików innych aplikacji; nową trasę Caddy dodaje tylko, gdy przejdzie
sprawdzenie konfiguracji. Porty wybiera wolne (od 18930) i zapisuje w `/etc/goniec.env`.

Aktualizacja: `sudo goniec aktualizuj`.

## Polecenia na serwerze
| Polecenie | Co robi |
|---|---|
| `goniec stan` | połączenie, kanały, ile wiadomości wysłano, kolejka |
| `goniec kanal <id> "<Nazwa>"` | nowy kanał (np. `smart-home "Smart Home"`), pokazuje klucz |
| `goniec klucz <id>` | nowy klucz kanału (stary przestaje działać) |
| `goniec test <id> "tekst"` | wiadomość próbna |
| `goniec dodaj <id> 48NUMER` / `goniec usun <id> 48NUMER` | dodaj / usuń osobę z grupy kanału |
| `goniec zaproszenie <id>` | link zaproszenia do grupy (gdy ktoś ma blokadę dodawania do grup) |
| `goniec webhook <id> https://…` | wiadomości pisane w grupie trafiają do aplikacji (pod przyszłe rozmowy z botem) |
| `goniec usun-kanal <id>` | usuwa kanał (grupę w telefonie usuwasz sam) |
| `goniec dziennik` | ostatnie wpisy dziennika usługi |
| `goniec wyloguj` | odłącza numer bota |

Osoby możesz też dodawać **prosto w WhatsAppie** – jesteś administratorem każdej grupy.

## Podłączenie aplikacji (np. w czacie innej aplikacji)
Instrukcja dla Claude i dla Ciebie: [INTEGRACJA.md](INTEGRACJA.md). W skrócie: `sudo goniec kanal <id> "<Nazwa>"`,
w aplikacji dwa sekrety `GONIEC_URL` i `GONIEC_KLUCZ`, wysyłka jednym zapytaniem (gotowy plik `klient/goniec.py`).

## Testy
`cd goniec/serwer && npm ci && node --test ../test/goniec.test.mjs` (bez prawdziwego WhatsAppa).
