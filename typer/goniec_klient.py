"""Goniec – wysyłka powiadomienia na WhatsApp z dowolnej aplikacji (skopiuj ten plik do aplikacji).

Potrzebne zmienne środowiskowe (w GitHub: Settings → Secrets → Actions):
  GONIEC_URL    https://188-68-247-201.sslip.io/goniec-api
  GONIEC_KLUCZ  klucz kanału z `sudo goniec kanal <id> "<Nazwa>"` (każda aplikacja ma swój kanał i klucz)

Użycie:
  from goniec import wyslij
  wyslij('Typy na dziś: ...')            # True = wysłane albo czeka w kolejce Gońca

Formatowanie WhatsApp: *pogrubienie*, _kursywa_, ~przekreślenie~. Maks. 4000 znaków, 30 wiadomości na minutę na kanał.
Bez zmiennych nic się nie dzieje (zwraca False) – aplikacja działa dalej.
"""
import os, json, urllib.request


def wyslij(tekst, url=None, klucz=None, timeout=20):
    url = (url or os.environ.get('GONIEC_URL') or '').rstrip('/')
    klucz = klucz or os.environ.get('GONIEC_KLUCZ')
    if not url or not klucz or not str(tekst).strip(): return False
    req = urllib.request.Request(f'{url}/wyslij', data=json.dumps({'tekst': str(tekst)[:4000]}).encode(), method='POST',
                                 headers={'content-type': 'application/json', 'authorization': f'Bearer {klucz}'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return bool(json.loads(r.read() or b'{}').get('ok'))
    except Exception:
        return False


if __name__ == '__main__':
    import sys
    print(wyslij(' '.join(sys.argv[1:]) or 'Test Gońca'))
