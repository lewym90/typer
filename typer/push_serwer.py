"""Wersja 80 – powiadomienia push z serwera (Web Push, działa w aplikacji zainstalowanej na ekranie głównym iPhone'a i Androida).

Bez wpisywania czegokolwiek na serwerze:
- przy starcie serwer sam doinstalowuje bibliotekę pywebpush (do swojego venv) i raz tworzy klucze VAPID (/opt/typer/push/),
- aplikacja: Ustawienia → „Włącz powiadomienia” → telefon pyta o zgodę → subskrypcja trafia na serwer (POST /push/zapisz),
- co 2 min serwer czyta kolejkę docs/data/powiadomienia.json z repozytorium (zapisuje ją program na GitHubie)
  i wysyła każde nowe powiadomienie raz do wszystkich telefonów. Co ma przychodzić – decyduje program (powiadomienia.dodaj_push).
"""
import os, sys, json, time, threading, subprocess, base64, urllib.request

KAT = '/opt/typer/push'
SUBS = os.path.join(KAT, 'subskrypcje.json')
WYSLANE = os.path.join(KAT, 'wyslane.json')
KLUCZ_PRYW = os.path.join(KAT, 'vapid_private.pem')
KLUCZ_PUB = os.path.join(KAT, 'vapid_public.txt')
KOLEJKA = 'https://raw.githubusercontent.com/lewym90/typer/main/docs/data/powiadomienia.json'
KONTAKT = 'mailto:typer@example.com'
STAN = dict(gotowe=False, blad=None, wyslane=0, subskrypcji=0)
_lock = threading.Lock()


def _laduj(p, d):
    try: return json.load(open(p, encoding='utf-8'))
    except Exception: return d


def _zapisz(p, obj):
    os.makedirs(KAT, exist_ok=True); tmp = p + '.tmp'
    json.dump(obj, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False); os.replace(tmp, p)


def przygotuj():
    """Biblioteka + klucze. Wywoływane raz przy starcie serwera (w tle)."""
    try:
        try: import pywebpush  # noqa
        except ImportError:
            subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'pywebpush'], check=True, timeout=600)
        from py_vapid import Vapid01
        from cryptography.hazmat.primitives import serialization
        os.makedirs(KAT, exist_ok=True)
        if not os.path.exists(KLUCZ_PRYW):
            v = Vapid01(); v.generate_keys(); v.save_key(KLUCZ_PRYW)
        v = Vapid01.from_file(KLUCZ_PRYW)
        raw = v.public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        open(KLUCZ_PUB, 'w').write(base64.urlsafe_b64encode(raw).decode().rstrip('='))
        STAN.update(gotowe=True, blad=None, subskrypcji=len(_laduj(SUBS, {})))
    except Exception as e:
        STAN.update(gotowe=False, blad=f'{type(e).__name__}: {e}'[:200]); print('push – przygotowanie:', STAN['blad'], flush=True)


def klucz():
    try: return open(KLUCZ_PUB).read().strip()
    except Exception: return None


def zapisz_subskrypcje(z):
    sub = (z or {}).get('subskrypcja') or {}
    if not sub.get('endpoint') or not (sub.get('keys') or {}).get('p256dh'): return False
    with _lock:
        s = _laduj(SUBS, {}); s[sub['endpoint']] = dict(sub=sub, od=time.strftime('%Y-%m-%d %H:%M'), urz=str(z.get('urzadzenie') or '')[:80])
        _zapisz(SUBS, s); STAN['subskrypcji'] = len(s)
    return True


def usun_subskrypcje(endpoint):
    with _lock:
        s = _laduj(SUBS, {}); s.pop(endpoint, None); _zapisz(SUBS, s); STAN['subskrypcji'] = len(s)


def wyslij(dane, tylko=None):
    """dane = {tytul, tresc, url, tag}; tylko = endpoint (powiadomienie próbne). Zwraca liczbę doręczonych."""
    if not STAN['gotowe']: return 0
    from pywebpush import webpush, WebPushException
    s = _laduj(SUBS, {}); ok = 0
    for ep, v in list(s.items()):
        if tylko and ep != tylko: continue
        try:
            webpush(subscription_info=v['sub'], data=json.dumps(dane, ensure_ascii=False), vapid_private_key=KLUCZ_PRYW,
                    vapid_claims={'sub': KONTAKT}, ttl=6 * 3600)
            ok += 1
        except WebPushException as e:
            kod = getattr(getattr(e, 'response', None), 'status_code', None)
            if kod in (404, 410): usun_subskrypcje(ep)          # telefon wypisał się / aplikacja usunięta
            else: print('push – błąd:', kod, str(e)[:150], flush=True)
        except Exception as e: print('push – błąd:', str(e)[:150], flush=True)
    STAN['wyslane'] += ok
    return ok


def _petla():
    pierwszy = not os.path.exists(WYSLANE)
    while True:
        try:
            if STAN['gotowe']:
                with urllib.request.urlopen(f'{KOLEJKA}?t={int(time.time())}', timeout=20) as r: q = json.loads(r.read() or b'[]')
                byly = set(_laduj(WYSLANE, []))
                nowe = [x for x in q if isinstance(x, dict) and x.get('id') and x['id'] not in byly]
                if nowe and not pierwszy:
                    for x in nowe[-10:]: wyslij(dict(tytul=x.get('tytul') or 'Typer', tresc=x.get('tresc') or '', url=x.get('url') or './', tag=x.get('tag')))
                if nowe or pierwszy:
                    _zapisz(WYSLANE, (list(byly) + [x['id'] for x in nowe])[-1000:]); pierwszy = False
        except Exception as e: print('push – kolejka:', str(e)[:150], flush=True)
        time.sleep(120)


def start():
    def _w():
        przygotuj(); _petla()
    threading.Thread(target=_w, daemon=True).start()
