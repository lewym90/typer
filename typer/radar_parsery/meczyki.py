"""meczyki.pl/typy-bukmacherskie – typy redakcji („Redakcja”) i wyróżnionych użytkowników (np. „Poncjusz” –
zwykle dokładny wynik) w kartach .types-container > .wrapper: „Typ: …”, kurs + bukmacher, data „05.12” „18:00”,
gospodarz/gość, opis, autor (link /profil/uzytkownik/<id>), link do zapowiedzi.

UWAGA: lista typów jest dociągana skryptem (api.meczyki.pl/api/ts-preview-types/get-types-by-day?day=…).
Strona pobrana zwykłym zapytaniem (tak jest w obecnym archiwum – metoda 'requests') NIE zawiera typów, tylko
tekst SEO → parser zwraca []. Działa na stronie wyrenderowanej przeglądarką (sprawdzone na żywej stronie).
Dodatkowe pola: bukmacher, typer_id, link, kurs_promo (promocyjny „super kurs” ≥ 50 – wtedy kurs=None).
"""
import re

try:
    from . import _pl_wspolne as W
except ImportError:
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _pl_wspolne as W

ZRODLO = 'meczyki'


def parse(html, data):
    try:
        return _parse(html, data)
    except Exception:
        return []


def _z_json(txt, data):
    """Odpowiedź API api.meczyki.pl/api/ts-preview-types/get-types-by-day?day=RRRR-MM-DD&page=N (gdyby archiwum
    zapisywało ją zamiast strony)."""
    import json
    d = json.loads(txt)
    wynik = []
    for t in d.get('types') or []:
        try:
            p = t.get('preview') or {}
            h = (p.get('team_a') or {}).get('name')
            a = (p.get('team_b') or {}).get('name')
            st = p.get('start_datetime') or ''
            start = st[:16] if re.match(r'20\d\d-\d\d-\d\d \d\d:\d\d', st) else None
            u = t.get('user') or {}
            typer = (u.get('name') or u.get('login') or u.get('username')) if isinstance(u, dict) and u else None
            if not typer and not t.get('is_user_type'):
                typer = 'Redakcja'
            k = W.kurs(t.get('course'))
            kurs_promo = None
            if k and k >= 50:
                kurs_promo, k = k, None
            sport = W.sport_z_tekstu(p.get('discipline_name'))
            liga = (p.get('competition') or {}).get('name') if isinstance(p.get('competition'), dict) else None
            r = W.wiersz(ZRODLO, typer, h, a, liga, start, t.get('type'), k,
                         bukmacher=(t.get('bookie') or {}).get('name'), link=p.get('url'), sport=sport,
                         kurs_promo=kurs_promo, typer_id=str(u.get('id')) if isinstance(u, dict) and u.get('id') else None)
            if r:
                wynik.append(r)
        except Exception:
            continue
    return wynik


def _parse(html, data):
    m = re.search(r'\{"success"\s*:.*\}', html or '', re.S)
    if m and '"types"' in m.group(0)[:5000]:
        try:
            return _z_json(m.group(0), data)
        except Exception:
            pass
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'lxml')
    wynik, widziane = [], set()
    for hd in soup.select('div.header'):
        try:
            sp = hd.find('span')
            if not sp:
                continue
            typ_raw = W.czysc(sp.get_text(' ', strip=True))
            if not typ_raw.lower().startswith('typ:'):
                continue
            typ_raw = typ_raw[4:].strip()
            box = hd.parent
            k, bk = None, None
            bb = hd.select_one('.bet-button')
            if bb:
                s = bb.find('span')
                k = W.kurs(s.get_text(strip=True)) if s else None
                img = bb.find('img')
                bk = img.get('alt') if img else None
            info = box.select_one('.match-type-info') or box
            dd = info.select_one('.date')
            start = W.data_z_tekstu(dd.get_text(' ', strip=True), data) if dd else None
            th, ta = info.select_one('.team-host'), info.select_one('.team-away')
            h = W.czysc(th.get_text(' ', strip=True)) if th else None
            a = W.czysc(ta.get_text(' ', strip=True)) if ta else None
            if not h or not a:
                continue
            typer, typer_id = None, None
            au = box.select_one('.bottom .left')
            if au:
                typer = W.czysc(au.get_text(' ', strip=True)) or None
                la = au.find('a', href=True)
                if la:
                    m = re.search(r'/uzytkownik/(\d+)', la['href'])
                    typer_id = m.group(1) if m else None
            link = None
            lk = box.select_one('.bottom .right a[href]')
            if lk:
                link = lk['href']
            kurs_promo = None
            if k and k >= 50:          # „super kurs” promocyjny (np. 150.0 zamiast 1.14) – nie traktujemy jak kursu rynkowego
                kurs_promo, k = k, None
            sport = 'pilka' if '/typy-bukmacherskie/' in (link or '') or 'soccer' in str(info) else None
            klucz = (typer, h, a, typ_raw)
            if klucz in widziane:
                continue
            widziane.add(klucz)
            r = W.wiersz(ZRODLO, typer, h, a, None, start, typ_raw, k, bukmacher=bk, typer_id=typer_id, link=link,
                         sport=sport, kurs_promo=kurs_promo)
            if r:
                wynik.append(r)
        except Exception:
            continue
    return wynik
