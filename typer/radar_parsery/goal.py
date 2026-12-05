"""goal.pl – typy redakcji „Redakcja Goal.pl” / typerów (Oskar Szatraj, Ernest Chalimoniuk …).

Archiwum zapisuje listę www.goal.pl/typy/ – są na niej wyłącznie tytuły artykułów („FC Barcelona – Real Madryt:
typy, kursy, statystyki (25.10.2026)”) bez typu i kursu, więc z listy NIE da się wziąć typów → [] (ostatni wpis
na liście w próbce: 25.10.2026, sekcja wygląda na rzadko aktualizowaną).
Parser obsługuje natomiast stronę artykułu (gdyby trafiła do archiwum): nagłówki „Typ 1: Wygrana Barcelony”
+ lista „Kurs: 1.67”, „Bukmacher: Superbet”; autor z JSON-LD; godzina z akapitu „… o 21:00 …”.
Dodatkowe pola: bukmacher, opublikowano, nr_typu.
"""
import re
import json
import html as _html

try:
    from . import _pl_wspolne as W
except ImportError:
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _pl_wspolne as W

ZRODLO = 'goal'


def parse(html, data):
    try:
        return _parse(html, data)
    except Exception:
        return []


def _ld(soup):
    for s in soup.find_all('script', type='application/ld+json'):
        try:
            d = json.loads(s.string or '')
        except Exception:
            continue
        for x in (d.get('@graph') if isinstance(d, dict) and '@graph' in d else [d]):
            if isinstance(x, dict) and x.get('@type') in ('NewsArticle', 'Article', 'BlogPosting'):
                return x
    return {}


def _parse(html, data):
    if not re.search(r'>\s*Typ\s*\d*\s*:', html):
        return []
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'lxml')
    ld = _ld(soup)
    naglowek = W.czysc(_html.unescape(ld.get('headline') or ''))
    if not naglowek:
        h1 = soup.find('h1')
        naglowek = W.czysc(h1.get_text(' ', strip=True)) if h1 else ''
    m = re.match(r'(.+?):\s*typy', naglowek, re.I)
    h, a = W.rozdziel_mecz(m.group(1)) if m else (None, None)
    if not h:
        return []
    md = re.search(r'\((\d{1,2}\.\d{1,2}\.20\d\d)\)', naglowek)
    dzien = W.data_z_tekstu(md.group(1), data) if md else None
    tresc = soup.select_one('.entry-content') or soup
    p1 = tresc.find('p')
    godz = None
    if p1:
        mg = re.search(r'\bo\s+(?:godz\.?\s*)?(\d{1,2}:\d{2})', p1.get_text(' ', strip=True))
        godz = mg.group(1) if mg else None
    start = W.start_str(W._d(dzien), godz) if dzien else None
    autor = (ld.get('author') or {}).get('name') if isinstance(ld.get('author'), dict) else None
    opubl = (ld.get('datePublished') or '')[:16].replace('T', ' ') or None
    wynik = []
    for hd in tresc.find_all(['h3', 'h4', 'p', 'strong']):
        try:
            t = W.czysc(hd.get_text(' ', strip=True))
            mt = re.match(r'Typ\s*(\d*)\s*:\s*(.+)$', t)
            if not mt or len(t) > 200:
                continue
            ul = hd.find_next_sibling(['ul', 'p'])
            k, bk = None, None
            if ul:
                tu = ul.get_text(' | ', strip=True)
                mk = re.search(r'Kurs:\s*\|?\s*(\d+[.,]\d+)', tu)
                k = W.kurs(mk.group(1)) if mk else None
                mb = re.search(r'Bukmacher:\s*\|?\s*([^|]+)', tu)
                bk = W.czysc(mb.group(1)) if mb else None
            if k is None:
                mk = re.search(r'Kurs:\s*(\d+[.,]\d+)', t)
                k = W.kurs(mk.group(1)) if mk else None
            r = W.wiersz(ZRODLO, autor, h, a, None, start, mt.group(2), k, sport='pilka', bukmacher=bk,
                         opublikowano=opubl, nr_typu=int(mt.group(1)) if mt.group(1) else None)
            if r:
                wynik.append(r)
        except Exception:
            continue
    return wynik
