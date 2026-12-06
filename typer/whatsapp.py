"""Wersja 115 – powiadomienia na WhatsApp przez darmowy CallMeBot (https://www.callmebot.com/blog/free-api-whatsapp-messages/).

Sekrety w GitHub (Settings → Secrets → Actions): WHATSAPP_TELEFON (np. +48600100200) i WHATSAPP_KLUCZ (apikey od CallMeBot).
Bez sekretów nic się nie wysyła. Wiadomości: rano typy dnia (Kupon dnia, Najpewniejsze, Wyższe kursy, Niespodzianki),
wieczorem wynik dnia. Każda najwyżej raz dziennie (znaczniki w docs/data/typy_dnia.json → 'whatsapp').
"""
import os, urllib.parse


def _wa(): return bool(os.environ.get('WHATSAPP_TELEFON') and os.environ.get('WHATSAPP_KLUCZ'))
def _tg(): return bool(os.environ.get('TELEGRAM_TOKEN'))


def wlaczone():
    return _wa() or _tg()


def wyslij(tekst):
    """Wysyła na WhatsApp (CallMeBot) i/lub Telegram – tam, gdzie są ustawione sekrety. True, gdy doszło choć jednym kanałem."""
    ok = False
    if _tg():
        try:
            import powiadomienia as P
            ok = P.wyslij(tekst.replace('*', '')) or ok
        except Exception: pass
    if _wa(): ok = _wyslij_wa(tekst) or ok
    return ok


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


def wiadomosc_rano(dzien, kupon, najp, wyzsze, niesp):
    L = [f"*TYPER – typy na {dzien[8:10]}.{dzien[5:7]}*", "Typy nie zmieniają się do rozpoczęcia meczu.", ""]
    if kupon:
        L.append(f"*Kupon dnia* – kurs {_k(kupon['kurs'])}, szansa {_p(kupon['szansa'])} ({kupon.get('buk') or ''})")
        L += [f"• {y['godz']} {y['h']} – {y['a']}: {y['opis']} @ {_k(y['kurs'])}" for y in kupon['typy']]
        L.append("")
    for nazwa, lista, n in (('Najpewniejsze', najp, 8), ('Wyższe kursy', wyzsze, 5), ('Niespodzianki', niesp, 4)):
        if not lista: continue
        L.append(f"*{nazwa}*")
        L += [f"• {y['godz']} {y['h']} – {y['a']}: {y['opis']} @ {_k(y['kurs'])} – {_p(y['szansa'])}" for y in lista[:n]]
        L.append("")
    return '\n'.join(L).strip()


def wiadomosc_wieczor(dzien, najp, wyzsze, niesp):
    L = [f"*TYPER – wyniki {dzien[8:10]}.{dzien[5:7]}*"]
    razem = 0.0
    for nazwa, lista in (('Najpewniejsze', najp), ('Wyższe kursy', wyzsze), ('Niespodzianki', niesp)):
        r = [y for y in lista if y.get('trafiony') is not None]
        if not r: continue
        w = sum(1 for y in r if y['trafiony']); zl = sum(10 * (y['kurs'] - 1) if y['trafiony'] else -10 for y in r); razem += zl
        L.append(f"{nazwa}: weszło {w} z {len(r)} ({'+' if zl >= 0 else ''}{round(zl)} zł przy 10 zł na typ)")
    if len(L) == 1: return None
    L.append(f"Razem: {'+' if razem >= 0 else ''}{round(razem)} zł")
    return '\n'.join(L)
