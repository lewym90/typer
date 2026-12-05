"""zagranie.com – artykuły „<A> – <B>: typy i kursy (d.m.rrrr)” (zagranie.com/typy/<slug>/) z ramką „Editorial Tip”
(div.bcb-atts data-atts="{'type':'Editorial Tip', 'operator':'superbet', 'tip_title':'Poniżej 2,5 gola w meczu',
'tip_odds':'1.95'}"); autor i dział ligi z JSON-LD (NewsArticle.author / articleSection).

Lista zagranie.com/typy/ ma tylko reklamowe karty „Typ Dnia” bez kursów i bez par drużyn (często nieaktualne)
→ z niej nic nie bierzemy; strona główna ma same linki. Godziny meczu artykuł nie podaje w strukturze → start = data.
Dodatkowe pola: sport, bukmacher, opublikowano.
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

ZRODLO = 'zagranie'
OGOLNE = {'piłka nożna', 'typy dnia', 'typy', 'tenis', 'koszykówka', 'hokej', 'siatkówka', 'mma', 'esport',
          'sporty zimowe', 'żużel', 'piłka ręczna', 'zapowiedzi', 'newsy'}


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
    if 'Editorial Tip' not in html and 'bcb-editorial-tip' not in html:
        return []
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'lxml')
    ld = _ld(soup)
    naglowek = _html.unescape(ld.get('headline') or '')
    if not naglowek:
        h1 = soup.find('h1')
        naglowek = h1.get_text(' ', strip=True) if h1 else ''
    naglowek = W.czysc(naglowek)
    m = re.match(r'(.+?):\s*(typy|typ|kursy|zapowiedź)', naglowek, re.I)
    h, a = W.rozdziel_mecz(m.group(1)) if m else (None, None)
    if not h:
        return []
    md = re.search(r'\((\d{1,2}\.\d{1,2}\.20\d\d)\)', naglowek)
    start = W.data_z_tekstu(md.group(1), data) if md else None
    autor = (ld.get('author') or {}).get('name') if isinstance(ld.get('author'), dict) else None
    sekcje = ld.get('articleSection') or []
    if isinstance(sekcje, str):
        sekcje = [sekcje]
    liga = next((s for s in sekcje if s.strip().lower() not in OGOLNE), None)
    sport = next((W.sport_z_tekstu(s) for s in sekcje if W.sport_z_tekstu(s)), None)
    opubl = (ld.get('datePublished') or '')[:16].replace('T', ' ') or None
    wynik, widziane = [], set()
    for div in soup.select('div.bcb-atts[data-atts]'):
        try:
            at = _html.unescape(div['data-atts'])
            if 'Editorial Tip' not in at:
                continue
            g = lambda k: (re.search(r"'" + k + r"'\s*:\s*'((?:[^'\\]|\\.)*)'", at) or [None, None])[1]
            typ_raw = g('tip_title')
            if not typ_raw:
                el = div.select_one('[class*="middle-tip"]')
                typ_raw = el.get_text(' ', strip=True) if el else None
            if not typ_raw:
                continue
            k = W.kurs(g('tip_odds'))
            if k is None:
                el = div.select_one('.bcb-odds')
                k = W.kurs(el.get_text(' ', strip=True)) if el else None
            if typ_raw in widziane:
                continue
            widziane.add(typ_raw)
            r = W.wiersz(ZRODLO, autor, h, a, liga, start, typ_raw, k, sport=sport, bukmacher=g('operator'),
                         opublikowano=opubl)
            if r:
                wynik.append(r)
        except Exception:
            continue
    return wynik
