# Goniec – jak dodać powiadomienia WhatsApp w innej aplikacji

Dla Claude w czacie innej aplikacji właściciela: Goniec to gotowa usługa na serwerze właściciela. **Nie instaluj niczego
na serwerze i nie ruszaj Gońca** – aplikacja tylko wysyła do niego wiadomości przez HTTP.

## 1. Kanał (robi właściciel na serwerze)
```bash
sudo goniec kanal <id> "<Nazwa grupy>"     # id: małe litery/cyfry/-/_, np. smart-home
```
Wynik to **klucz** (`gon_…`), pokazywany raz. Każda aplikacja = osobny kanał = osobna grupa WhatsApp. Nie używaj klucza
innej aplikacji. Właściciel może dodać do grupy inne osoby (`sudo goniec dodaj <id> 48NUMER` albo w WhatsAppie).

## 2. Sekrety aplikacji
- `GONIEC_URL` = `https://188-68-247-201.sslip.io/goniec-api`
- `GONIEC_KLUCZ` = klucz kanału

GitHub Actions: Settings → Secrets and variables → Actions; w workflow przekaż je w `env:` kroku, który wysyła.
Serwer (inna usługa na tym samym serwerze): może też wołać `http://127.0.0.1:<GONIEC_PORT>` (port w `/etc/goniec.env`).
Klucza nigdy nie wpisuj do kodu ani repozytorium.

## 3. Wysyłka
```
POST {GONIEC_URL}/wyslij
Authorization: Bearer {GONIEC_KLUCZ}
Content-Type: application/json

{"tekst": "Treść wiadomości"}
```
Odpowiedź: `{"ok": true}` (wysłane) albo `{"ok": true, "kolejka": true}` (bot chwilowo offline – wyjdzie później).
Błędy: 401 zły klucz, 400 pusty tekst, 429 ponad 30 wiadomości na minutę na kanał. Maks. 4000 znaków.
Formatowanie WhatsApp: `*pogrubienie*`, `_kursywa_`, `~przekreślenie~`, listy jako `• `.

- Python: skopiuj `goniec/klient/goniec.py` → `from goniec import wyslij; wyslij('…')`.
- curl: `curl -s -X POST "$GONIEC_URL/wyslij" -H "Authorization: Bearer $GONIEC_KLUCZ" -H 'content-type: application/json' -d '{"tekst":"Cześć"}'`
- JS: `await fetch(process.env.GONIEC_URL + '/wyslij', {method:'POST', headers:{authorization:'Bearer '+process.env.GONIEC_KLUCZ,'content-type':'application/json'}, body: JSON.stringify({tekst})})`
- Zdrowie (bez klucza): `GET {GONIEC_URL}/zdrowie` → `{"ok":true,"polaczony":true}`.

## 4. Dobre zwyczaje
- Wysyłaj tylko to, co właściciel chce dostawać; to samo zdarzenie **najwyżej raz** (zapisuj w aplikacji, co już wysłano).
- Brak sekretów albo błąd wysyłki nie może psuć aplikacji – traktuj powiadomienie jako dodatek.
- Krótko i po polsku; najważniejsze w pierwszej linii.

## 5. Rozmowa z botem (opcjonalnie, pod przyszłe aplikacje)
`sudo goniec webhook <id> https://adres-aplikacji/goniec` – każda wiadomość, którą ktoś napisze w grupie kanału,
idzie do aplikacji:
```
POST https://adres-aplikacji/goniec
X-Goniec-Podpis: hex(HMAC-SHA256(sekret, ciało))      # sekret pokazuje polecenie webhook
{"kanal":"<id>","od":"48600100200","tekst":"co dziś mam w planach?","czas":"…"}
```
Jeśli aplikacja odpowie JSON-em `{"odpowiedz": "…"}`, Goniec wyśle tę odpowiedź do grupy. Sprawdzaj podpis i numer `od`.
