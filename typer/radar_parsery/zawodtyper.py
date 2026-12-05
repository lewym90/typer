"""zawodtyper.pl – „Typy Dnia” (zawodtyper.pl/typy-dnia-<d>-<miesiąc>-<dzień tyg>/): największa polska społeczność –
~80–150 typów dziennie, każdy z autorem (link /typer/<id>, skuteczność 30 dni), dyscypliną, godziną, bukmacherem,
wydarzeniem („RB Lipsk - FSV Mainz (Bundesliga)”), typem, kursem i statusem (rate-won/lost/unchecked).

UWAGA: typy są renderowane skryptem (BettingTips) – w HTML ze zwykłego zapytania ich nie ma. Archiwum zapisuje
dziś tylko stronę główną zawodtyper.pl (requests), na której są wyłącznie linki („Typy Dnia - 5 grudnia (sobota)”,
„Chelsea - Liverpool Typy”) → parser zwraca []. Działa na stronie Typy Dnia wyrenderowanej przeglądarką.
Dodatkowe pola: sport, bukmacher, typer_id, typer_skutecznosc (0–1, 30 dni), rozliczenie (won/lost/unchecked), pick_id.
"""
import re

try:
    from . import _pl_wspolne as W
except ImportError:
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _pl_wspolne as W

ZRODLO = 'zawodtyper'


def parse(html, data):
    try:
        return _parse(html, data)
    except Exception:
        return []


def _parse(html, data):
    if 'id="type' not in html and "id='type" not in html:
        return []
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'lxml')
    # dzień typów z tytułu/H1 („Typy Dnia - 5 grudnia (sobota)”)
    dzien = None
    for el in [soup.find('h1'), soup.title]:
        if el:
            st = W.data_z_tekstu(el.get_text(' ', strip=True), data)
            if st:
                dzien = st[:10]
                break
    if not dzien:
        u = W.radar_url(html) or ''
        m = re.search(r'typy-dnia-(\d{1,2})-([a-ząćęłńóśźż]+)', u)
        if m:
            st = W.data_z_tekstu(f'{m.group(1)} {m.group(2)}', data)
            dzien = st[:10] if st else None
    wynik, widziane = [], set()
    for el in soup.find_all(id=re.compile(r'^type\d+$')):
        try:
            pid = el['id'][4:]
            if pid in widziane:
                continue
            g = lambda pref: soup.find(id=f'{pref}{pid}')
            mecz_el, rate_el = g('match-name'), g('rate')
            if not mecz_el:
                continue
            mecz = W.bez_emoji(mecz_el.get_text(' ', strip=True))
            liga = None
            m = re.search(r'\(([^()]{2,50})\)\s*$', mecz)
            if m:
                liga, mecz = m.group(1).strip(), mecz[:m.start()].strip()
            h, a = W.rozdziel_mecz(mecz)
            if not h:
                continue
            typ_raw = W.czysc(el.get_text(' ', strip=True))
            k = W.kurs(rate_el.get_text(' ', strip=True)) if rate_el else None
            godz = W.godzina(g('hour').get_text(' ', strip=True)) if g('hour') else None
            start = (f'{dzien} {godz}' if godz else dzien) if dzien else None
            disc = g('discipline')
            sport = W.sport_z_tekstu(disc.get_text(' ', strip=True)) if disc else None
            bk = g('bookmaker')
            bk = W.czysc(bk.get_text(' ', strip=True)) if bk else None
            rozl = None
            if rate_el and rate_el.parent is not None:
                m = re.search(r'rate-(won|lost|unchecked|returned|void)', ' '.join(rate_el.parent.get('class') or []))
                rozl = m.group(1) if m else None
            typer, typer_id, skut = None, None, None
            au = el.find_previous('a', attrs={'aria-label': re.compile(r'^Sprawdź profil')})
            if au:
                typer = W.czysc(au['aria-label'].replace('Sprawdź profil', '')) or W.czysc(au.get_text(' ', strip=True))
                m = re.search(r'/typer/(\d+)', au.get('href', ''))
                typer_id = m.group(1) if m else None
                p = au.find_next('p')
                if p:
                    m = re.match(r'\s*(\d{1,3})\s*%', p.get_text(' ', strip=True))
                    skut = int(m.group(1)) / 100 if m else None
            r = W.wiersz(ZRODLO, typer, h, a, liga, start, typ_raw, k, sport=sport, bukmacher=bk, typer_id=typer_id,
                         typer_skutecznosc=skut, rozliczenie=rozl, pick_id=pid)
            if r:
                widziane.add(pid)
                wynik.append(r)
        except Exception:
            continue
    return wynik
