"""PredictZ (predictz.com/predictions/ i /predictions/tomorrow/) – typ 1X2 z przewidywanym wynikiem.

Struktura: div.pttable (jedna na stronę) – w niej kolejno nagłówki lig div.pttrnh.ptttl (<h2>„England FA Cup Tips”)
i wiersze div.pttr.ptcnt = mecz:
div.ptmobh / div.ptmoba = gospodarz / gość, div.ptgame a = „Home v Away”, div.ptprd .ptpredboxsml = „Home 2-0” /
„Draw 1-1” / „Away 1-2”, trzy div.ptodds = kursy 1/X/2 (bet365) – kurs przypisujemy do wybranego wyniku.

Godzin meczów strona nie podaje – start = sama data. Datę bierzemy z <title> („... Today - Saturday, December 5th,
2026 ...”), a gdy jej brak: data migawki (+1 dzień dla strony „Tomorrow”). Brak procentów (proc=None).
"""
import re
import datetime as dt

try:
    from bs4 import BeautifulSoup
except Exception:  # pragma: no cover
    BeautifulSoup = None

ZRODLO = 'predictz'
MIES = {m: i for i, m in enumerate(['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august',
                                     'september', 'october', 'november', 'december'], 1)}


def _f(x):
    try:
        return float(str(x).replace(',', '.').strip())
    except Exception:
        return None


def _txt(el):
    return el.get_text(' ', strip=True) if el is not None else ''


def _dzien(soup, data):
    t = _txt(soup.title) if soup.title else ''
    m = re.search(r'([A-Za-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})', t)
    if m and m.group(1).lower() in MIES:
        try:
            return dt.date(int(m.group(3)), MIES[m.group(1).lower()], int(m.group(2))).isoformat()
        except Exception:
            pass
    try:
        d = dt.date.fromisoformat(data)
        if re.search(r'tomorrow', t, re.I):
            d += dt.timedelta(days=1)
        elif re.search(r'yesterday', t, re.I):
            d -= dt.timedelta(days=1)
        return d.isoformat()
    except Exception:
        return None


def parse(html, data):
    out = []
    try:
        if not html or BeautifulSoup is None:
            return []
        soup = BeautifulSoup(html, 'lxml')
        dzien = _dzien(soup, data)
        liga = None
        for row in soup.find_all(lambda t: t.name == 'div' and 'pttd' not in (t.get('class') or []) and
                                 (('pttr' in (t.get('class') or []) and 'ptcnt' in (t.get('class') or [])) or
                                  'ptttl' in (t.get('class') or []))):
            if 'ptttl' in (row.get('class') or []):
                liga = re.sub(r'\s+Tips$', '', _txt(row.find('h2'))).strip() or None
                continue
            try:
                h = _txt(row.select_one('.ptmobh'))
                a = _txt(row.select_one('.ptmoba'))
                if not h or not a:
                    g = _txt(row.select_one('.ptgame a'))
                    if ' v ' in g:
                        h, a = [x.strip() for x in g.split(' v ', 1)]
                raw = _txt(row.select_one('.ptprd .ptpredboxsml'))
                if not h or not a or not raw:
                    continue
                m = re.match(r'(Home|Draw|Away)\b\s*(?:(\d+)\s*-\s*(\d+))?', raw, re.I)
                typ = wynik = kurs = None
                if m:
                    typ = {'home': '1', 'draw': 'X', 'away': '2'}[m.group(1).lower()]
                    if m.group(2) is not None:
                        wynik = f'{m.group(2)}:{m.group(3)}'
                    odds = [_f(_txt(o)) for o in row.select('.ptodds')]
                    i = {'1': 0, 'X': 1, '2': 2}[typ]
                    if len(odds) >= 3 and odds[i] and odds[i] > 1:
                        kurs = odds[i]
                out.append(dict(zrodlo=ZRODLO, typer=None, h=h, a=a, liga=liga, start=dzien, typ=typ,
                                typ_raw=raw, kurs=kurs, proc=None, wynik_przewidywany=wynik))
            except Exception:
                continue
    except Exception:
        return out
    return out
