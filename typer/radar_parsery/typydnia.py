"""typydnia.net.pl – typy redakcyjne/AI serwisu (bez nazwisk typerów): na każdy mecz typ główny (1X/X2/…) z kursem,
często typ dodatkowy (BTTS-Tak/Nie, Under/Over 2.5) oraz „pewność typu” w %.

Obsługiwane strony: główna (karty „Typ: X2 @ 1.33 … 90 % Pewność typu”), /typy (lista „La Liga • 6 gru, 21:00 …
1X @1.50 +1 BTTS-Tak @1.60”), /kupony (nogi kuponów AKO – pole kupon), /typy/<mecz>-RRRR-MM-DD (Główny typ /
Alternatywny typ z pewnością, plus „Podobne mecze”). typer = None (serwis nie podaje autora).
Pole glowny=True dla typu głównego, False dla dodatkowego.
"""
import re

try:
    from . import _pl_wspolne as W
except ImportError:
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _pl_wspolne as W

ZRODLO = 'typydnia'
SLUG = re.compile(r'^(?:https?://typydnia\.net\.pl)?/typy/[a-z0-9-]+-(20\d\d-\d\d-\d\d)/?$')
TYP_KURS = re.compile(r'(?:^|\|)(?:Typ:\|)?([^|@]{1,40}?)\|@\|(\d+[.,]\d+)')


def parse(html, data):
    try:
        return _parse(html, data)
    except Exception:
        return []


def _dodaj(wynik, widziane, r):
    if not r:
        return
    k = (r['h'].lower(), r['a'].lower(), r['typ_raw'].lower())
    if k in widziane:
        return
    widziane.add(k)
    wynik.append(r)


def _data_liga(segmenty, data, slug_data):
    start, liga = None, None
    for s in segmenty:
        if s in ('•', '|'):
            continue
        if start is None and re.search(r'\d|dziś|dzis|jutro|wczoraj', s.lower()):
            st = W.data_z_tekstu(s, data)
            if st:
                start = st
                continue
        if liga is None and len(s) < 60 and not re.search(r'\d[.,]\d\d|@|%', s):
            liga = s
    if start is None and slug_data:
        start = slug_data
    return start, liga


def _parse(html, data):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'lxml')
    wynik, widziane = [], set()

    # --- strona pojedynczego meczu
    can = soup.find('link', rel='canonical')
    url = W.radar_url(html) or (can.get('href') if can else '') or ''
    tekst = soup.get_text('|', strip=True)
    if 'Główny typ' in tekst:
        try:
            tyt = W.czysc(soup.title.get_text()) if soup.title else ''
            m = re.match(r'(.+?):\s*Typy', tyt)
            h, a = W.rozdziel_mecz(m.group(1)) if m else (None, None)
            m2 = re.search(r'(?:^|\|)' + re.escape(a or '§') + r'\|([^|]*\d{1,2}:\d{2}[^|]*)\|', tekst) if a else None
            start = W.data_z_tekstu(m2.group(1), data) if m2 else None
            if not start:
                ms = SLUG.match(url.split('?')[0]) if url else None
                start = ms.group(1) if ms else None
            liga = None
            bc = re.search(r'Typy piłka nożna\|/\|([^|]+)\|', tekst)
            if bc:
                liga = bc.group(1)
            for m in re.finditer(r'(Główny typ|Alternatywny typ)\|([^|]+)\|@\|(\d+[.,]\d+)\|(?:(\d{1,3})\|%)?', tekst):
                proc = int(m.group(4)) / 100 if m.group(4) else None
                _dodaj(wynik, widziane, W.wiersz(ZRODLO, None, h, a, liga, start, m.group(2), W.kurs(m.group(3)), proc,
                                                 sport='pilka', glowny=m.group(1) == 'Główny typ'))
        except Exception:
            pass

    # --- karty meczów (główna, /typy, „Podobne mecze”)
    for link in soup.find_all('a', href=True):
        try:
            ms = SLUG.match(link['href'])
            if not ms:
                continue
            druz = link.get_text('|', strip=True).split('|')
            if 'vs' not in druz:
                continue
            i = druz.index('vs')
            if '@' in druz:          # karta = sam link (lista /typy, podobne mecze)
                blok = link
            else:                     # karta na głównej: szukamy kontenera z „Typ:”
                blok, x = None, link
                for _ in range(8):
                    x = x.parent
                    if x is None:
                        break
                    t = x.get_text('|', strip=True)
                    if '@' in t and 'Typ:' in t:
                        blok = x
                        break
                if blok is None:
                    continue
                inne = {y['href'] for y in blok.find_all('a', href=True) if SLUG.match(y['href'])}
                if len(inne) > 1:
                    continue
            h, a = W.czysc(druz[i - 1]), W.czysc(druz[i + 1]) if i + 1 < len(druz) else None
            if not h or not a:
                continue
            seg = blok.get_text('|', strip=True).split('|')
            # segmenty daty/ligi: przed drużynami (lista) lub tuż po nich (główna)
            try:
                j = seg.index('vs')
            except ValueError:
                j = 0
            kandydaci = seg[max(0, j - 5):max(0, j - 1)] + seg[j + 2:j + 5]
            kandydaci = [s for s in kandydaci if s not in (h, a, 'Typ:', '@')]
            start, liga = _data_liga(kandydaci, data, ms.group(1))
            t = '|'.join(seg)
            mp = re.search(r'\|(\d{1,3})\|%', t)
            proc = int(mp.group(1)) / 100 if mp else None
            for n, m in enumerate(TYP_KURS.finditer(t)):
                typ_raw = W.czysc(m.group(1))
                if typ_raw in (h, a) or typ_raw.startswith('+'):
                    continue
                _dodaj(wynik, widziane, W.wiersz(ZRODLO, None, h, a, liga, start, typ_raw, W.kurs(m.group(2)),
                                                 proc if n == 0 else None, sport='pilka', glowny=(n == 0)))
        except Exception:
            continue

    # --- kupony AKO (nogi)
    for link in soup.find_all('a', href=re.compile(r'^/kupony/')):
        try:
            h2 = link.find(['h2', 'h3'])
            naglowek = W.czysc(h2.get_text(' ', strip=True)) if h2 else ''
            dzien = W.data_z_tekstu(naglowek, data)
            for div in link.find_all('div'):
                t = div.get_text('|', strip=True)
                m = re.fullmatch(r'(?:\d+\|)?([^|]+)\|-\|([^|]+)\|([^|]+)\|@\|(\d+[.,]\d+)', t)
                if not m:
                    continue
                _dodaj(wynik, widziane, W.wiersz(ZRODLO, None, m.group(1), m.group(2), None, dzien, m.group(3),
                                                 W.kurs(m.group(4)), sport='pilka', kupon=naglowek or None))
        except Exception:
            continue
    return wynik
