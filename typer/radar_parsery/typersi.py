"""typersi.pl – społeczność typerów: tabele typów z nazwą typera (link /typer/<id>/<nick>), godziną, bukmacherem,
meczem, typem, (stawką), kursem i kolumną WYNIK (sport przed meczem / wynik po meczu).

Obsługiwane strony: główna (sekcje „Typy najlepszej piątki…”, „…najskuteczniejszych typerów”, „Typy na dziś”),
/jutro/tomorrow, /wczoraj/yesterday, /pozostali/remainder oraz profil typera /typer/<id>/<nick> (kolumna DZIEŃ =
dzień miesiąca). Liga nie jest podawana (czasem sufiks kraju „/ESP” w nazwie meczu → pole kraj).
Ten sam typ bywa w kilku sekcjach – zwracamy go raz (pole sekcja = pierwsza sekcja).
Dodatkowe pola: bukmacher, stawka, wynik_koncowy (gdy mecz już rozliczony), sekcja, typer_id.
"""
import re
import datetime as dt

try:
    from . import _pl_wspolne as W
except ImportError:  # wczytanie pliku poza pakietem
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _pl_wspolne as W

ZRODLO = 'typersi'


def _przesuniecie(soup, html):
    url = (W.radar_url(html) or '').lower()
    if '/wczoraj' in url or 'yesterday' in url:
        return -1
    if '/jutro' in url or 'tomorrow' in url:
        return 1
    h2 = ' | '.join(x.get_text(' ', strip=True).lower() for x in soup.find_all('h2'))
    tytul = (soup.title.get_text(' ', strip=True).lower() if soup.title else '')
    if 'typy wczorajsze' in h2 or 'wczorajsze typy' in tytul:
        return -1
    if 'typy na jutro' in h2 or tytul.startswith('typy bukmacherskie na jutro'):
        return 1
    return 0


def _dzien_z_kolumny(dzien, d0):
    """Kolumna DZIEŃ na profilu = dzień miesiąca; bierzemy najbliższą datę z okna [-31, +7] dni."""
    try:
        n = int(dzien)
    except (TypeError, ValueError):
        return None
    cands = [d0 + dt.timedelta(days=k) for k in range(-31, 8) if (d0 + dt.timedelta(days=k)).day == n]
    return min(cands, key=lambda x: abs((x - d0).days)) if cands else None


def parse(html, data):
    try:
        return _parse(html, data)
    except Exception:
        return []


def _parse(html, data):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'lxml')
    d0 = W._d(data)
    dzien_strony = d0 + dt.timedelta(days=_przesuniecie(soup, html))
    wynik, widziane = [], set()
    for tab in soup.find_all('table'):
        naglowki = [W.czysc(th.get_text(' ', strip=True)).upper() for th in tab.find_all('th')]
        if not any('SPOTKANIE' in x for x in naglowki) or 'TYP' not in naglowki:
            continue
        idx = {n: i for i, n in enumerate(naglowki)}
        h2 = tab.find_previous('h2')
        sekcja = W.czysc(h2.get_text(' ', strip=True)) if h2 else None
        typer_strony = None
        if 'TYPER' not in idx and sekcja and sekcja.lower().startswith('typy '):
            typer_strony = sekcja[5:].strip()
        i_mecz = next(i for n, i in idx.items() if 'SPOTKANIE' in n)
        for tr in tab.find_all('tr'):
            tds = tr.find_all('td', recursive=False)
            if len(tds) != len(naglowki):
                continue
            try:
                kom = lambda n: W.czysc(tds[idx[n]].get_text(' ', strip=True)) if n in idx else None
                typer, typer_id = typer_strony, None
                if 'TYPER' in idx:
                    a = tds[idx['TYPER']].find('a', href=True)
                    typer = W.czysc((a or tds[idx['TYPER']]).get_text(' ', strip=True))
                    if a:
                        m = re.search(r'/typer/(\d+)/', a['href'])
                        typer_id = m.group(1) if m else None
                mecz = W.czysc(tds[i_mecz].get_text(' ', strip=True))
                kraj = None
                m = re.search(r'\s/([A-Z]{2,4})\s*$', mecz)
                if m:
                    kraj, mecz = m.group(1), mecz[:m.start()].strip()
                h, a_ = W.rozdziel_mecz(mecz)
                if not h:
                    continue
                typ_raw = kom('TYP')
                if not typ_raw:
                    continue
                godz = W.godzina(kom('GODZ') or '')
                if 'DZIEŃ' in idx or 'DZIEN' in idx:
                    d = _dzien_z_kolumny(kom('DZIEŃ') if 'DZIEŃ' in idx else kom('DZIEN'), d0)
                else:
                    d = dzien_strony
                start = W.start_str(d, godz)
                bk = None
                if 'BUKMACHER' in idx:
                    img = tds[idx['BUKMACHER']].find('img')
                    bk = (img.get('title') or (img.get('alt') or '').replace('logo ', '')) if img else None
                w_kol = kom('WYNIK') or ''
                wynik_konc, sport = None, None
                m = re.fullmatch(r'(\d+)\s*:\s*(\d+)', w_kol)
                if m:
                    wynik_konc = f'{m.group(1)}:{m.group(2)}'
                else:
                    sport = W.sport_z_tekstu(w_kol)
                stawka = W.kurs(kom('STAWKA')) if 'STAWKA' in idx else None
                klucz = (typer, h, a_, typ_raw.lower(), start)
                if klucz in widziane:
                    continue
                widziane.add(klucz)
                r = W.wiersz(ZRODLO, typer, h, a_, None, start, typ_raw, W.kurs(kom('KURS')),
                             sport=sport, bukmacher=W.czysc(bk) or None, stawka=stawka, wynik_koncowy=wynik_konc,
                             sekcja=sekcja, typer_id=typer_id, kraj=kraj)
                if r:
                    wynik.append(r)
            except Exception:
                continue
    return wynik
