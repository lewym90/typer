#!/usr/bin/env bash
# Polecenie `goniec` na serwerze (instalowane jako /usr/local/bin/goniec). Rozmawia z usługą przez port administracyjny 127.0.0.1.
set -euo pipefail
[ -f /etc/goniec.env ] && . /etc/goniec.env
PORT_ADMIN="${GONIEC_PORT_ADMIN:-18931}"
KLUCZ_PLIK="${GONIEC_DANE:-/var/lib/goniec}/admin.key"
if [ ! -r "$KLUCZ_PLIK" ]; then echo "Uruchom jako root: sudo goniec ..."; exit 1; fi
KLUCZ=$(cat "$KLUCZ_PLIK")

wywolaj() {  # wywolaj polecenie '{"json":1}'
  local dane="${2:-}"; [ -n "$dane" ] || dane='{}'
  curl -sS -m 90 -X POST -H "x-admin: $KLUCZ" -H 'content-type: application/json' \
    --data "$dane" "http://127.0.0.1:${PORT_ADMIN}/$1" | python3 -c '
import json,sys
d=json.load(sys.stdin)
if d.get("ok") is False: print("BŁĄD:", d.get("blad")); sys.exit(1)
print(json.dumps(d, ensure_ascii=False, indent=1))'
}
js() { python3 -c 'import json,sys; a=sys.argv[1:]; print(json.dumps(dict(zip(a[::2], a[1::2]))))' "$@"; }

case "${1:-pomoc}" in
  stan)         wywolaj stan ;;
  paruj)        echo "Łączę z WhatsAppem numeru bota ${2:-?}..."; wywolaj paruj "$(js numer "${2:-}")"
                echo; echo "Na telefonie z WhatsAppem BOTA: Ustawienia → Połączone urządzenia → Połącz urządzenie →"
                echo "„Połącz przy użyciu numeru telefonu” i wpisz powyższy kod (ważny ok. 2 minuty)." ;;
  wlasciciel)   wywolaj wlasciciel "$(js numer "${2:-}")" ;;
  kanal)        wywolaj kanal "$(js id "${2:-}" nazwa "${3:-${2:-}}")"
                echo; echo "Zapisz klucz – pokazuję go tylko raz. W aplikacji ustaw GONIEC_URL i GONIEC_KLUCZ (patrz README)." ;;
  klucz)        wywolaj klucz "$(js id "${2:-}")"; echo; echo "Stary klucz przestał działać." ;;
  usun-kanal)   wywolaj usun_kanal "$(js id "${2:-}")" ;;
  dodaj)        wywolaj osoba "$(js id "${2:-}" numer "${3:-}" akcja dodaj)" ;;
  usun)         wywolaj osoba "$(js id "${2:-}" numer "${3:-}" akcja usun)" ;;
  zaproszenie)  wywolaj zaproszenie "$(js id "${2:-}")" ;;
  webhook)      wywolaj webhook "$(js id "${2:-}" adres "${3:-}")" ;;
  test)         wywolaj test "$(js id "${2:-}" tekst "${3:-}")" ;;
  wyloguj)      wywolaj wyloguj ;;
  dziennik)     journalctl -u goniec -n "${2:-80}" --no-pager ;;
  aktualizuj)   curl -fsSL "${GONIEC_ZRODLO:-https://raw.githubusercontent.com/lewym90/typer/main/goniec}/serwer/install.sh" | bash ;;
  *) cat <<'POMOC'
Goniec – bot WhatsApp. Polecenia (jako root):
  goniec stan                          czy połączony, kanały, kolejka
  goniec paruj 48XXXXXXXXX             połącz numer BOTA (kod do wpisania w WhatsAppie bota)
  goniec wlasciciel 48XXXXXXXXX        TWÓJ numer – dostajesz wszystkie grupy i jesteś w nich administratorem
  goniec kanal typer "Typer"           nowy kanał (= osobna grupa); pokazuje klucz dla aplikacji
  goniec klucz typer                   nowy klucz kanału (stary przestaje działać)
  goniec test typer "tekst"            wiadomość próbna
  goniec dodaj typer 48XXXXXXXXX       dodaj osobę do grupy kanału (usun – usuń)
  goniec zaproszenie typer             link zaproszenia do grupy (gdy dodanie się nie uda)
  goniec webhook typer https://...     wiadomości z grupy → aplikacja (pusty adres = wyłącz)
  goniec usun-kanal typer              usuń kanał (grupa w WhatsAppie zostaje)
  goniec dziennik [N]                  ostatnie wpisy dziennika usługi
  goniec aktualizuj                    pobierz i zainstaluj nową wersję
  goniec wyloguj                       odłącz numer bota
POMOC
  ;;
esac
