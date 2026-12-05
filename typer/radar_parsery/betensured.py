"""Betensured (betensured.com/ – strona główna) – przewidywania modelu + „Expert Tip”.

Dwie tabele z typami piłkarskimi:
1) Główna „Football Predictions For <dzień>” (table#exampleee, nagłówek: Time | Team | 1X2 | 1 | X | 2 | FT |
   Possible Outcome): tr.trr → godzina, <small> liga, <strong> „Gosp VS Gość”, trzy .oddz_bttn = prawdop. 1/X/2 w %,
   trzy kursy 1/X/2, kolumna FT = typ (1/X/2/1X/X2/12), Possible Outcome = wynik '2 - 1'. Data z linku (&date=dd.mm.YYYY).
   UWAGA: strona główna pokazuje tylko PIERWSZE 20 meczów dnia (posortowane od 00:00, reszta pod „See more”),
   więc w migawkach z 10:30/14:30/18:30 to w dużej części mecze już rozegrane / trwające.
   Strefa: godziny tej tabeli są w UTC (Akron–Orenburg 10:00 = vitibet/forebet 11:00 CET; Urawa 05:00 = 06:00 CET)
   – przeliczamy je na Europe/Warsaw.
2) „Football Expert Predictions For Today” (table.expert-picks-table pod nagłówkiem z „Football”): liga (skrót, np.
   EPL), „Home vs Away”, kolumna FT (typ modelu) i „Expert Tip” (typ eksperta serwisu). Godzina jest tylko w
   zakomentowanej komórce <!--<td><small>16:00</small></td>--> i jest już w czasie Europe/Warsaw (Aston Villa 16:00).
   Dla każdego meczu emitujemy typ FT (typer=None) oraz Expert Tip (typer='expert') – osobne „głosy”.
   Wiersze „Get access with Premium” (ukryte) i tabela „Other Sports” (piłka ręczna) są pomijane.
Kurs: tylko dla typów 1/X/2 z tabeli głównej (kurs strony na ten wynik); proc: suma prawdop. wybranych wyników.
Typy nienormalizowalne (np. „HOME TO WIN EITHER HALF”, „AWAY OVER 1”) → typ=None, typ_raw zachowany.
"""
import re
import datetime as dt

try:
    from bs4 import BeautifulSoup, Comment
except Exception:  # pragma: no cover
    BeautifulSoup = None
    Comment = None

try:
    from zoneinfo import ZoneInfo
    _PL = ZoneInfo('Europe/Warsaw')
except Exception:  # pragma: no cover
    _PL = None

ZRODLO = 'betensured'
SKLAD = {'1': '1', 'X': 'X', '2': '2', '1X': '1X', 'X2': 'X2', '12': '12'}


def _f(x):
    try:
        return float(str(x).replace(',', '.').strip())
    except Exception:
        return None


def _txt(el):
    return el.get_text(' ', strip=True) if el is not None else ''


def norm_typ(raw):
    t = re.sub(r'\s+', ' ', (raw or '').strip().upper())
    if not t:
        return None
    proste = {'1': '1', 'HOME': '1', 'HOME WIN': '1', 'X': 'X', 'DRAW': 'X', '2': '2', 'AWAY': '2', 'AWAY WIN': '2',
              '1X': '1X', 'X1': '1X', 'X2': 'X2', '2X': 'X2', '12': '12', '21': '12',
              'GG': 'BTTS Tak', 'BTTS': 'BTTS Tak', 'BTTS YES': 'BTTS Tak', 'BOTH TEAMS TO SCORE': 'BTTS Tak',
              'NG': 'BTTS Nie', 'BTTS NO': 'BTTS Nie', 'NO GOAL': 'BTTS Nie'}
    if t in proste:
        return proste[t]
    m = re.fullmatch(r'(OVER|UNDER|O|U)\s*([123])[.,]5(?: GOALS)?', t)
    if m:
        return ('Over ' if m.group(1).startswith('O') else 'Under ') + m.group(2) + '.5'
    return None


def _proc(p, typ):
    if typ not in SKLAD or len(p) < 3:
        return None
    try:
        s = sum(p[c] for c in SKLAD[typ])
    except Exception:
        return None
    return round(s / 100.0, 4) if 0 < s <= 100 else None


def _utc_na_pl(dzien, czas):
    try:
        d = dt.datetime.strptime(f'{dzien} {czas}', '%Y-%m-%d %H:%M')
        if _PL is not None:
            d = d.replace(tzinfo=dt.timezone.utc).astimezone(_PL)
        return d.strftime('%Y-%m-%d %H:%M')
    except Exception:
        return dzien


