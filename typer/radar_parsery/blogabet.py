"""blogabet – typy po zalogowaniu kontem właściciela (typer/blogabet.py zapisuje surowe/radar/blogabet/strona_*.html.gz).

Każdy typ: <li data-time="<publikacja unix>" class="block media _feedPick feed-pick" id="media-<id>"> z nazwą typera, jego
wynikiem w Blogabet („-7% (1560)” = yield i liczba typów), znaczkiem weryfikacji, meczem (h3), linią typu („… @ 1.854”),
stawką (10/10), bukmacherem i linią sportu („Football / Ita. Serie A / Kick off: 11 Dec 2026, 20:45” – strefa konta:
Europe/Warsaw). Bez logowania strony mówią „Please log in to view the tips.” → [].
"""
import re
import html as _html
import datetime as dt

ZRODLO = 'blogabet'
MIES = {m: i for i, m in enumerate(['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'], 1)}


def _txt(s):
    return re.sub(r'\s+', ' ', _html.unescape(re.sub(r'<[^>]+>', ' ', s or ''))).strip()


def _podobne(a, b):
    a, b = a.lower(), b.lower()
    return a in b or b in a or (a.split()[:1] == b.split()[:1] and len(a.split()[0]) > 3)


def _typ(linia, h, a):
    l = linia.split(' @ ')[0].strip(); ll = l.lower()
    m = re.match(r'^(over|under) (\d\.5) o/u \(ft\)$', ll)
    if m: return f"{m.group(1).capitalize()} {m.group(2)}"
    m = re.match(r'^(.*?) \((full time result|match odds)\)$', l, re.I) or re.match(r'^(.*?) 1x2 \(ft\)$', l, re.I)
    if m:
        k = m.group(1).strip()
        if k.lower() in ('draw', 'remis', 'x'): return 'X'
        if _podobne(k, h) and not _podobne(k, a): return '1'
        if _podobne(k, a) and not _podobne(k, h): return '2'
        return None
    m = re.match(r'^(.*?) \(double chance\)$', l, re.I)
    if m and '&' not in m.group(1):
        k = m.group(1).lower()
        if '/draw' in k or 'draw/' in k:
            t = k.replace('/draw', '').replace('draw/', '').strip()
            if _podobne(t, h): return '1X'
            if _podobne(t, a): return 'X2'
        elif '/' in k: return '12'
    if 'both teams to score' in ll or 'btts' in ll:
        if re.search(r'\byes\b', ll): return 'BTTS Tak'
        if re.search(r'\bno\b', ll): return 'BTTS Nie'
    return None


def _start(s):
    m = re.search(r'(\d{1,2}) (\w{3})\w* (\d{4}), (\d{1,2}):(\d{2})', s or '')
    if not m or m.group(2).lower() not in MIES: return None
    return f"{m.group(3)}-{MIES[m.group(2).lower()]:02d}-{int(m.group(1)):02d} {int(m.group(4)):02d}:{m.group(5)}"


def parse(html: str, data: str) -> list:
    out = []
    try:
        if not html or 'feed-pick' not in html: return []
        for m in re.finditer(r'<li data-time="(\d+)" class="[^"]*feed-pick[^"]*" id="media-(\d+)">(.*?)(?=<li data-time="|</ul>)', html, re.S):
            try:
                ts, pid, b = m.groups()
                typer = re.search(r'<a title="([^"]+)"', b); mecz = re.search(r'<h3>(.*?)</h3>', b, re.S)
                linia = re.search(r'class="pick-line">(.*?)</div>', b, re.S)
                if not (typer and mecz and linia): continue
                mecz_t = _txt(mecz.group(1)); linia_t = _txt(linia.group(1))
                if ' - ' not in mecz_t: continue
                h, a = [x.strip() for x in mecz_t.split(' - ', 1)]
                kurs = re.search(r'@\s*([\d.]+)', linia_t)
                info = re.search(r'class="u-dp data-info">(.*?)<br', b, re.S)
                rek = re.search(r'([+-]?\d+)%\s*\((\d+)\)', _txt(info.group(1))) if info else None
                sport = re.search(r'class="sport-line">(.*?)</div>', b, re.S); sport_t = _txt(sport.group(1)) if sport else ''
                cz = sport_t.split(' / ')
                stawka = re.search(r'label-default">(\d+)/10<', b)
                buk = re.search(r'href="https://blogabet.com/bookie/[^"]*"[^>]*>(.*?)</a>', b, re.S)
                out.append(dict(zrodlo=ZRODLO, typer=_html.unescape(typer.group(1)), h=h, a=a,
                                liga=cz[1].strip() if len(cz) > 2 else None, start=_start(sport_t),
                                typ=_typ(linia_t, h, a), typ_raw=linia_t, kurs=float(kurs.group(1)) if kurs else None, proc=None,
                                sport='pilka' if sport_t.lower().startswith('football') else (sport_t.split(' / ')[0].lower() or None),
                                stawka=int(stawka.group(1)) if stawka else None, bukmacher=_txt(buk.group(1)) if buk else None,
                                typer_yield=(int(rek.group(1)) / 100) if rek else None, typer_skutecznosc=None,
                                ile_w_rynku=int(rek.group(2)) if rek else None,      # tu: liczba typów typera w historii Blogabet
                                zweryfikowany='not verified' not in b, opublikowano=dt.datetime.utcfromtimestamp(int(ts)).strftime('%Y-%m-%d %H:%M'),
                                id=pid, wynik_przewidywany=None))
            except Exception: continue
    except Exception: return out
    return out
