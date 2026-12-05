"""betonline.net.pl – serwis bez aktywnych typów: sekcje „Popularne typy” / „Pewne typy bukmacherskie” na stronie
głównej, /typy i /typy/<sport> pokazują „Brak typów na ten dzień” (tak w próbkach i na żywo 05.12.2026),
a „Zaloguj się i zobacz typy najlepszych ekspertów!” – typy ekspertów są tylko po zalogowaniu.

Jedyne publiczne typy to wpisy na czacie (shoutbox, li[data-id] w każdej stronie) w formacie
„Bologna - AS Roma (2) @1.78 sts” (autor @Marco – ekspert/moderator, ~1 typ na 1–2 dni). Je zbieramy:
typer = nick, typ z nawiasu, kurs po „@”, bukmacher = link na końcu. Czat nie podaje daty meczu → start = None,
pole opublikowano = czas wpisu (mecz jest zwykle tego samego lub następnego dnia).
Gdyby lista typów ożyła: wiersze w kontenerze .slips / article z tekstem „A - B (typ) @kurs” łapie ten sam wzorzec.
Dodatkowe pola: opublikowano, bukmacher, wpis_id, typer_ekspert (klasa li 'expert').
"""
import re

try:
    from . import _pl_wspolne as W
except ImportError:
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _pl_wspolne as W

ZRODLO = 'betonline'
WZOR = re.compile(r'^\s*(?P<mecz>[^@()]{3,80}?\s[-–]\s[^@()]{2,60}?)\s*\((?P<typ>[^()]{1,60})\)\s*@\s*(?P<kurs>\d+[.,]\d+)'
                  r'(?:\s+(?P<bk>[A-Za-z][\w ]{1,20}))?\s*$')


def parse(html, data):
    try:
        return _parse(html, data)
    except Exception:
        return []


def _parse(html, data):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'lxml')
    wynik, widziane = [], set()
    for li in soup.select('li[data-id]'):
        try:
            p = li.select_one('p.message')
            if not p:
                continue
            t = W.czysc(p.get_text(' ', strip=True))
            m = WZOR.match(t)
            if not m:
                continue
            wid = li.get('data-id')
            if wid in widziane:
                continue
            nick = None
            for a in li.find_all('a', href=True):
                if '/u/' in a['href'] and a.get_text(strip=True).startswith('@'):
                    nick = a.get_text(strip=True).lstrip('@')
                    break
            if not nick:
                av = li.select_one('a.avatar')
                nick = av.get('title') if av else None
            tm = li.find('time')
            opubl = tm.get('datetime', '')[:16].replace('T', ' ') if tm else None
            h, a = W.rozdziel_mecz(m.group('mecz'))
            r = W.wiersz(ZRODLO, nick, h, a, None, None, m.group('typ'), W.kurs(m.group('kurs')),
                         opublikowano=opubl or None, bukmacher=(m.group('bk') or '').strip() or None, wpis_id=wid,
                         typer_ekspert='expert' in (li.get('class') or []))
            if r:
                widziane.add(wid)
                wynik.append(r)
        except Exception:
            continue
    return wynik