def _data_z(s):
    m = re.search(r'(\d{2})\.(\d{2})\.(\d{4})', s or '')
    return f'{m.group(3)}-{m.group(2)}-{m.group(1)}' if m else None


def _druzyny(s):
    parts = re.split(r'\s+(?:VS|vs|Vs|v)\s+', re.sub(r'\s+', ' ', s or '').strip(), maxsplit=1)
    if len(parts) == 2 and parts[0] and parts[1]:
        return parts[0].strip(), parts[1].strip()
    return None, None


def _glowna(soup, data):
    out = []
    tabs = []
    for t in soup.find_all('table'):
        head = _txt(t.find('tr'))
        if t.get('id') == 'exampleee' or ('Possible Outcome' in head and 'Team' in head):
            tabs.append(t)
    for t in tabs:
        for row in t.find_all('tr'):
            try:
                tds = row.find_all('td', recursive=False)
                if len(tds) < 8:
                    continue
                a = tds[1].find('a')
                strong = tds[1].find('strong')
                h, aw = _druzyny(_txt(strong) if strong is not None else _txt(tds[1]))
                raw = _txt(tds[6])
                if not h or not aw or not raw:
                    continue
                liga = _txt(tds[1].find('small')) or None
                dzien = _data_z((a.get('href') if a is not None else '') or '') or data
                czas = _txt(tds[0])
                start = _utc_na_pl(dzien, czas) if re.fullmatch(r'\d{1,2}:\d{2}', czas) and dzien else dzien
                p = {}
                for hold in tds[2].select('.oddz_bttn_hold'):
                    k = _txt(hold.select_one('.oddz_bttnn_title')).upper()
                    m = re.search(r'(-?\d+(?:\.\d+)?)\s*%', _txt(hold.select_one('.oddz_bttn')))
                    if k in ('1', 'X', '2') and m:
                        p[k] = float(m.group(1))
                typ = norm_typ(raw)
                odds = [_f(_txt(x)) for x in tds[3:6]]
                kurs = None
                if typ in ('1', 'X', '2'):
                    k = odds[{'1': 0, 'X': 1, '2': 2}[typ]]
                    kurs = k if k and k > 1 else None
                m = re.search(r'(\d+)\s*-\s*(\d+)', _txt(tds[7]))
                wynik = f'{m.group(1)}:{m.group(2)}' if m else None
                out.append(dict(zrodlo=ZRODLO, typer=None, h=h, a=aw, liga=liga, start=start, typ=typ, typ_raw=raw,
                                kurs=kurs, proc=_proc(p, typ), wynik_przewidywany=wynik))
            except Exception:
                continue
    return out


def _eksperci(soup, data):
    out = []
    for t in soup.select('table.expert-picks-table'):
        try:
            nag = t.find_previous(['h4', 'h3', 'h2'])
            if nag is None or 'football' not in _txt(nag).lower():
                continue
            head = [_txt(c) for c in t.find('tr').find_all(['th', 'td'])]
            i_ft = head.index('FT') if 'FT' in head else 1
            i_ex = head.index('Expert Tip') if 'Expert Tip' in head else 3
        except Exception:
            continue
        for row in t.find_all('tr')[1:]:
            try:
                tds = row.find_all('td', recursive=False)
                if len(tds) <= max(i_ft, i_ex):
                    continue
                link = tds[0].find('a')
                h, aw = _druzyny(_txt(tds[0].select_one('.set-1') or link))
                if not h or not aw:
                    continue
                liga = _txt(tds[0].find('small')) or None
                dzien = _data_z(link.get('href', '') if link is not None else '') or data
                czas = None
                for c in row.find_all(string=lambda s: Comment is not None and isinstance(s, Comment)):
                    m = re.search(r'<small>\s*(\d{1,2}:\d{2})\s*</small>', c)
                    if m:
                        czas = m.group(1)
                        break
                start = f'{dzien} {int(czas[:-3]):02d}:{czas[-2:]}' if czas and dzien else dzien
                ft, ex = _txt(tds[i_ft]), _txt(tds[i_ex])
                picks = []
                if ft:
                    picks.append((None, ft))
                if ex:
                    picks.append(('expert', ex))
                for typer, raw in picks:
                    out.append(dict(zrodlo=ZRODLO, typer=typer, h=h, a=aw, liga=liga, start=start, typ=norm_typ(raw),
                                    typ_raw=raw, kurs=None, proc=None, wynik_przewidywany=None))
            except Exception:
                continue
    return out


def parse(html, data):
    try:
        if not html or BeautifulSoup is None:
            return []
        soup = BeautifulSoup(html, 'lxml')
    except Exception:
        return []
    out = []
    for fn in (_glowna, _eksperci):
        try:
            out += fn(soup, data)
        except Exception:
            pass
    return out
