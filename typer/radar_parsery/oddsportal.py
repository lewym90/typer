"""OddsPortal – /community/predictions/ („Top predictions”) i /community/ (top + „Last 5 Predictions” użytkowników).

Dwa rodzaje wierszy:
 1) konsensus społeczności (Top predictions): wyrenderowany DOM (strona z przeglądarki) – dla każdego meczu kursy
    i procent użytkowników na każdy wynik. Zwracamy 1 wiersz na mecz: typ = wynik z największym udziałem,
    proc = ten udział, typer=None, 'udzialy' = wszystkie udziały. Liczby typujących nie ma w DOM.
 2) pojedyncze typy użytkowników (feed na /community/): dane JSON w strumieniu RSC Next.js
    (self.__next_f → obiekt {"feed":…, "info":…, "userPredData":…}). Wybrany wynik = outcome z ParentPredictionID == null
    (zgodne z oznaczeniem PICK w DOM); userPredData daje liczbę typujących każdy wynik → ile_typerow i proc.
Strona pobrana zwykłym zapytaniem (bez przeglądarki) to pusta skorupa → [] (typy ładują się w JS).
Czas: DOM pokazuje czas przeglądarki serwera (Europe/Warsaw); JSON ma epoch UTC → przeliczamy na Warszawę.
"""
import re
import json
import datetime as dt

from ._wspolne_weryf import typ_z_tekstu, _norm  # noqa: F401

ZRODLO = 'oddsportal'

SPORTY = {'football': 'pilka', 'soccer': 'pilka', 'tennis': 'tenis', 'basketball': 'kosz', 'hockey': 'hokej',
          'baseball': 'baseball', 'american-football': 'futbol_am', 'handball': 'reczna', 'volleyball': 'siatka',
          'esports': 'esport', 'darts': 'darts', 'snooker': 'snooker', 'cricket': 'krykiet', 'mma': 'mma',
          'boxing': 'boks', 'rugby-union': 'rugby', 'rugby-league': 'rugby', 'futsal': 'futsal',
          'aussie-rules': 'futbol_aus', 'badminton': 'badminton', 'bandy': 'bandy', 'floorball': 'unihokej',
          'water-polo': 'pilka_wodna', 'table-tennis': 'tenis_stolowy'}

MIES = {'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6, 'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10,
        'nov': 11, 'dec': 12, 'sty': 1, 'lut': 2, 'kwi': 4, 'maj': 5, 'cze': 6, 'lip': 7, 'sie': 8, 'wrz': 9,
        'paź': 10, 'paz': 10, 'lis': 11, 'gru': 12}


def _warszawa(ts):
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.fromtimestamp(int(ts), ZoneInfo('Europe/Warsaw')).strftime('%Y-%m-%d %H:%M')
    except Exception:
        try:
            return (dt.datetime(1970, 1, 1) + dt.timedelta(seconds=int(ts) + 3600)).strftime('%Y-%m-%d %H:%M')
        except Exception:
            return None


def _data_z_tekstu(txt, data):
    try:
        ref = dt.date.fromisoformat(data[:10])
    except Exception:
        ref = None
    m = re.search(r'(Today|Dziś|Dzis|Tomorr?\.?|Tomorrow|Jut\.?|Jutro|Yesterday|Wczoraj|\d{1,2}\s+[A-Za-ząćęłńóśźżŹ]{3,}\.?)'
                  r'[,\s]+(\d{1,2}:\d{2})', txt or '')
    if not m:
        return None
    d, godz = m.group(1).lower(), m.group(2)
    if ref is None:
        return None
    if d.startswith(('today', 'dzi')):
        dd = ref
    elif d.startswith(('tom', 'jut')):
        dd = ref + dt.timedelta(days=1)
    elif d.startswith(('yes', 'wcz')):
        dd = ref - dt.timedelta(days=1)
    else:
        mm = re.match(r'(\d{1,2})\s+(\S{3})', d)
        if not mm or mm.group(2)[:3] not in MIES:
            return None
        dzien, mies = int(mm.group(1)), MIES[mm.group(2)[:3]]
        best = None
        for y in (ref.year - 1, ref.year, ref.year + 1):
            try:
                c = dt.date(y, mies, dzien)
            except ValueError:
                continue
            if best is None or abs((c - ref).days) < abs((best - ref).days):
                best = c
        dd = best
    if dd is None:
        return None
    return f'{dd.isoformat()} {int(godz.split(":")[0]):02d}:{godz.split(":")[1]}'


