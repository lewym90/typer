"""legalnibukmacherzy.pl/typy-bukmacherskie/ – typy graczy i redaktorów (li.c-pick): autor (link /typer/<id>/),
yield i skuteczność autora z ostatnich 30 dni, mecz, data „05.12 14:00”, sport (ikona), opis typu
(„Mecz: X wygra mecz”, „Powyżej 26.5 fauli” …), kurs, stawka n/10, analiza.

Strona za Cloudflare – archiwum zapisuje ją przeglądarką; widać pierwsze ~10 typów (reszta po „Wczytaj więcej”).
Dodatkowe pola: redaktor (True = redakcja, False = gracz), sport, stawka (1–10), typer_id, typer_yield, typer_skutecznosc (0–1), pick_id.
"""
import re

try:
    from . import _pl_wspolne as W
except ImportError:
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _pl_wspolne as W

ZRODLO = 'legalni'
SPORT_IKONA = {'pilka-nozna': 'pilka', 'tenis': 'tenis', 'koszykowka': 'kosz', 'siatkowka': 'siatka', 'hokej': 'hokej',
               'pilka-reczna': 'reczna', 'mma': 'mma', 'esport': 'esport', 'e-sport': 'esport', 'zuzel': 'zuzel',
               'skoki-narciarskie': 'skoki', 'darts': 'darts', 'snooker': 'snooker', 'boks': 'boks'}


def parse(html, data):
    try:
        return _parse(html, data)
    except Exception:
        return []


def _parse(html, data):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'lxml')
    wynik, widziane = [], set()
    for li in soup.select('li.c-pick'):
        try:
            pid = li.get('data-pick-id')
            if pid and pid in widziane:
                continue
            typer = None
            for autor in li.select('.c-pick__author a'):
                typer = W.czysc(autor.get_text(' ', strip=True))
                if typer:
                    redaktor = '/author/' in (autor.get('href') or '')
                    break
            else:
                redaktor = None
            typer_id = li.get('data-author-id')
            yld = li.select_one('.c-pick__yield')
            yld = W.czysc(yld.get_text(' ', strip=True)).replace('Yield:', '').strip() if yld else None
            sk = li.select_one('.c-pick__chart')
            skut = None
            if sk and sk.get('data-percentage'):
                try:
                    skut = float(sk['data-percentage']) / 100
                except ValueError:
                    pass
            uczest = li.select_one('.c-pick__participants')
            spans = [W.czysc(s.get_text(' ', strip=True)) for s in uczest.find_all('span')] if uczest else []
            if len(spans) >= 2:
                h, a = spans[0], spans[1]
            else:
                h, a = W.rozdziel_mecz(uczest.get_text(' ', strip=True) if uczest else '')
            if not h or not a:
                continue
            dt_el = li.select_one('.c-pick__date')
            start = W.data_z_tekstu(dt_el.get_text(' ', strip=True), data) if dt_el else None
            sport = None
            ik = li.select_one('img.c-pick__date__sport-icon')
            if ik and ik.get('src'):
                m = re.search(r'/([a-z\-]+)\.svg', ik['src'])
                if m:
                    sport = SPORT_IKONA.get(m.group(1), m.group(1))
            pick = li.select_one('.c-pick__pick')
            typ_raw = W.czysc(pick.get_text(' ', strip=True)) if pick else None
            odd = li.select_one('.c-pick__odd')
            k = W.kurs(odd.get_text(' ', strip=True)) if odd else None
            st = li.select_one('.c-pick__stake-label')
            stawka = None
            if st:
                m = re.search(r'(\d+)\s*/\s*10', st.get_text(' ', strip=True))
                stawka = int(m.group(1)) if m else None
            r = W.wiersz(ZRODLO, typer, h, a, None, start, typ_raw, k, sport=sport, stawka=stawka, typer_id=typer_id,
                         typer_yield=yld, typer_skutecznosc=skut, pick_id=pid,
                         redaktor=redaktor)
            if r:
                if pid:
                    widziane.add(pid)
                wynik.append(r)
        except Exception:
            continue
    return wynik
