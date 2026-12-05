"""OLBG (olbg.com/betting-tips/...) – konsensus typerów społeczności OLBG.

Dane bierzemy z danych SvelteKit osadzonych w stronie (kit.start(..., data: [..., {type:"data",data:{tips:[...]}}])).
Każdy wpis = jedna selekcja z liczbą typerów: win_tips (ilu typuje TĘ selekcję) / win_tips_count (ilu typuje
w tym rynku), confidence = procent. Strona „Best tips” zawiera też inne sporty – oznaczamy pole sport.
"""
import re
import datetime as dt

ZRODLO = 'olbg'

SPORTY = {
    'Football': 'pilka', 'Tennis': 'tenis', 'Basketball': 'kosz', 'Horse_Racing': 'wyscigi_konne',
    'Greyhound_Racing': 'charty', 'Rugby_Union': 'rugby', 'Rugby_League': 'rugby', 'American_Football': 'futbol_am',
    'Boxing': 'boks', 'MMA': 'mma', 'UFC': 'mma', 'Motor_Racing': 'motor', 'Cricket': 'krykiet', 'Golf': 'golf',
    'Darts': 'darts', 'Snooker': 'snooker', 'Ice_Hockey': 'hokej', 'Baseball': 'baseball', 'Handball': 'reczna',
    'Volleyball': 'siatka', 'Cycling': 'kolarstwo', 'Esports': 'esport',
}
SPORT_ID = {1: 'pilka', 2: 'wyscigi_konne'}


# ------------------------------------------------------------------ mini‑parser literałów JS (devalue/SvelteKit)
class _JS:
    def __init__(self, s, i=0):
        self.s, self.i = s, i

    def ws(self):
        s, n = self.s, len(self.s)
        while self.i < n and s[self.i] in ' \t\r\n':
            self.i += 1

    def val(self):
        self.ws()
        c = self.s[self.i]
        if c == '{':
            return self.obj()
        if c == '[':
            return self.arr()
        if c in '"\'':
            return self.string()
        m = re.compile(r'-?(?:\d+\.?\d*(?:e[+-]?\d+)?|\.\d+)', re.I).match(self.s, self.i)
        if m:
            self.i = m.end()
            t = m.group(0)
            return float(t) if any(ch in t for ch in '.eE') else int(t)
        for lit, v in (('void 0', None), ('undefined', None), ('null', None), ('true', True), ('false', False),
                       ('NaN', None), ('Infinity', None), ('-Infinity', None)):
            if self.s.startswith(lit, self.i):
                self.i += len(lit)
                return v
        # nieznane wyrażenie (np. new Date(...)) – pomiń do , } ]
        depth = 0
        while self.i < len(self.s):
            ch = self.s[self.i]
            if ch in '([{':
                depth += 1
            elif ch in ')]}':
                if depth == 0:
                    break
                depth -= 1
            elif ch == ',' and depth == 0:
                break
            elif ch in '"\'':
                self.string()
                continue
            self.i += 1
        return None

    def string(self):
        q = self.s[self.i]
        self.i += 1
        out = []
        s = self.s
        while True:
            c = s[self.i]
            if c == '\\':
                n = s[self.i + 1]
                if n == 'u':
                    out.append(chr(int(s[self.i + 2:self.i + 6], 16)))
                    self.i += 6
                    continue
                out.append({'n': '\n', 't': '\t', 'r': '\r', 'b': '\b', 'f': '\f'}.get(n, n))
                self.i += 2
                continue
            if c == q:
                self.i += 1
                return ''.join(out)
            out.append(c)
            self.i += 1

    def key(self):
        self.ws()
        c = self.s[self.i]
        if c in '"\'':
            return self.string()
        m = re.compile(r'[A-Za-z0-9_$]+').match(self.s, self.i)
        self.i = m.end()
        return m.group(0)

    def obj(self):
        self.i += 1
        d = {}
        while True:
            self.ws()
            if self.s[self.i] == '}':
                self.i += 1
                return d
            k = self.key()
            self.ws()
            self.i += 1  # ':'
            d[k] = self.val()
            self.ws()
            if self.s[self.i] == ',':
                self.i += 1

    def arr(self):
        self.i += 1
        a = []
        while True:
            self.ws()
            if self.s[self.i] == ']':
                self.i += 1
                return a
            a.append(self.val())
            self.ws()
            if self.s[self.i] == ',':
                self.i += 1


def _tipy_z_html(html):
    m = re.search(r'\{type:"data",data:\{tips:\[', html)
    if not m:
        return []
    p = _JS(html, m.end() - 1)
    return p.arr()


def _start(ts):
    try:
        ts = int(ts)
        try:
            from zoneinfo import ZoneInfo
            return dt.datetime.fromtimestamp(ts, ZoneInfo('Europe/Warsaw')).strftime('%Y-%m-%d %H:%M')
        except Exception:
            return dt.datetime.utcfromtimestamp(ts + 3600).strftime('%Y-%m-%d %H:%M')
    except Exception:
        return None


