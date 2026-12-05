"""WinDrawWin (windrawwin.com/predictions/today/ i /tomorrow/, widok „Popular Leagues”) – typ 1X2 + wynik.

Struktura: div.wtcont (div.ptleag „England FA Cup Tips”) = nagłówek ligi, potem div.wttr = mecz:
dwa div.wtteam .wtmoblnk = gospodarz / gość (też a.wtdesklnk „Home v Away”), div.wtmo .wtocell = kursy 1/X/2,
div.wtou = kursy Over/Under 2.5, div.wtbt = kursy BTTS tak/nie (to tylko kursy, NIE typy), div.wtstk = stawka
(Large/Medium/Small), div.wtprd = typ („Home Win”/„Draw”/„Away Win”), div.wtsc = wynik ('2-1'),
.predstake = „Medium Stake On Home Win” (to dajemy jako typ_raw).

Strona podaje tylko jeden typ na mecz (wynik meczu). Stawka to poziom pewności, nie procent → proc=None
(stawka jest w typ_raw). Kurs = kurs 1X2 strony na wybrany wynik. Godzin brak → start = data
(z <title> dla „tomorrow”; strona „today” nie ma daty w tytule → data migawki).
"""
import re
import datetime as dt

try:
    from bs4 import BeautifulSoup
except Exception:  # pragma: no cover
    BeautifulSoup = None

ZRODLO = 'windrawwin'
MIES = {m: i for i, m in enumerate(['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august',
                                     'september', 'october', 'november', 'december'], 1)}
TYP = {'home win': '1', 'home': '1', 'draw': 'X', 'away win': '2', 'away': '2'}


def _f(x):
    try:
        return float(str(x).replace(',', '.').strip())
    except Exception:
        return None


def _txt(el):
    return el.get_text(' ', strip=True) if el is not None else ''


def _dzien(soup, data):
    t = (_txt(soup.title) if soup.title else '') + ' | ' + _txt(soup.find('h1'))
    m = re.search(r'([A-Za-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})', t)
    if m and m.group(1).lower() in MIES:
        try:
            return dt.date(int(m.group(3)), MIES[m.group(1).lower()], int(m.group(2))).isoformat()
        except Exception:
            pass
    try:
        d = dt.date.fromisoformat(data)
        if re.search(r'tomorrow', t, re.I):
            d += dt.timedelta(days=1)
        elif re.search(r'yesterday', t, re.I):
            d -= dt.timedelta(days=1)
        return d.isoformat()
    except Exception:
        return None


def _klasy(el):
    return el.get('class') or []


def parse(html, data):
    out = []
    try:
        if not html or BeautifulSoup is None:
            return []
        soup = BeautifulSoup(html, 'lxml')
        dzien = _dzien(soup, data)
        liga = None
        for el in soup.find_all(lambda t: t.name == 'div' and ('wtcont' in _klasy(t) or 'wttr' in _klasy(t))):
            try:
                if 'wtcont' in _klasy(el):
                    l = el.select_one('.ptleag a')
                    liga = (re.sub(r'\s+Tips$', '', _txt(l)).strip() if l is not None else None) or \
                           (el.get('title') or None)
                    if not liga:
                        f = el.select_one('[title]')
                        liga = f.get('title') if f is not None else None
                    continue
                teams = [_txt(t.select_one('.wtmoblnk')) for t in el.select('.wtteam')]
                h = a = ''
                if len(teams) >= 2:
                    h, a = teams[0], teams[1]
                if not h or not a:
                    g = _txt(el.select_one('a.wtdesklnk'))
                    if ' v ' in g:
                        h, a = [x.strip() for x in g.split(' v ', 1)]
                prd = _txt(el.select_one('.wtprd'))
                raw = _txt(el.select_one('.predstake')) or prd
                if not h or not a or not raw:
                    continue
                typ = TYP.get(prd.lower())
                if typ is None:
                    m = re.search(r'On\s+(Home Win|Draw|Away Win)', raw, re.I)
                    typ = TYP.get(m.group(1).lower()) if m else None
                wynik = None
                m = re.search(r'(\d+)\s*-\s*(\d+)', _txt(el.select_one('.wtsc')) or _txt(el.select_one('.predscore')))
                if m:
                    wynik = f'{m.group(1)}:{m.group(2)}'
                kurs = None
                odds = [_f(_txt(o)) for o in el.select('.wtmo .wtocell')]
                if typ in ('1', 'X', '2') and len(odds) >= 3:
                    k = odds[{'1': 0, 'X': 1, '2': 2}[typ]]
                    kurs = k if k and k > 1 else None
                out.append(dict(zrodlo=ZRODLO, typer=None, h=h, a=a, liga=liga, start=dzien, typ=typ,
                                typ_raw=raw, kurs=kurs, proc=None, wynik_przewidywany=wynik))
            except Exception:
                continue
    except Exception:
        return out
    return out