def _sport_z_url(href):
    m = re.search(r'(?:oddsportal\.com)?/(?:[a-z]{2}/)?([a-z-]+)/h2h/', href or '')
    if not m:
        return None
    s = m.group(1)
    return SPORTY.get(s, s)


_ETYK = {'1': '1', 'x': 'X', '2': '2', 'over': 'Over', 'under': 'Under', 'powyżej': 'Over', 'poniżej': 'Under',
         'yes': 'Tak', 'no': 'Nie', 'tak': 'Tak', 'nie': 'Nie', '1x': '1X', '12': '12', 'x2': 'X2'}


def _rynek_etykiety(rynek):
    r = (rynek or '').lower()
    if r.startswith('1x2'):
        return ['1', 'X', '2']
    if r.startswith(('o/u', 'p/p')):
        return ['Over', 'Under']
    if r.startswith(('btts', 'both')):
        return ['Tak', 'Nie']
    if r.startswith(('dc', 'double')):
        return ['1X', '12', 'X2']
    if r.startswith(('ah', 'home/away', 'dnb', 'draw no', 'eh')):
        return ['1', '2']
    return None


def _typ_norm(rynek, etyk, sport):
    r = (rynek or '').lower().strip()
    pelny = not re.search(r'\b(1st|2nd|half|ht|ot|set|quarter|period|połowa|1\. poł)\b', r) or sport != 'pilka'
    if r.startswith('1x2') and etyk in ('1', 'X', '2') and pelny:
        return etyk
    if r.startswith(('dc', 'double')) and etyk in ('1X', '12', 'X2') and pelny:
        return etyk
    if r.startswith(('btts', 'both')) and etyk in ('Tak', 'Nie') and pelny:
        return 'BTTS ' + etyk
    m = re.match(r'(?:o/u|p/p)\s*([\d.]+)\s*$', r)
    if m and etyk in ('Over', 'Under') and sport in ('pilka', None):
        ln = float(m.group(1))
        if ln in (1.5, 2.5, 3.5):
            return f'{etyk} {ln:.1f}'
    return None


