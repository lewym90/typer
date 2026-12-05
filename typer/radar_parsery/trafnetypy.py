"""trafnetypy.com – sprzedawca płatnych „typów premium”/kuponów AKO; strona główna to tekst SEO z ogólnymi
sugestiami („Warto przeanalizować awans Górnika Zabrze, powyżej 1,5 gola oraz handicap…”) bez konkretnego typu
i kursu → nic do rozliczenia, parser zwraca [] (jedyna próbka trafnetypy_0 = strona główna z 01.12.2026).
Serwer odpowiada 429 / „Checking your browser…” – w archiwum migawek tego źródła brak.

Heurystyka na wypadek artykułu „A – B: typy, kursy i analiza (dd.mm.rrrr)”: akapity „Typ: …” / „Nasz typ: …”
(+ „kurs 1,85” / „@1.85” w tym samym akapicie). Niesprawdzona na prawdziwym artykule (brak próbki).
"""
import re

try:
    from . import _pl_wspolne as W
except ImportError:
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _pl_wspolne as W

ZRODLO = 'trafnetypy'


def parse(html, data):
    try:
        return _parse(html, data)
    except Exception:
        return []


def _parse(html, data):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'lxml')
    h1 = soup.find('h1')
    tyt = W.czysc(h1.get_text(' ', strip=True)) if h1 else ''
    m = re.match(r'(.+?):\s*typy', tyt, re.I)
    if not m:
        return []
    h, a = W.rozdziel_mecz(m.group(1))
    if not h:
        return []
    md = re.search(r'\((\d{1,2}\.\d{1,2}\.20\d\d)\)', tyt)
    start = W.data_z_tekstu(md.group(1), data) if md else None
    autor = None
    au = soup.select_one('.author a, .byline a, a[rel=author]')
    if au:
        autor = W.czysc(au.get_text(' ', strip=True)) or None
    wynik, widziane = [], set()
    for el in soup.find_all(['p', 'li', 'h2', 'h3', 'strong']):
        t = W.czysc(el.get_text(' ', strip=True))
        mt = re.search(r'(?:nasz\s+)?typ(?:\s+dnia)?\s*:\s*([^.;|@]{2,80}?)(?:\s*(?:[-–,(]\s*)?(?:kurs|@)\s*:?\s*(\d+[.,]\d+))?(?:[.;)]|$)',
                       t, re.I)
        if not mt or len(t) > 400:
            continue
        typ_raw = mt.group(1).strip()
        if typ_raw.lower() in widziane:
            continue
        k = W.kurs(mt.group(2)) if mt.group(2) else None
        if k is None:
            mk = re.search(r'(?:kurs\w*|@)\s*:?\s*(\d+[.,]\d+)', t, re.I)
            k = W.kurs(mk.group(1)) if mk else None
        r = W.wiersz(ZRODLO, autor, h, a, None, start, typ_raw, k)
        if r:
            widziane.add(typ_raw.lower())
            wynik.append(r)
    return wynik
