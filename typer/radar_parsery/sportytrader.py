"""sportytrader.com/en/betting-tips/football/ – karty typów ekspertów SportyTrader (bez nazwiska autora na liście):
data „5 Dec 2026, 13:30” (strona renderowana przeglądarką z polskiego serwera → czas Europe/Warsaw), „England -
Premier League”, gospodarz/gość, „Chelsea vs Liverpool Prediction”, typ („BTTS”, „Under 2.5 goals”, „Newcastle
wins”…), kurs. Strona za Cloudflare – archiwum zapisuje ją przeglądarką. Pliki sportytrader_1/2 w próbkach to JS.
Dodatkowe pola: sport='pilka', link.
"""
import re

try:
    from . import _pl_wspolne as W
except ImportError:
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _pl_wspolne as W

ZRODLO = 'sportytrader'


def parse(html, data):
    try:
        return _parse(html, data)
    except Exception:
        return []


def _parse(html, data):
    if 'tips.our.tip.card' not in html and 'betting-tips' not in html:
        return []
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'lxml')
    url = W.radar_url(html) or ''
    sport_strony = 'pilka' if ('/football' in url or 'Football Predictions' in html[:200000]) else None
    wynik, widziane = [], set()
    for card in soup.select('div.card'):
        try:
            tip_a = card.select_one('a[data-trans^="tips.our.tip.card"]')
            if not tip_a:
                continue
            p = tip_a.find_next_sibling('p')
            typ_raw = W.czysc(p.get_text(' ', strip=True)) if p else None
            if not typ_raw:
                continue
            ps = [W.czysc(x.get_text(' ', strip=True)) for x in card.select('div.col-span-7 p')]
            start = W.data_z_tekstu(ps[0], data) if ps else None
            liga = None
            if len(ps) > 1:
                liga = ps[1]
            teams = card.select('a.clickandstop span.font-semibold') or card.select('span.font-semibold')
            if len(teams) >= 2:
                h, a = W.czysc(teams[0].get_text(' ', strip=True)), W.czysc(teams[1].get_text(' ', strip=True))
            else:
                m = re.match(r'(.+?)\s+vs\s+(.+?)\s+Prediction', tip_a.get_text(' ', strip=True))
                if not m:
                    continue
                h, a = m.group(1), m.group(2)
            k = None
            for sp in card.find_all('span'):
                if W.czysc(sp.get_text()) == 'Odds':
                    nx = sp.find_next_sibling('span')
                    k = W.kurs(nx.get_text(strip=True)) if nx else None
                    break
            link = tip_a.get('href')
            sport = sport_strony
            if liga and ' - ' in liga:
                kraj, liga2 = liga.split(' - ', 1)
                liga = liga2.strip() or liga
            if re.search(r'/(tennis|basketball|rugby|baseball|cricket|nba)/', link or ''):
                sport = None
            klucz = (h, a, typ_raw)
            if klucz in widziane:
                continue
            widziane.add(klucz)
            r = W.wiersz(ZRODLO, None, h, a, liga, start, typ_raw, k, sport=sport, link=link)
            if r:
                wynik.append(r)
        except Exception:
            continue
    return wynik