# ------------------------------------------------------------------ 1) konsensus z DOM
def _dom(html, data):
    try:
        from bs4 import BeautifulSoup
    except Exception:
        return []
    out = []
    try:
        soup = BeautifulSoup(html, 'lxml')
    except Exception:
        try:
            soup = BeautifulSoup(html, 'html.parser')
        except Exception:
            return []
    for a in soup.select('a[href*="/h2h/"]'):
        try:
            r = a
            while r is not None and len(re.findall(r'\d%', r.get_text(' '))) < 2:
                r = r.parent
            if r is None:
                continue
            txt = ' '.join(r.get_text(' ', strip=True).split())
            if len(re.findall(r'/h2h/', str(r))) > 1:
                continue
            pick_row = bool(re.search(r'\bPICK\b|\bTYP\b', txt))
            names = [p.get_text(' ', strip=True) for p in a.find_all('p')
                     if 'truncate' in ' '.join(p.get('class') or [])]
            mk = a.find('span', class_='text-gray-dark')
            rynek = mk.get_text(' ', strip=True) if mk else None
            if len(names) < 2:
                at = ' '.join(a.get_text(' ', strip=True).split())
                if rynek and rynek in at:
                    at = at.split(rynek, 1)[1]
                if ' - ' in at:
                    names = [x.strip() for x in at.split(' - ', 1)]
            if len(names) < 2:
                continue
            h, aw = names[0], names[1]
            # część z kursami: tekst wiersza za nazwą gościa
            ogon = txt.split(aw, 1)[1] if aw in txt else txt
            wyn = re.findall(r'(?:(1X|X2|12|1|X|2|Over|Under|Powyżej|Poniżej|Yes|No|Tak|Nie)\s+)?(\d+\.\d+)\s+(\d{1,3})%(\s+(?:PICK|TYP))?',
                             ogon)
            if len(wyn) < 2:
                continue
            etyk = _rynek_etykiety(rynek)
            udz = []
            for i, (lab, kurs, pct, pk) in enumerate(wyn):
                e = _ETYK.get(lab.lower()) if lab else (etyk[i] if etyk and i < len(etyk) else str(i + 1))
                udz.append((e, float(kurs), int(pct) / 100.0, bool(pk.strip())))
            sport = _sport_z_url(a.get('href'))
            # liga: link /sport/kraj/liga/ w najbliższym przodku z jednym meczem
            liga = None
            p = r
            for _ in range(6):
                if p.parent is None or len(re.findall(r'/h2h/', str(p.parent))) > 1:
                    break
                p = p.parent
            for l in p.find_all('a', href=True):
                hp = re.sub(r'^https://www\.oddsportal\.com', '', l['href'])
                hp = re.sub(r'^/[a-z]{2}(?:-[a-z]{2})?/', '/', hp)
                m = re.match(r'^/([a-z-]{3,})/([a-z0-9-]+)/([a-z0-9-]+)/+$', hp)
                if m and 'h2h' not in hp:
                    liga = f'{m.group(2)}/{m.group(3)}'
                    if l.get_text(strip=True):
                        kraj = m.group(2).replace('-', ' ').title()
                        liga = f'{kraj}: {l.get_text(" ", strip=True)}'
                    break
            start = _data_z_tekstu(txt, data)
            if pick_row:
                wyb = [u for u in udz if u[3]]
                if not wyb:
                    continue
                e, kurs, pr, _ = wyb[0]
                typer = None
            else:
                e, kurs, pr, _ = max(udz, key=lambda u: u[2])
                typer = None
            ev = re.search(r'#([A-Za-z0-9]{6,10})', a.get('href') or '')
            out.append({
                'zrodlo': ZRODLO, 'typer': typer, 'h': h, 'a': aw, 'liga': liga, 'start': start,
                'typ': _typ_norm(rynek, e, sport), 'typ_raw': f'{rynek}: {e}' if rynek else e,
                'kurs': kurs if kurs and kurs > 1 else None, 'proc': pr, 'ile_typerow': None,
                'wynik_przewidywany': None, 'sport': sport,
                'udzialy': {u[0]: u[2] for u in udz}, 'rodzaj': 'typ_uzytkownika' if pick_row else 'konsensus',
                'event_id': ev.group(1) if ev else None,
            })
        except Exception:
            continue
    return out


# ------------------------------------------------------------------ 2) typy użytkowników z RSC
def _flight(html):
    parts = []
    for m in re.finditer(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)', html):
        try:
            parts.append(json.loads(m.group(1)))
        except Exception:
            pass
    return ''.join(parts)


def _feedy(s):
    dec = json.JSONDecoder()
    for m in re.finditer(r'(?:^|\n)[0-9a-f]+:(?=\{)', s):
        if '"feed"' not in s[m.end():m.end() + 40]:
            continue
        try:
            o, _ = dec.raw_decode(s, m.end())
        except Exception:
            continue
        d = o.get('d') if isinstance(o, dict) else None
        if isinstance(d, dict) and isinstance(d.get('feed'), dict) and isinstance(d.get('info'), dict):
            yield d


_OUT = {'home': '1', 'draw': 'X', 'away': '2', 'over': 'Over', 'under': 'Under', 'yes': 'Tak', 'no': 'Nie'}


