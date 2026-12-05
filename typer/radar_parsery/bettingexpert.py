"""bettingexpert (bettingexpert.com/tips, /football) – typy społeczności z ocenami typerów.

Strona to Next.js (app router): dane siedzą w strumieniu RSC `self.__next_f.push([1,"..."])`.
Sklejamy kawałki, dekodujemy linie `id:JSON` i zbieramy obiekty typów (mają klucze oneliner, slug, bet, match, user).
match.home/away = kolejność gospodarz/gość (slug eventu jest alfabetyczny – nie używać go do stron).
"""
import re
import json
import datetime as dt

ZRODLO = 'bettingexpert'

SPORTY = {'football': 'pilka', 'soccer': 'pilka', 'tennis': 'tenis', 'basketball': 'kosz', 'handball': 'reczna',
          'ice hockey': 'hokej', 'volleyball': 'siatka', 'american football': 'futbol_am', 'baseball': 'baseball',
          'counter strike': 'esport', 'boxing': 'boks', 'mixed martial arts': 'mma', 'darts': 'darts',
          'snooker': 'snooker', 'cricket': 'krykiet', 'rugby union': 'rugby', 'rugby league': 'rugby',
          'australian football': 'futbol_aus'}


from ._wspolne_weryf import typ_z_tekstu, _norm  # noqa: F401


def _flight(html):
    parts = []
    for m in re.finditer(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)', html):
        try:
            parts.append(json.loads(m.group(1)))
        except Exception:
            pass
    return ''.join(parts)


def _walk(o, acc):
    if isinstance(o, dict):
        if isinstance(o.get('oneliner'), str) and isinstance(o.get('match'), dict):
            acc.append(o)
        for v in o.values():
            _walk(v, acc)
    elif isinstance(o, list):
        for v in o:
            _walk(v, acc)


def _start(tm):
    try:
        d = (tm or {}).get('date')
        if not d:
            return None
        x = dt.datetime.strptime(d[:16], '%Y-%m-%d %H:%M')
        tz = (tm or {}).get('timezone') or 'Europe/Copenhagen'
        try:
            from zoneinfo import ZoneInfo
            x = x.replace(tzinfo=ZoneInfo(tz)).astimezone(ZoneInfo('Europe/Warsaw'))
        except Exception:
            pass
        return x.strftime('%Y-%m-%d %H:%M')
    except Exception:
        return None


def parse(html: str, data: str) -> list:
    out = []
    try:
        s = _flight(html or '')
        acc = []
        dec = json.JSONDecoder()
        for m in re.finditer(r'(?:^|\n)[0-9a-f]+:(?=[\[{])', s):
            try:
                o, _ = dec.raw_decode(s, m.end())
                _walk(o, acc)
            except Exception:
                continue
    except Exception:
        return []
    seen = set()
    for t in acc:
        try:
            key = t.get('guid') or t.get('slug')
            if key in seen:
                continue
            seen.add(key)
            if t.get('isDeleted'):
                continue
            mt = t.get('match') or {}
            h = ((mt.get('home') or {}).get('name') or '').strip() or None
            a = ((mt.get('away') or {}).get('name') or '').strip() or None
            if not (h and a) and mt.get('title') and '-' in mt['title']:
                h, a = [x.strip() for x in mt['title'].split('-', 1)]
            bet = t.get('bet') or {}
            kurs = bet.get('odds')
            kurs = float(kurs) if isinstance(kurs, (int, float)) and kurs > 1 else None
            tour = t.get('tournament') or {}
            liga = ((tour.get('template') or {}).get('name') or (tour.get('stage') or {}).get('name'))
            kraj = ((mt.get('country') or {}).get('name'))
            if liga and kraj and kraj.lower() not in liga.lower():
                liga = f'{kraj}: {liga}'
            sp = ((t.get('sport') or {}).get('name') or '').lower()
            sport = SPORTY.get(sp, sp or None)
            u = t.get('user') or {}
            raw = re.sub(r'\s+', ' ', t.get('oneliner') or '').strip()
            out.append({
                'zrodlo': ZRODLO,
                'typer': u.get('username') or u.get('name'),
                'h': h, 'a': a,
                'liga': liga,
                'start': _start(mt.get('time')),
                'typ': typ_z_tekstu(raw, h, a),
                'typ_raw': raw,
                'kurs': kurs,
                'proc': None,
                'ile_typerow': None,
                'wynik_przewidywany': None,
                'sport': sport,
                'opublikowano': ((t.get('created') or {}).get('date') or '')[:16] or None,  # UTC
                'id': t.get('tipId') or key,
            })
        except Exception:
            continue
    return out