def _f(x):
    try:
        x = float(x)
        return x if x > 1.0 else None
    except Exception:
        return None


def _norm(s):
    return re.sub(r'[^a-z0-9]', '', (s or '').lower())


def _typ(sel, rynek, h, a):
    sel = (sel or '').strip()
    r = (rynek or '').lower()
    ns = _norm(sel)
    if r in ('full time result', 'match result', 'match betting', '1x2', 'match odds', 'win match', 'to win',
             'money line', 'moneyline', 'win fight'):
        if ns == 'draw':
            return 'X'
        if h and ns == _norm(h):
            return '1'
        if a and ns == _norm(a):
            return '2'
        return None
    if r in ('double chance',):
        if h and a:
            nh, na = _norm(h), _norm(a)
            if nh in ns and na in ns:
                return '12'
            if nh in ns and 'draw' in ns:
                return '1X'
            if na in ns and 'draw' in ns:
                return 'X2'
        return None
    if r in ('both teams to score', 'btts'):
        return {'yes': 'BTTS Tak', 'no': 'BTTS Nie'}.get(ns)
    if r in ('total goals', 'over/under', 'total goals over/under', 'goals over/under'):
        m = re.match(r'(over|under)\s*(\d+(?:\.\d+)?)', sel, re.I)
        if m:
            ln = float(m.group(2))
            if ln in (1.5, 2.5, 3.5):
                return f'{m.group(1).capitalize()} {ln:.1f}'
    return None


def _wynik(sel, rynek, h, a):
    if (rynek or '').lower() != 'correct score':
        return None
    m = re.search(r'(\d+)\s*[-:]\s*(\d+)', sel or '')
    if not m:
        return None
    x, y = int(m.group(1)), int(m.group(2))
    s = (sel or '').lower()
    # OLBG: "Leeds 2-1" (wygrana Leeds), "Draw #1-1"; wynik zwycięzcy podany jako pierwszy
    if a and _norm(a) and _norm(a) in _norm(s) and not (h and _norm(h) in _norm(s)):
        x, y = min(x, y), max(x, y)
    elif h and _norm(h) and _norm(h) in _norm(s):
        x, y = max(x, y), min(x, y)
    return f'{x}:{y}'


def parse(html: str, data: str) -> list:
    out = []
    try:
        tips = _tipy_z_html(html or '')
    except Exception:
        return []
    for t in tips:
        try:
            if not isinstance(t, dict):
                continue
            ev = (t.get('event_name_alias') or '').strip()
            cat = re.match(r'/betting-tips/([^/]+)/', t.get('categoryUrl') or '')
            sport = SPORTY.get(cat.group(1)) if cat else None
            if not sport and cat:
                sport = cat.group(1).lower()
            if not sport:
                sport = SPORT_ID.get(t.get('vc_sport_id'))
            h = a = None
            if ' v ' in ev:
                h, a = [x.strip() for x in ev.split(' v ', 1)]
            elif ' @ ' in ev:  # sporty USA: gość @ gospodarz
                a, h = [x.strip() for x in ev.split(' @ ', 1)]
            elif ' vs ' in ev.lower():
                h, a = [x.strip() for x in re.split(r'\s+vs\.?\s+', ev, 1, flags=re.I)]
            rynek = t.get('market_alias') or ''
            sel = t.get('selection') or ''
            if not h:
                # wyścigi / zakłady długoterminowe: zachowaj nazwę wydarzenia w h
                h = ev or None
            win = t.get('win_tips')
            cnt = t.get('win_tips_count')
            conf = t.get('confidence')
            proc = None
            if isinstance(conf, (int, float)) and 0 < conf <= 100:
                proc = round(conf / 100.0, 3)
            elif isinstance(win, int) and isinstance(cnt, int) and cnt > 0:
                proc = round(win / cnt, 3)
            ile = win if isinstance(win, int) and win > 0 else None
            if ile is None:
                for k in ('nap_tips', 'ew_tips'):
                    if isinstance(t.get(k), int) and t.get(k) > 0:
                        ile = t.get(k)
                        break
            row = {
                'zrodlo': ZRODLO,
                'typer': None,
                'h': h, 'a': a,
                'liga': t.get('menu_league') or None,
                'start': _start(t.get('event_start_unix_timestamp')),
                'typ': _typ(sel, rynek, h, a) if a else None,
                'typ_raw': f'{rynek}: {sel}' if rynek else sel,
                'kurs': _f(t.get('odds')),
                'proc': proc,
                'ile_typerow': ile,
                'wynik_przewidywany': _wynik(sel, rynek, h, a),
                'sport': sport,
                # dodatkowe (przydatne do oceny konsensusu)
                'ile_w_rynku': cnt if isinstance(cnt, int) else None,
                'eksperci': t.get('experts_count') if isinstance(t.get('experts_count'), int) else None,
                'gwiazdki': t.get('stars_rating') if isinstance(t.get('stars_rating'), int) else None,
                'rynek': rynek or None,
            }
            out.append(row)
        except Exception:
            continue
    return out