def _feed(html):
    out = []
    try:
        s = _flight(html)
    except Exception:
        return []
    for d in _feedy(s):
        info = d.get('info') or {}
        upd = d.get('userPredData') or {}
        tot, cnt = upd.get('total') or {}, upd.get('count') or {}
        for f in d['feed'].values():
            try:
                if not isinstance(f, dict):
                    continue
                ev = info.get(str(f.get('SubjectUID')))
                us = info.get(str(f.get('OwnerUID'))) or {}
                if not isinstance(ev, dict) or not isinstance(ev.get('outcomes'), dict):
                    continue
                oc = ev['outcomes']
                wyb = [k for k, v in oc.items() if isinstance(v, dict) and v.get('ParentPredictionID') in (None, 0, '')]
                if len(wyb) != 1:
                    continue
                k = wyb[0]
                o = oc[k]
                e = _OUT.get(k.lower())
                if e is None:
                    kl = k.lower()
                    if 'home' in kl and 'draw' in kl:
                        e = '1X'
                    elif 'draw' in kl and 'away' in kl:
                        e = 'X2'
                    elif 'home' in kl and 'away' in kl:
                        e = '12'
                    else:
                        e = k
                sport = SPORTY.get(ev.get('sport-url-name'), ev.get('sport-url-name'))
                bt = ev.get('BettingTypeID')
                sc = ev.get('ScopeID')
                typ = None
                pelny = sc == 2 or (sc == 1 and sport != 'pilka')
                if pelny:
                    if bt == 1 and e in ('1', 'X', '2'):
                        typ = e
                    elif bt == 3 and e in ('1', '2') and sport != 'pilka':
                        typ = e
                    elif bt == 4 and e in ('1X', '12', 'X2'):
                        typ = e
                    elif bt == 13 and e in ('Tak', 'Nie'):
                        typ = 'BTTS ' + e
                    elif bt == 2 and e in ('Over', 'Under') and sport == 'pilka':
                        try:
                            ln = abs(float(ev.get('DoubleParameterAbsolute')))
                            if ln in (1.5, 2.5, 3.5):
                                typ = f'{e} {ln:.1f}'
                        except Exception:
                            pass
                n = cnt.get('E-' + str(o.get('idOutcome')))
                t = tot.get(ev.get('ukey'))
                kurs = None
                try:
                    kurs = float(o.get('Odds'))
                    if kurs <= 1:
                        kurs = None
                except Exception:
                    pass
                liga = ev.get('tournament-name')
                if liga and ev.get('country-name'):
                    liga = f"{ev['country-name']}: {liga}"
                out.append({
                    'zrodlo': ZRODLO, 'typer': us.get('Username'),
                    'h': ev.get('home-name'), 'a': ev.get('away-name'), 'liga': liga,
                    'start': _warszawa(ev.get('Time')) if ev.get('Time') else None,
                    'typ': typ, 'typ_raw': f"{ev.get('Bettype')}: {e}",
                    'kurs': kurs,
                    'proc': round(n / t, 3) if isinstance(n, int) and isinstance(t, int) and t > 0 else None,
                    'ile_typerow': n if isinstance(n, int) else None,
                    'wynik_przewidywany': None, 'sport': sport,
                    'rodzaj': 'typ_uzytkownika', 'event_id': ev.get('encodeEventId'),
                    'opublikowano': _warszawa(f.get('InsertTime')) if f.get('InsertTime') else None,
                    'roi_typera': us.get('Roi'), 'ile_w_rynku': t if isinstance(t, int) else None,
                })
            except Exception:
                continue
    return out


def parse(html: str, data: str) -> list:
    html = html or ''
    try:
        feed = _feed(html)
    except Exception:
        feed = []
    try:
        dom = _dom(html, data)
    except Exception:
        dom = []
    if feed:
        dom = [x for x in dom if x.get('rodzaj') != 'typ_uzytkownika']
    # konsensus: ten sam mecz może być w kilku blokach (top na /community/) – zostaw pierwszy
    seen, wynik = set(), []
    for x in dom + feed:
        k = (x.get('rodzaj'), x.get('typer'), x.get('event_id') or (x.get('h'), x.get('a')), x.get('typ_raw'))
        if k in seen:
            continue
        seen.add(k)
        wynik.append(x)
    return wynik
