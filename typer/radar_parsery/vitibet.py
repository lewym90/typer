"""Vitibet (vitibet.com, „quicktips” = Football predictions today; obsługuje też strony lig /football/tips/...).

Strona główna: div.livescore-matches[data-date] > div.livescore-league (h2 .league-title „England: Premier League”)
> a.livescore-match-row (data-sport='fotbal', data-status scheduled/live/finished):
  .local-time[data-time='2026-12-05T13:30:00+01:00'], .livescore-team-name ×2, .prob-item.pct-item (1/X/2 w %),
  .livescore-match-score-col .livescore-score-combined = przewidywany wynik '1-2',
  .livescore-match-circle-col .tip-indicator-circle = typ (1, X, 2, 1X, X2 …).
Wiersze bez typu (brak kółka, wynik '-') są pomijane.
Strona ligi: nagłówki dnia „📅 05.12.2026 Saturday”, potem a.upcoming-match-wrapper (.mc-team span ×2, .mc-time,
.mc-score '1 : 2', .tip-indicator-circle, .probs-box .prob-item '1:' '27%'); karty .match-card-modern to wyniki – pomijane.

Strefa czasu: Europe/Warsaw (data-time ma jawny offset +01:00/+02:00; przeliczamy na Europe/Warsaw).
proc = suma prawdopodobieństw wybranych wyników (np. 1X = p1 + pX). Kursów strona nie podaje (kurs=None).
Uwaga: archiwum ucina strony do 2 MB (vitibet_0 ma dokładnie 2 000 000 znaków) – ostatnie mecze dnia giną,
a ucięty wiersz na końcu jest pomijany.
"""
import re
import datetime as dt

try:
    from bs4 import BeautifulSoup
except Exception:  # pragma: no cover
    BeautifulSoup = None

try:
    from zoneinfo import ZoneInfo
    _PL = ZoneInfo('Europe/Warsaw')
except Exception:  # pragma: no cover
    _PL = None

ZRODLO = 'vitibet'
TYPY = {'1': '1', 'X': 'X', '2': '2', '1X': '1X', 'X1': '1X', '10': '1X', 'X2': 'X2', '2X': 'X2', '02': 'X2',
        '12': '12', '21': '12'}
SKLAD = {'1': '1', 'X': 'X', '2': '2', '1X': '1X', 'X2': 'X2', '12': '12'}


def _txt(el):
    return el.get_text(' ', strip=True) if el is not None else ''


def _proc(p, typ):
    if not typ or not p:
        return None
    s = 0.0
    for c in SKLAD.get(typ, ''):
        if p.get(c) is None:
            return None
        s += p[c]
    return round(s / 100.0, 4) if s else None


def _czas_iso(s):
    try:
        d = dt.datetime.fromisoformat(s.strip())
        if d.tzinfo is not None and _PL is not None:
            d = d.astimezone(_PL)
        return d.strftime('%Y-%m-%d %H:%M')
    except Exception:
        m = re.match(r'(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d)', s or '')
        return f'{m.group(1)} {m.group(2)}' if m else None


def _wynik(t):
    m = re.search(r'(\d+)\s*[-:]\s*(\d+)', t or '')
    return f'{m.group(1)}:{m.group(2)}' if m else None


def _rekord(h, a, liga, start, raw, p, wynik):
    typ = TYPY.get(raw.upper().replace(' ', ''))
    return dict(zrodlo=ZRODLO, typer=None, h=h, a=a, liga=liga, start=start, typ=typ, typ_raw=raw,
                kurs=None, proc=_proc(p, typ), wynik_przewidywany=wynik)


def _glowna(soup, data):
    out = []
    for blok in soup.select('div.livescore-matches'):
        dzien = blok.get('data-date') or data
        for lg in blok.select('div.livescore-league'):
            liga = _txt(lg.select_one('.league-title')) or _txt(lg.find('h2')) or None
            for row in lg.select('a.livescore-match-row'):
                try:
                    if (row.get('data-sport') or 'fotbal') != 'fotbal':
                        continue
                    circ = row.select_one('.livescore-match-circle-col .tip-indicator-circle') or \
                        row.select_one('.tip-indicator-circle')
                    raw = _txt(circ)
                    teams = [_txt(t) for t in row.select('.livescore-team-name')]
                    if not raw or len(teams) < 2 or not teams[0] or not teams[1]:
                        continue
                    lt = row.select_one('.local-time[data-time]')
                    start = _czas_iso(lt['data-time']) if lt is not None else None
                    if not start and dzien and re.match(r'\d{4}-\d\d-\d\d$', dzien):
                        start = dzien
                    p = {}
                    for it in row.select('.prob-item.pct-item'):
                        k = _txt(it.select_one('.prob-head')).rstrip(':').upper()
                        m = re.search(r'(\d+(?:\.\d+)?)\s*%', _txt(it.select_one('.prob-val')))
                        if k in ('1', 'X', '2') and m:
                            p[k] = float(m.group(1))
                    wynik = _wynik(_txt(row.select_one('.livescore-match-score-col .livescore-score-combined')))
                    out.append(_rekord(teams[0], teams[1], liga, start, raw, p, wynik))
                except Exception:
                    continue
    return out


DATA_RE = re.compile(r'(\d{2})\.(\d{2})\.(\d{4})')


def _ligowa(soup, data):
    out = []
    liga = None
    for lab in soup.select('.section-label'):
        m = re.search(r'Predictions:\s*(.+)$', _txt(lab))
        if m:
            liga = m.group(1).strip()
            break
    if not liga:
        h1 = _txt(soup.select_one('.league-header h1'))
        liga = h1 or None
    for card in soup.select('a.upcoming-match-wrapper'):
        try:
            if (card.get('data-sport') or 'fotbal') != 'fotbal':
                continue
            raw = _txt(card.select_one('.tip-indicator-circle'))
            teams = [_txt(t.find('span')) for t in card.select('.mc-team')]
            if not raw or len(teams) < 2 or not teams[0] or not teams[1]:
                continue
            dzien = None
            prev = card.find_previous(string=DATA_RE)
            if prev is not None:
                m = DATA_RE.search(prev)
                dzien = f'{m.group(3)}-{m.group(2)}-{m.group(1)}'
            czas = _txt(card.select_one('.mc-time'))
            start = None
            if dzien:
                start = f'{dzien} {int(czas[:-3]):02d}:{czas[-2:]}' if re.fullmatch(r'\d{1,2}:\d{2}', czas) else dzien
            p = {}
            for it in card.select('.probs-box .prob-item'):
                k = _txt(it.select_one('.prob-head')).rstrip(':').upper()
                m = re.search(r'(\d+(?:\.\d+)?)\s*%', _txt(it.select_one('.prob-val')))
                if k in ('1', 'X', '2') and m:
                    p[k] = float(m.group(1))
            out.append(_rekord(teams[0], teams[1], liga, start, raw, p, _wynik(_txt(card.select_one('.mc-score')))))
        except Exception:
            continue
    return out


def parse(html, data):
    try:
        if not html or BeautifulSoup is None:
            return []
        soup = BeautifulSoup(html, 'lxml')
        out = _glowna(soup, data)
        if not out:
            out = _ligowa(soup, data)
        return out
    except Exception:
        return []
