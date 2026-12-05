"""Forebet (forebet.com/en/football-tips-and-predictions-for-today|tomorrow) – przewidywania modelu 1X2.

Struktura: div.rcnt = jeden mecz; w środku span.homeTeam / span.awayTeam, span.date_bah ('dd/mm/YYYY H:MM'),
div.fprc = trzy prawdopodobieństwa 1/X/2 w % (span.fpr = wybrana), div.predict span.forepr = typ (1/X/2),
div.ex_sc.tabonly = przewidywany wynik 'a - b', div.avg_sc = średnia goli, div.prmod span.lscrsp = kurs na typ
(div.haodd = kursy 1/X/2).  Liga: argumenty getstag(this,id,'Kraj','Liga',...) albo skrót span.shortTag.

Strefa czasu: strona (z polskiego serwera, ustawienie „BY DEFAULT”) pokazuje czas Europe/Warsaw – sprawdzone:
Bournemouth–Hull 16:00 (15:00 UK), Akron–Orenburg 11:00 = vitibet 11:00+01:00.
Uwagi: zapisane strony z linków 1X2 zawierają tylko typ 1X2 (kolumny Over/Under i BTTS są na osobnych
podstronach forebet, których nie archiwizujemy) – więc tu wychodzi jeden typ na mecz. Strona ładuje tylko
pierwsze ~40–50 meczów (reszta „Show more” przez JS). Lista zawiera też mecze już trwające/zakończone
(z wynikiem na żywo) – typ i tak jest przedmeczowy, ale przy ocenie warto sprawdzić start < chwila migawki.
Wiersz z sidebaru „Pick of the day” (div.ftrd) jest dołączany tylko gdy to inny mecz niż w tabeli.
"""
import re

try:
    from bs4 import BeautifulSoup
except Exception:  # pragma: no cover
    BeautifulSoup = None

ZRODLO = 'forebet'


def _f(x):
    try:
        return float(str(x).replace(',', '.').strip())
    except Exception:
        return None


def _txt(el):
    return el.get_text(' ', strip=True) if el is not None else ''


def _start(row, data):
    t = _txt(row.select_one('.date_bah'))
    m = re.search(r'(\d{1,2})/(\d{1,2})/(\d{4})\s+(\d{1,2}):(\d{2})', t)
    if m:
        d, mo, y, hh, mm = m.groups()
        return f'{y}-{int(mo):02d}-{int(d):02d} {int(hh):02d}:{mm}'
    m = re.search(r'(\d{1,2})/(\d{1,2})/(\d{4})', t)
    if m:
        d, mo, y = m.groups()
        return f'{y}-{int(mo):02d}-{int(d):02d}'
    tm = row.select_one('time[datetime]')
    if tm is not None and re.match(r'\d{4}-\d\d-\d\d', tm.get('datetime', '')):
        return tm['datetime'][:10]
    return None


def _liga(row):
    img = row.select_one('.shortagDiv img[onclick]')
    if img is not None:
        m = re.search(r"getstag\(this,\s*\d+\s*,\s*'([^']*)'\s*,\s*'([^']*)'", img.get('onclick', ''))
        if m:
            kraj, liga = m.group(1).strip(), m.group(2).strip()
            if kraj and liga:
                return f'{kraj}: {liga}'
            if liga or kraj:
                return liga or kraj
    st = _txt(row.select_one('.shortTag'))
    return st or None


def _row(row, data):
    h = _txt(row.select_one('.homeTeam'))
    a = _txt(row.select_one('.awayTeam'))
    if not h or not a:
        m = row.select_one('meta[itemprop=name]')
        if m is not None and ' vs ' in m.get('content', ''):
            h, a = [x.strip() for x in m['content'].split(' vs ', 1)]
    if not h or not a:
        return None
    pr = row.select_one('.predict .forepr')
    raw = _txt(pr)
    typ = raw.upper() if raw.upper() in ('1', 'X', '2') else None
    if not raw:
        return None
    proc = None
    spans = row.select('.fprc > span')
    if len(spans) == 3:
        p = [_f(_txt(s)) for s in spans]
        idx = {'1': 0, 'X': 1, '2': 2}.get(typ)
        if idx is not None and p[idx] is not None:
            proc = round(p[idx] / 100.0, 4)
    wynik = None
    ex = row.select_one('.ex_sc.tabonly') or row.select_one('.ex_sc')
    m = re.search(r'(\d+)\s*-\s*(\d+)', _txt(ex))
    if m:
        wynik = f'{m.group(1)}:{m.group(2)}'
    kurs = None
    ks = row.select_one('.prmod .lscrsp')
    if ks is not None:
        kurs = _f(_txt(ks))
    if kurs is None or not (1.0 < kurs < 1000):
        kurs = None
        odds = [_f(_txt(s)) for s in row.select('.prmod .haodd span')][:3]
        idx = {'1': 0, 'X': 1, '2': 2}.get(typ)
        if idx is not None and len(odds) == 3 and odds[idx] and odds[idx] > 1:
            kurs = odds[idx]
    return dict(zrodlo=ZRODLO, typer=None, h=h, a=a, liga=_liga(row), start=_start(row, data),
                typ=typ, typ_raw=raw, kurs=kurs, proc=proc, wynik_przewidywany=wynik)


def parse(html, data):
    out = []
    try:
        if not html or BeautifulSoup is None:
            return []
        soup = BeautifulSoup(html, 'lxml')
        main, side = [], []
        for row in soup.select('div.rcnt'):
            try:
                r = _row(row, data)
            except Exception:
                r = None
            if not r:
                continue
            (side if row.find_parent(class_='ftrd') is not None else main).append(r)
        seen = set()
        for r in main + side:
            k = (r['h'], r['a'])
            if k in seen:
                continue
            seen.add(k)
            out.append(r)
    except Exception:
        return out
    return out
