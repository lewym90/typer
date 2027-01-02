"""Wersja 115 – powiadomienia na WhatsApp przez darmowy CallMeBot (https://www.callmebot.com/blog/free-api-whatsapp-messages/).

Sekrety w GitHub (Settings → Secrets → Actions): WHATSAPP_TELEFON (np. +48600100200) i WHATSAPP_KLUCZ (apikey od CallMeBot).
Bez sekretów nic się nie wysyła. Wiadomości: rano typy dnia (Kupon dnia, Najpewniejsze, Wyższe kursy, Niespodzianki),
wieczorem wynik dnia. Każda najwyżej raz dziennie (znaczniki w docs/data/typy_dnia.json → 'whatsapp').
"""
import os, urllib.parse


def _wa(): return bool(os.environ.get('WHATSAPP_TELEFON') and os.environ.get('WHATSAPP_KLUCZ'))
def _gon(): return bool(os.environ.get('GONIEC_URL') and os.environ.get('GONIEC_KLUCZ'))
def _ga(): return bool(os.environ.get('WHATSAPP_TELEFON') and os.environ.get('GREENAPI_ID') and os.environ.get('GREENAPI_TOKEN'))
def _tg(): return bool(os.environ.get('TELEGRAM_TOKEN'))


def wlaczone():
    return _gon() or _wa() or _tg() or _ga()


def wyslij(tekst):
    """Wysyła na WhatsApp (CallMeBot) i/lub Telegram – tam, gdzie są ustawione sekrety. True, gdy doszło choć jednym kanałem."""
    ok = False
    if _gon():                       # wersja 116: własny bot WhatsApp na serwerze (goniec/), grupa „Typer”
        try:
            import goniec_klient as G      # kopia goniec/klient/goniec.py – Typer nie zależy od folderu bota
            ok = G.wyslij(tekst) or ok
        except Exception: pass
    if _tg():
        try:
            import powiadomienia as P
            ok = P.wyslij(tekst.replace('*', '')) or ok
        except Exception: pass
    if _wa(): ok = _wyslij_wa(tekst) or ok
    if _ga(): ok = _wyslij_ga(tekst) or ok
    return ok


def _wyslij_ga(tekst):
    """Wersja 116: Green-API (darmowy plan Developer: wysyłka do maks. 3 czatów). Konto-nadawca = numer zalogowany kodem QR
    w konsoli Green-API (najlepiej osobny numer – wtedy wiadomości przychodzą na telefon właściciela jak od zwykłego kontaktu).
    Sekrety: GREENAPI_ID (idInstance), GREENAPI_TOKEN (apiTokenInstance), opcjonalnie GREENAPI_URL (apiUrl z konsoli),
    WHATSAPP_TELEFON – numer odbiorcy."""
    import requests, re
    try:
        url = (os.environ.get('GREENAPI_URL') or 'https://api.green-api.com').rstrip('/')
        nr = re.sub(r'\D', '', os.environ['WHATSAPP_TELEFON'])
        r = requests.post(f"{url}/waInstance{os.environ['GREENAPI_ID']}/sendMessage/{os.environ['GREENAPI_TOKEN']}", timeout=30,
                          json=dict(chatId=f'{nr}@c.us', message=tekst[:4000]))
        return r.status_code == 200 and bool((r.json() or {}).get('idMessage'))
    except Exception:
        return False


def _wyslij_wa(tekst):
    import requests
    try:
        r = requests.get('https://api.callmebot.com/whatsapp.php', timeout=30,
                         params=dict(phone=os.environ['WHATSAPP_TELEFON'], text=tekst[:3500], apikey=os.environ['WHATSAPP_KLUCZ']))
        return r.status_code == 200 and 'error' not in r.text.lower()[:300]
    except Exception:
        return False


def _p(x): return f"{round(x * 100)}%"
def _k(x): return f"{x:.2f}".replace('.', ',')


def wiadomosc_rano(dzien, kupon, najp, wyzsze, niesp, kupon2=None):
    try:
        import datetime as _dt, zoneinfo as _zi
        godz = _dt.datetime.now(_zi.ZoneInfo('Europe/Warsaw')).strftime('%H:%M')
    except Exception: godz = None
    L = [f"*TYPER – typy na {dzien[8:10]}.{dzien[5:7]}*", "Każdy typ sprawdzony dwa razy przed wysłaniem. Typy nie zmieniają się do rozpoczęcia meczu."
         + (f" Kursy odczytane o {godz} – później mogą być inne, aktualne są w aplikacji." if godz else ""), ""]
    for nk, kupon in (('Kupon dnia', kupon), ('Większy kupon', kupon2)):
        if not kupon: continue
        L.append(f"*{nk}* – kurs {_k(kupon['kurs'])}, szansa {_p(kupon['szansa'])} ({kupon.get('buk') or ''})" + (f", 100 zł → {kupon['na_reke']} zł po podatku" if kupon.get('na_reke') else ''))
        L += [f"• {y['godz']} {y['h']} – {y['a']}: {y['opis']} @ {_k(y['kurs'])}" for y in kupon['typy']]
        L.append("")
    for nazwa, lista, n in (('Niespodzianki – wchodzi ok. co trzecia', niesp, 6), ('Wyższe kursy', wyzsze, 10), ('Najpewniejsze', najp, 8)):
        if not lista: continue
        L.append(f"*{nazwa}*")
        L += [f"• {y['godz']} {y['h']} – {y['a']}: {y['opis']} @ {_k(y['kurs'])} ({y.get('buk') or ''}) – {_p(y['szansa'])}"
              + (f", graj od {_k(y['min_kurs'])}" if y.get('rodzaj') in ('okazja', 'przewaga', 'nauka', 'skaner', 'staty') and y.get('min_kurs') else '') for y in lista[:n]]
        L.append("")
    return '\n'.join(L).strip()


def wiadomosc_wieczor(dzien, najp, wyzsze, niesp, kupon=None, kupon2=None):
    L = [f"*TYPER – wyniki {dzien[8:10]}.{dzien[5:7]}*"]
    razem = 0.0
    try:      # wersja 122/126: wyniki kuponów
        for nk, kupon in (('Kupon dnia', kupon), ('Większy kupon', kupon2)):
            if not (kupon and kupon.get('typy')): continue
            st = [y.get('trafiony') for y in kupon['typy']]; kurs = f"{kupon['kurs']:.2f}".replace('.', ',')
            if kupon.get('wszedl') is True: L.append(f"{nk} @ {kurs}: WSZEDŁ ✅")
            elif kupon.get('wszedl') is False: L.append(f"{nk} @ {kurs}: nie wszedł ({sum(1 for x in st if x)} z {len(st)} typów)")
    except Exception: pass
    for nazwa, lista in (('Najpewniejsze', najp), ('Wyższe kursy', wyzsze), ('Niespodzianki', niesp)):
        r = [y for y in lista if y.get('trafiony') is not None]
        if not r: continue
        w = sum(1 for y in r if y['trafiony']); zl = sum(10 * (y['kurs'] - 1) if y['trafiony'] else -10 for y in r); razem += zl
        L.append(f"{nazwa}: weszło {w} z {len(r)} ({'+' if zl >= 0 else ''}{round(zl)} zł przy 10 zł na typ)")
    if len(L) == 1: return None
    L.append(f"Razem: {'+' if razem >= 0 else ''}{round(razem)} zł")
    return '\n'.join(L)
