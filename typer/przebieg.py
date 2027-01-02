"""Wersja 129 – PRZEBIEG MECZÓW: czytnik relacji ESPN, pamięć stylu gry drużyn, symulator minuta po minucie.
Rekord meczu: {id,d,l,hi,ai,h,a,gh,ga,p:[[minuta,±1]],s:[[gosp,gość]×CECHY]} – gole z 90 minut, s z relacji tekstowej i statystyk (None = brak)."""
import os, re, json, gzip, math, time, unicodedata, datetime as dt
import numpy as np

TU = os.path.dirname(os.path.abspath(__file__)); DANE = os.path.join(TU, 'przebieg_dane'); OUT = os.path.join(TU, '..', 'docs', 'data')
KAT = {'bliska': 'very close range|six yard box', 'srodek': 'centre of the box', 'bok_pola': '(?:left|right) side of the (?:box|six yard box)', 'zza': 'outside the box', 'daleko': 'more than|long range', 'kat': 'difficult angle', 'glowa': 'header',
       'rog': 'following a corner', 'wolny': 'free kick', 'stala': 'set piece', 'kontra': 'fast break', 'dosrodk': 'with a cross', 'prostop': 'through ball', 'glowka_as': 'headed pass', 'asysta': 'assisted by'}
KATR = [re.compile(v) for v in KAT.values()]
STRZAL = re.compile(r'^(?:attempt|goal!|penalty (?:saved|missed)|.*hits the (?:bar|left post|right post|post))')
SK = ['xg', 'xop', 'pole', 'cel', 'duza', 'strz', 'x_rem', 'x_prow', 'x_przeg', 'x_p1', 'x_kon']
ST = ['possessionPct', 'wonCorners', 'totalShots', 'shotsOnTarget', 'foulsCommitted', 'yellowCards', 'totalPasses', 'totalCrosses', 'totalLongBalls', 'interceptions', 'saves']
CECHY = SK + ST
KOBIETY = re.compile(r'(?i)women|femen|vrouwen|frauen|féminine|friendl|\bu-?\d\d\b|youth|reserve|nwsl|ncaa|w-league|\bliga f\b|\(w\)|-u\d\d|shebelieves')
_XG = None


def xg(teksty):
    """Jakość okazji 0–1 z opisów strzałów (małe litery)."""
    global _XG
    if _XG is None:
        import lightgbm as lgb
        with gzip.open(os.path.join(DANE, 'xg.txt.gz'), 'rt') as f: _XG = lgb.Booster(model_str=f.read())
    if not teksty: return []
    X = np.array([[1 if r.search(t) else 0 for r in KATR] for t in teksty], float); p = _XG.predict(X)
    return [0.78 if (t.startswith('penalty') or 'converts the penalty' in t) else float(q) for t, q in zip(teksty, p)]


def cechy_strzalow(S, gole):
    """S: [(minuta, połowa, dom 0/1, tekst małymi)], gole: [[min, ±1]] → 11 par cech."""
    o = np.zeros((len(SK), 2)); X = xg([s[3] for s in S])
    for (m, pol, dom, t), x in zip(S, X):
        j = 0 if dom else 1; st = sum(z for a, z in gole if a < m - .01) * (1 if dom else -1)
        kar = t.startswith('penalty') or 'converts the penalty' in t
        w = [x, 0 if kar else x, float(any(KATR[i].search(t) for i in (0, 1, 2))), float('saved' in t or 'goal!' in t), float(x > .25), 1, x if st == 0 else 0, x if st > 0 else 0, x if st < 0 else 0, x if pol == 1 else 0, x if m > 75 else 0]
        o[:, j] += w
    return [[round(float(a), 3), round(float(b), 3)] for a, b in o]


# ---------------------------------------------------------------- kursy sprzed meczu z ESPN → oczekiwane gole (30.12.2026, lab/uczenie/kursy.py)
_SI = None


def _siatka():
    """Siatka Poissona: dla par (gole gosp., gole gościa) szanse 1, X, 2, BTTS i ponad daną linię."""
    global _SI
    if _SI is None:
        S = np.exp(np.linspace(math.log(.12), math.log(5), 130)); K = 13; po = np.exp(-S)[:, None] * S[:, None] ** np.arange(K) / np.array([math.factorial(k) for k in range(K)], float); a, b = np.meshgrid(range(K), range(K), indexing='ij'); f = lambda m: po @ m.astype(float) @ po.T
        lg = lambda q: np.log(np.clip(q, 1e-6, 1 - 1e-6) / (1 - np.clip(q, 1e-6, 1 - 1e-6))); p1, p2, px = f(a > b), f(a < b), f(a == b); go = {l: f(a + b > l) for l in (.5, 1.5, 2.5, 3.5, 4.5, 5.5)}
        _SI = dict(S=S, p1=p1, p2=p2, bt=np.outer(1 - np.exp(-S), 1 - np.exp(-S)), o25=go[2.5], r12=np.log(p1 / p2), lx=lg(px), lo={l: lg(v) for l, v in go.items()})
    return _SI


def kurs_gole(x):
    """Jeden bukmacher {ml: [1, X, 2], g: [linia, ponad, poniżej]} (kursy amerykańskie) → (log goli gosp., log goli gościa) albo None."""
    im = lambda a: None if a is None or abs(a) < 100 else 100 / (a + 100) if a > 0 else -a / (-a + 100)
    h, d, a = (im(v) for v in x['ml'])
    if h is None or a is None: return None
    s = h + a + (d or 0); G = _siatka()
    if d is not None and (not .97 < s < 1.25 or not .04 < d / s < .5): return None      # śmieci i kursy z trakcie meczu
    if d is None and not .55 < s < 1.05: return None
    e = (G['r12'] - math.log(h / a)) ** 2; ma = False; l, o, u = x['g']; o, u = im(o), im(u)
    if l in G['lo'] and o is not None and u is not None and .97 < o + u < 1.25: e = e + (G['lo'][l] - math.log(o / u)) ** 2; ma = True
    if d is not None: e = e + (.25 if ma else 1) * (G['lx'] - math.log(d / s / (1 - d / s))) ** 2
    elif not ma: return None
    i, j = np.unravel_index(np.argmin(e), e.shape); return (math.log(G['S'][i]), math.log(G['S'][j])) if e[i, j] < .3 else None


def rynek_gole(Q):
    """Mediana bukmacherów → [log goli gosp., log goli gościa] albo None."""
    v = [z for z in map(kurs_gole, Q) if z]; return [round(float(x), 4) for x in np.median(np.array(v), 0)] if v else None


def kursy_espn(L):
    """Pole odds/pickcenter z ESPN. „Bet 365” (2000), „bloomberg” (1006) i „Live Odds” to kursy z KOŃCÓWKI meczu – pomijane."""
    f = lambda x: float(x) if isinstance(x, (int, float)) else None; o = []
    for x in L or []:
        try:
            p = x.get('provider') or {}
            if str(p.get('id')) in ('2000', '1006') or 'live' in str(p.get('name')).lower(): continue
            o.append(dict(ml=[f((x.get(k) or {}).get('moneyLine')) for k in ('homeTeamOdds', 'drawOdds', 'awayTeamOdds')], g=[f(x.get(k)) for k in ('overUnder', 'overOdds', 'underOdds')]))
        except Exception: continue
    return o


def z_espn(s, zd=None):
    """Rekord z odpowiedzi ESPN summary (None, gdy mecz nieskończony albo gole się nie zgadzają)."""
    try:
        c = s['header']['competitions'][0]; dr = {x['homeAway']: x for x in c['competitors']}; H, A = dr['home'], dr['away']; ty = c['status']['type']
        if not ty.get('completed') or ty.get('state') != 'post': return None
        nz = str(ty.get('name')); dogr = any(x in nz for x in ('AET', 'PEN', 'EXTRA')); gh, ga = int(H['score']), int(A['score'])
        nh, na = H['team'].get('displayName'), A['team'].get('displayName'); hi, ai = str(H['team']['id']), str(A['team']['id'])
    except Exception: return None
    G = []; szcz = True
    for k in s.get('keyEvents') or []:
        if not k.get('scoringPlay') or k.get('shootout'): continue
        per = int((k.get('period') or {}).get('number') or 1)
        if per > 2: continue
        G.append([round(min(float((k.get('clock') or {}).get('value') or 0) / 60, 100), 1), 1 if str((k.get('team') or {}).get('id')) == hi else -1])
    G.sort(); g1, g2 = sum(z > 0 for _, z in G), sum(z < 0 for _, z in G)
    if dogr: gh, ga = (g1, g2) if (s.get('keyEvents') and g1 == g2) else (min(gh, ga),) * 2
    if (g1, g2) != (gh, ga): G = None; szcz = False
    S = []
    for q in s.get('commentary') or []:
        t = str(q.get('text') or '').lower()
        if not STRZAL.match(t) or t.startswith('own goal'): continue
        p = q.get('play') or {}; per = int((p.get('period') or {}).get('number') or 0); tm = (p.get('team') or {}).get('displayName')
        if tm not in (nh, na):
            u, v = t.rfind(f'({str(nh).lower()})'), t.rfind(f'({str(na).lower()})'); tm = nh if u > v else na if v > u else None
        if tm is None or per > 2 or p.get('shootout'): continue
        m = float((p.get('clock') or q.get('time') or {}).get('value') or 0) / 60; S.append((m, per or (1 if m <= 46 else 2), tm == nh, t))
    o = cechy_strzalow(S, G or []) if len(S) >= 4 else [[None, None]] * len(SK)
    B = {str((b.get('team') or {}).get('id')): {x['name']: x.get('displayValue') for x in b.get('statistics') or []} for b in (s.get('boxscore') or {}).get('teams') or []}
    f = lambda i, n: (lambda v: float(v) if v not in (None, '') else None)((B.get(i) or {}).get(n))
    try: ok = (f(hi, 'totalShots') or 0) + (f(ai, 'totalShots') or 0) > 0
    except Exception: ok = False
    for n in ST:
        try: o.append([f(hi, n), f(ai, n)] if ok and f(hi, n) is not None and f(ai, n) is not None else [None, None])
        except Exception: o.append([None, None])
    return dict(id=str(s['header'].get('id')), d=str(c.get('date'))[:16], l=str((s['header'].get('season') or {}).get('name') or ''), hi=hi, ai=ai, h=nh, a=na, gh=gh, ga=ga, p=G, s=o, k=rynek_gole(kursy_espn(s.get('odds') or s.get('pickcenter'))))


# ---------------------------------------------------------------- pamięć drużyn: wyniki + styl gry (używana tak samo w nauce i na żywo)
N = len(CECHY); LN = ('elo', 'at', 'df', 'gs', 'ga', 'gsf', 'gaf', 'bt', 'cs', 'fts', 'n', 'dni', 'bres')
NAZWY = [f'H_{k}' for k in LN] + [f'A_{k}' for k in LN] + ['lh', 'la', 'de', 'Lg', 'Lbt', 'Lx', 'Lh', 'nmin'] + \
        [f'{p}{c}' for p in ('ha_', 'hd_', 'aa_', 'ad_', 'oh_', 'oa_') for c in CECHY] + [f'{p}{c}' for p in ('hm_', 'am_') for c in ('p1', 'p1s', 'k', 'ks', 'pierw', 'odr', 'strata')] + ['nx', 'zag_h', 'zag_a', 'forma_xg_h', 'forma_xg_a', 'szcz_h', 'szcz_a']
SR = np.array([[1.5, 1.2], [1.4, 1.1], [7.6, 6.2], [4.4, 3.6], [1.5, 1.2], [13.2, 11], [.75, .6], [.35, .3], [.4, .3], [.65, .52], [.33, .26], [51, 49], [5.2, 4.4], [13, 10.8], [4.6, 3.8], [12, 12.2], [1.9, 2.1], [430, 415], [18, 15.5], [55, 55], [9, 9], [2.7, 3.1]])


class Pamiec:
    def __init__(s): s.T, s.L = {}, {}

    @staticmethod
    def _t(): return dict(w=[1500., 0., 0., 1.3, 1.3, 1.3, 1.3, .5, .3, .3, 0, None, 0.], a=np.zeros(N), d=np.zeros(N), n=np.zeros(N), m=[0.] * 7, z=[], f=0., q=0.)

    @staticmethod
    def _l(): return dict(g=[2.6, .5, .27, .44, .3, 0], s=SR.copy(), n=0)

    @staticmethod
    def _ocz(H, A, l):
        m = math.log(l[0] / 2); c = lambda x: math.exp(min(max(x, -2), 1.6)); return c(m + l[4] / 2 + H[1] - A[2]), c(m - l[4] / 2 + A[1] - H[2])

    def cechy(s, t, liga, hi, ai):
        """t = dzień (liczba dni). Zwraca wektor NAZWY z wiedzy sprzed meczu."""
        h, a, l = s.T.get(hi) or s._t(), s.T.get(ai) or s._t(), s.L.get(liga) or s._l(); H, A, g = h['w'], a['w'], l['g']; lh, la = s._ocz(H, A, g); o = []
        for w in (H, A): o += w[:11] + [60. if w[11] is None else min(t - w[11], 60.), w[12]]
        o += [lh, la, H[0] - A[0], g[0], g[1], g[2], g[3], min(H[10], A[10])]
        R = [h['a'], h['d'], a['a'], a['d'], l['s'][:, 0] + h['a'] + a['d'], l['s'][:, 1] + a['a'] + h['d']]
        zg = lambda q: sum(1 for x in q['z'] if t - x <= 14)
        return np.concatenate([o, *R, h['m'], a['m'], [min(h['n'][0], a['n'][0]), zg(h), zg(a), h['f'], a['f'], h['q'], a['q']]])

    def dodaj(s, t, r):
        liga, hi, ai, gh, ga = r['l'], r['hi'], r['ai'], r['gh'], r['ga']
        h, a, l = s.T.setdefault(hi, s._t()), s.T.setdefault(ai, s._t()), s.L.setdefault(liga, s._l()); H, A, g = h['w'], a['w'], l['g']; lh, la = s._ocz(H, A, g)
        z = 1. if gh > ga else .5 if gh == ga else 0.; e = 1 / (1 + 10 ** (-(H[0] - A[0] + 60) / 400)); x = 22 * (1 + .5 * math.log1p(abs(gh - ga))) * (z - e); H[0] += x; A[0] -= x
        g1, g2 = min(max(gh - lh, -3), 3), min(max(ga - la, -3), 3)
        for q, u, w in ((H, g1, g2), (A, g2, g1)): v = max(.035, .15 / (1 + q[10] / 3)); q[1] += v * u * .6; q[2] -= v * w * .6
        b = float(gh > 0 and ga > 0)
        for q, f, k in ((H, gh, ga), (A, ga, gh)):
            for c, vv, al in ((3, f, .08), (4, k, .08), (5, f, .25), (6, k, .25), (7, b, .09), (8, float(k == 0), .09), (9, float(f == 0), .09), (12, b - g[1], .09)): q[c] += al * (vv - q[c])
            q[10] += 1; q[11] = t
        al = .01 if g[5] > 100 else 1 / (g[5] + 12)
        for c, vv in ((0, gh + ga), (1, b), (2, float(gh == ga)), (3, float(gh > ga)), (4, min(max(gh - ga, -3), 3) * .6)): g[c] += al * (vv - g[c])
        g[5] += 1
        for q in (h, a): q['z'] = [x for x in q['z'] if t - x <= 21] + [t]
        S = r.get('s')
        if S:
            v = np.array(S, float); k = np.isfinite(v).all(1)
            if k.any():
                r1 = np.where(k, v[:, 0] - l['s'][:, 0] - h['a'] - a['d'], 0); r2 = np.where(k, v[:, 1] - l['s'][:, 1] - a['a'] - h['d'], 0)
                if k[0]:
                    for q, u, w, f, c in ((h, r1[0], r2[0], gh - v[0, 0], ga - v[0, 1]), (a, r2[0], r1[0], ga - v[0, 1], gh - v[0, 0])): q['f'] += .25 * (u - w - q['f']); q['q'] += .12 * (f - c - q['q'])
                lr = lambda q: np.maximum(.06, .3 / (1 + q['n'] / 3)) * k * .6; ah, aa = lr(h), lr(a)
                h['a'] = h['a'] + ah * r1; h['d'] = h['d'] + ah * r2; a['a'] = a['a'] + aa * r2; a['d'] = a['d'] + aa * r1; h['n'] = h['n'] + k; a['n'] = a['n'] + k
                l['n'] += 1; l['s'] = l['s'] + np.where(k[:, None], (v - l['s']) * max(.01, 1 / (l['n'] + 15)), 0)
        p = r.get('p')
        if p is not None and sum(x > 0 for _, x in p) == gh and sum(x < 0 for _, x in p) == ga:
            y = 0; mx = mn = 0
            for _, x in p: y += x; mx = max(mx, y); mn = min(mn, y)
            c = lambda f, w: float(sum(1 for m, x in p if f(m) and x == w)); P1, K1 = (lambda m: m <= 46), (lambda m: m > 75); f = p[0][1] if p else 0
            for q, w, od, stt in ((h, 1, float(mn < 0 and gh >= ga), float(mx > 0 and ga >= gh)), (a, -1, float(mx > 0 and ga >= gh), float(mn < 0 and gh >= ga))):
                for i, x in enumerate((c(P1, w), c(P1, -w), c(K1, w), c(K1, -w), f * w, od, stt)): q['m'][i] += .1 * (x - q['m'][i])

    def zapisz(s, plik, od=None):
        """od: drużyny niegrające od tego dnia pomijamy."""
        z = lambda v: [round(float(x), 3) for x in v]
        T = {k: dict(w=[None if x is None else round(float(x), 4) for x in q['w']], a=z(q['a']), d=z(q['d']), n=[int(x) for x in q['n']], m=z(q['m']), z=q['z'], f=round(q['f'], 3), q=round(q['q'], 3)) for k, q in s.T.items() if not od or (q['w'][11] or 0) >= od}
        with gzip.open(plik, 'wt', encoding='utf-8') as f: json.dump(dict(T=T, L={k: dict(g=z(q['g']), s=[z(x) for x in q['s']], n=q['n']) for k, q in s.L.items()}), f)

    def wczytaj(s, plik):
        with gzip.open(plik, 'rt', encoding='utf-8') as f: d = json.load(f)
        for q in d['T'].values():
            for k in 'adn': q[k] = np.array(q[k], float)
        for q in d['L'].values(): q['s'] = np.array(q['s'], float)
        s.T, s.L = d['T'], d['L']; return s


def dzien(t): return (dt.datetime.fromisoformat(t[:16]) - dt.datetime(2010, 1, 1)).total_seconds() / 86400

# ---------------------------------------------------------------- reprezentacje (2.01.2027, lab/uczenie/reprezentacje.py): kto naprawdę jest gospodarzem i wieloletnia siła kadr
ALIAS = {'china pr': 'china', 'usa': 'united states', 'usmnt': 'united states', 'ireland': 'republic of ireland', 'rep of ireland': 'republic of ireland', 'czechia': 'czech republic', 'turkiye': 'turkey', 'bosnia herzegovina': 'bosnia and herzegovina', 'bosnia': 'bosnia and herzegovina', 'korea republic': 'south korea', 'korea dpr': 'north korea', 'congo dr': 'dr congo',
         'democratic republic of congo': 'dr congo', 'dr of congo': 'dr congo', 'congo brazzaville': 'congo', 'republic of congo': 'congo', 'cote d ivoire': 'ivory coast', 'cape verde islands': 'cape verde', 'cabo verde': 'cape verde', 'macedonia': 'north macedonia', 'fyr macedonia': 'north macedonia', 'swaziland': 'eswatini', 'chinese taipei': 'taiwan', 'kyrgyz republic': 'kyrgyzstan', 'uae': 'united arab emirates',
         'hong kong china': 'hong kong', 'timor leste': 'timor leste', 'east timor': 'timor leste', 'st kitts and nevis': 'saint kitts and nevis', 'st lucia': 'saint lucia', 'st vincent and the grenadines': 'saint vincent and the grenadines', 'st vincent and grenadines': 'saint vincent and the grenadines', 'st martin': 'saint martin', 'sint maarten': 'sint maarten', 'us virgin islands': 'united states virgin islands', 'sao tome e principe': 'sao tome and principe', 'guinea bissau': 'guinea bissau',
         'the gambia': 'gambia', 'trinidad tobago': 'trinidad and tobago', 'antigua barbuda': 'antigua and barbuda', 'faeroe islands': 'faroe islands', 'palestinian territories': 'palestine', 'brunei darussalam': 'brunei', 'burma': 'myanmar', 'curacao': 'curacao', 'turks and caicos': 'turks and caicos islands', 'central african rep': 'central african republic', 'ir iran': 'iran'}
def stadion(c):
    """[miasto, kraj] stadionu z terminarza ESPN (pola bywają puste)."""
    q = (c.get('venue') or {}).get('address') or {}; return [str(q.get('city') or ''), str(q.get('country') or '')]


KADRY_URL = 'https://raw.githubusercontent.com/martj42/international_results/master/results.csv'          # CC0; od 1872 r., także sparingi
DK = ['gosp', 'nie_neutr', 'elo_h', 'elo_a', 'elo_roz', 'elo_p', 'gole_h', 'gole_a', 'gole_suma', 'gole_roz', 'p1', 'p2', 'obie', 'n365_h', 'n365_a', 'dni_h', 'dni_a', 'forma_h', 'forma_a']


def _nor(s): return ' '.join(''.join(c if c.isalnum() else ' ' for c in unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower().replace('&', ' and ')).split())


class Kadry:
    """Ocena reprezentacji: [elo, atak, strata obrony, ile meczów, ostatni dzień, forma wobec oczekiwań, dni ostatnich meczów]. Nauka: z CSV (mecze sprzed ≥ 2 dni); na żywo: stan z nauki + nowe wyniki z ESPN."""
    def __init__(s): s.T, s.do, s.m, s.I, s.j, s.P, s._n, s.NZ = {}, None, {}, [], 0, {}, {}, {}

    def kraj(s, x):
        if x not in s._n: n = _nor(x or ''); s._n[x] = s.NZ.get(n) or s.NZ.get(ALIAS.get(n, ''))
        return s._n[x]

    def csv(s, tekst):
        import csv, io
        for r in csv.DictReader(io.StringIO(tekst)):
            if r['home_score'].isdigit() and r['away_score'].isdigit(): s.I.append(((dt.date.fromisoformat(r['date'][:10]) - dt.date(2010, 1, 1)).days, r['home_team'], r['away_team'], int(r['home_score']), int(r['away_score']), r['neutral'].upper() != 'TRUE', r['tournament'] == 'Friendly')); s.m[_nor(r['city'])] = r['country'] if r['date'] >= '2005' else s.m.get(_nor(r['city']), r['country'])
        s.I.sort(key=lambda r: r[0]); s.do = s.I[-1][0]; s.NZ = {_nor(x): x for r in s.I for x in r[1:3]}; s._n = {}
        for r in s.I: s.P.setdefault(frozenset(r[1:3]), []).append(r)
        return s

    def dolicz(s, d):
        while s.j < len(s.I) and s.I[s.j][0] <= d: s.dodaj(s.I[s.j]); s.j += 1

    def t(s, k): return s.T.get(k) or [1500., 0., 0., 0, None, 0., []]

    def ocz(s, H, A, g):
        """g: 1 = pierwsza drużyna u siebie, 0 = boisko neutralne, −1 = u siebie gra druga."""
        c = lambda x: math.exp(min(max(x, -2.5), 2)); return c(.2 + .23 * g + H[1] - A[2]), c(.2 - .23 * g + A[1] - H[2]), 1 / (1 + 10 ** (-(H[0] - A[0] + 100 * g) / 400))

    def dodaj(s, r):
        d, h, a, gh, ga, g, fr = r; H, A = s.T.setdefault(h, s.t(h)), s.T.setdefault(a, s.t(a)); lh, la, e = s.ocz(H, A, int(g)); w = .8 if fr else 1.; z = 1. if gh > ga else .5 if gh == ga else 0.
        x = 30 * w * (1 + .5 * math.log1p(abs(gh - ga))) * (z - e); H[0] += x; A[0] -= x; c = lambda y: min(max(y, -3), 3); u, v = c(min(gh, 8) - lh), c(min(ga, 8) - la)
        for q, i, j, f in ((H, u, v, z - e), (A, v, u, e - z)): b = max(.06, .15 / (1 + q[3] / 3)) * w * .6; q[1] += b * i; q[2] -= b * j; q[3] += 1; q[4] = d; q[5] += .2 * (f - q[5]); q[6] = [y for y in q[6] if d - y <= 365] + [d]

    def gosp(s, h, a, d, v):
        """Kto gra u siebie: ze zbioru CSV (nauka) albo z kraju stadionu (ESPN). Nieznany stadion = neutralnie, brak informacji = None."""
        C = [r for r in s.P.get(frozenset((h, a)), []) if abs(r[0] - d) <= 1]
        if len(C) == 1: return 0 if not C[0][5] else 1 if C[0][1] == h else -1
        if not v: return None
        k = s.kraj(v[1]) if v[1] else s.kraj(s.m.get(_nor(v[0] or ''), '')); return 1 if k == h else -1 if k == a else 0

    def cechy(s, nh, na, d, v=None):
        h, a = s.kraj(nh), s.kraj(na); d = math.floor(d)
        if not h or not a: return [float('nan')] * len(DK)
        g = s.gosp(h, a, d, v); s.dolicz(d - 2); H, A = s.t(h), s.t(a)
        if g is None or H[3] < 10 or A[3] < 10: return [float('nan')] * len(DK)
        lh, la, e = s.ocz(H, A, g); F = [np.array([m ** k * math.exp(-m) / math.factorial(k) for k in range(9)]) for m in (lh, la)]; M = np.outer(*F)
        return [g, abs(g), H[0], A[0], H[0] - A[0], e, lh, la, lh + la, math.log(lh / la), np.tril(M, -1).sum(), np.triu(M, 1).sum(), (1 - math.exp(-lh)) * (1 - math.exp(-la)), sum(d - y <= 365 for y in H[6]), sum(d - y <= 365 for y in A[6]), min(d - H[4], 400), min(d - A[4], 400), H[5], A[5]]

    def espn(s, d, r):
        """Nowy wynik z ESPN – tylko mecze, których nie było jeszcze w CSV z ostatniej nauki."""
        h, a = s.kraj(r.get('h')), s.kraj(r.get('a')); d = math.floor(d)
        if h and a and s.do is not None and d > s.do: s.dodaj((d, h, a, r['gh'], r['ga'], s.gosp(h, a, d, r.get('v')) or 0, False))

    def stan(s):
        s.dolicz(10 ** 6); return dict(T={k: [round(x, 4) if isinstance(x, float) else x for x in q] for k, q in s.T.items()}, do=s.do, m=s.m)

    def ze_stanu(s, d):
        s.T, s.do, s.m = d.get('T', {}), d.get('do'), d.get('m', {}); s.NZ = {_nor(x): x for x in s.T}; s._n = {}; return s


# ---------------------------------------------------------------- wersja 130: dodatkowa wiedza (każda grupa sprawdzona osobno – lab/uczenie/nowe.py, pog2.py, fifa.py)
DOD = ['godz', 'dzien', 'mies', 'b_n', 'b_roz', 'b_gole', 'b_obie'] + ['t_pozh', 't_poza', 't_pkth', 't_pkta', 't_zost', 't_lidh', 't_lida', 't_spadh', 't_spada', 't_puch', 't_puca'] + \
      ['dh_gs', 'dh_ga', 'dh_w', 'dh_n', 'wa_gs', 'wa_ga', 'wa_w', 'wa_n'] + ['z5h', 'z9h', 'z30h', 'z5a', 'z9a', 'z30a', 'odph', 'odpa'] + ['km', 'dlug', 'szer'] + \
      [f'f{x}_{q}' for x in 'ha' for q in ('ogol', 'atak', 'pom', 'obr', 'wart', 'prest', 'wiek')] + ['f_roz', 'f_ah', 'f_aa'] + ['k_wh', 'k_gh', 'k_wa', 'k_ga', 'k_roz'] + ['npm_h', 'npm_a', 'npm_roz', 'npm_gory'] + \
      ['r_eh', 'r_ea', 'r_roz', 'r_suma', 'r_p1', 'r_p2', 'r_btts', 'r_o25'] + [f'r{x}_{q}' for x in 'ha' for q in ('at', 'ob', 'n', 'dni', 'ruch', 'szcz')] + [f'kr_{q}' for q in DK]      # kr_ = reprezentacje: gospodarz/boisko neutralne i siła kadr (2.01.2027, lab/uczenie/reprezentacje.py); r_ = siła drużyn według bukmacherów, z kursów na POPRZEDNIE mecze (30.12.2026, lab/uczenie/kursy.py); npm_ = wysokość miasta nad poziomem morza (27.12.2026, lab/uczenie/wysokosc.py); k_ = wartość kadry i udział trzech najdroższych
WSZYSTKIE = NAZWY + DOD
KLUBY = [k for k in WSZYSTKIE if not k.startswith('kr_')]          # mecze klubów liczy model BEZ cech kr_ (dołożone psuły je o ok. 0,2%); reprezentacje mają osobny model z nimi (modele_kadry.json.gz)
_wcz = lambda n: json.load(open(os.path.join(DANE, n)))


class Dodatki:
    """Mecze bezpośrednie, tabela i stawka meczu, forma u siebie/na wyjeździe, terminarz, podróż, oceny piłkarzy (EA FC/FIFA)."""
    def __init__(s): s.h2, s.tb, s.dw, s.wy, s.os, s.rt, s.rl = {}, {}, {}, {}, {}, {}, {}; s.kr = Kadry(); s.g, s.f, s.k, s.n = _wcz('miasta.json'), _wcz('oceny.json'), _wcz('kadry.json'), _wcz('wysokosc.json')

    def _sezon(s, d, l):
        x = s.tb.get(l)
        if x is None or d - x['ost'] > 45: x = s.tb[l] = dict(ost=d, p={})
        return x

    def _kadra(s, i, tekst):
        """Ostatnia migawka wartości kadry sprzed meczu (połowa stycznia / połowa sierpnia), nie starsza niż 2 lata."""
        q = s.k.get(i)
        if not q: return [float('nan')] * 2
        y, m = int(tekst[:4]), tekst[5:10]; p = y * 2 + 1 if m >= '08-15' else y * 2 if m >= '01-15' else y * 2 - 1
        return next((q[f'{z // 2}.{z % 2}'] for z in range(p, p - 5, -1) if f'{z // 2}.{z % 2}' in q), [float('nan')] * 2)

    def _rynek(s, d, l, h, a):
        """Ocena drużyn z kursów poprzednich meczów: [atak, strata obrony, ile meczów, dzień, ruch ostatnio, wyniki ponad kurs]."""
        g, u, v = s.rl.get(l) or [.28, .25, 0], s.rt.get(h) or [0., 0., 0, None, 0., 0.], s.rt.get(a) or [0., 0., 0, None, 0., 0.]
        return g, u, v, g[0] + g[1] / 2 + u[0] + v[1], g[0] - g[1] / 2 + v[0] + u[1]

    def _cechy_rynku(s, d, l, h, a):
        g, u, v, eh, ea = s._rynek(d, l, h, a)
        if u[2] < 5 or v[2] < 5 or d - u[3] >= 250 or d - v[3] >= 250: return [float('nan')] * 20
        G = _siatka(); S = G['S']; ix = lambda x: min(max(int(round((x - math.log(S[0])) / (math.log(S[-1] / S[0]) / (len(S) - 1)))), 0), len(S) - 1); i, j = ix(eh), ix(ea)
        return [eh, ea, eh - ea, math.exp(eh) + math.exp(ea), G['p1'][i, j], G['p2'][i, j], G['bt'][i, j], G['o25'][i, j]] + [z for q in (u, v) for z in (q[0], q[1], min(q[2], 60), min(d - q[3], 99), q[4], q[5])]

    def _dodaj_rynek(s, d, r):
        k = r.get('k')
        if not k: return
        g, u, v, eh, ea = s._rynek(d, r['l'], r['hi'], r['ai']); s.rl[r['l']], s.rt[r['hi']], s.rt[r['ai']] = g, u, v; c = lambda x, m: max(min(x, m), -m); x, y = c(k[0] - eh, 1), c(k[1] - ea, 1); w = r['gh'] - r['ga'] - math.exp(k[0]) + math.exp(k[1]); f = lambda q: max(.28, 1.1 / (q[2] + 1.3)) * .5
        a1, a2 = f(u), f(v); g[2] += 1; e = max(.004, .5 / (g[2] + 10)); g[0] += e * (x + y) / 2; g[1] += e * (x - y)
        for q, m, n, b, z in ((u, x, y, a1, w), (v, y, x, a2, -w)): q[0] += b * m; q[1] += b * n; q[2] += 1; q[3] = d; q[4] += .3 * (m - n - q[4]); q[5] += .15 * (c(z, 3) - q[5])

    def cechy(s, tekst, l, h, a, kto=None):
        """kto: [nazwa gosp., nazwa gościa, [miasto, kraj stadionu]] – potrzebne tylko reprezentacjom."""
        d = dzien(tekst); x = dt.datetime.fromisoformat(tekst[:16]); nan = float('nan'); o = [x.hour, x.weekday(), x.month]
        H = [z for z in s.h2.get('|'.join(sorted((h, a))), [])[-6:] if d - z[0] < 2200]; n = len(H)
        o += [n, sum((z[2] - z[3]) * (1 if z[1] == h else -1) for z in H) / n, sum(z[2] + z[3] for z in H) / n, sum(z[2] > 0 and z[3] > 0 for z in H) / n] if n else [0, nan, nan, nan]
        q = s.tb.get(l); p = q['p'] if q and d - q['ost'] <= 45 else {}; R = sorted(((v[0], v[1]) for v in p.values()), reverse=True); k = len(R); u, w = p.get(h), p.get(a)
        if u and w and k >= 8 and u[2] >= 5 and w[2] >= 5:
            z = max(2 * (k - 1) - u[2], 0); poz = lambda q: sum(1 for r in R if r > (q[0], q[1])) / k; sp = R[-3][0] if k > 10 else R[-2][0]; eu = R[3][0]
            o += [poz(u), poz(w), u[0] / u[2], w[0] / w[2], z, (R[0][0] - u[0]) / (z + 1), (R[0][0] - w[0]) / (z + 1), (u[0] - sp) / (z + 1), (w[0] - sp) / (z + 1), abs(u[0] - eu) / (z + 1), abs(w[0] - eu) / (z + 1)]
        else: o += [nan] * 11
        o += (s.dw.get(h) or [1.4, 1.1, .45, 0]) + (s.wy.get(a) or [1.1, 1.4, .3, 0])
        oh, oa = [z for z in s.os.get(h, []) if d - z <= 60], [z for z in s.os.get(a, []) if d - z <= 60]
        o += [sum(d - z <= m for z in v) for v in (oh, oa) for m in (5, 9, 30)] + [d - oh[-1] if oh else 60, d - oa[-1] if oa else 60]
        g1, g2 = s.g.get(h), s.g.get(a)
        if g1 and g2:
            r1, r2 = math.radians(g1[0]), math.radians(g2[0]); y = math.sin((r2 - r1) / 2) ** 2 + math.cos(r1) * math.cos(r2) * math.sin(math.radians(g2[1] - g1[1]) / 2) ** 2; o += [12742 * math.asin(math.sqrt(min(y, 1))), g2[1] - g1[1], abs(g1[0])]
        else: o += [nan] * 3
        y = int(tekst[2:4]) + (1 if tekst[5:7] >= '10' else 0); oc = lambda i: next((s.f[i][str(z)] for z in (y, y - 1) if str(z) in s.f.get(i, {})), None); u, v = oc(h), oc(a); nn = lambda q: [nan if e is None else e for e in q] if q else [nan] * 7
        u, v = nn(u), nn(v); kh, ka = s._kadra(h, tekst), s._kadra(a, tekst); n1, n2 = s.n.get(h), s.n.get(a)
        npm = [n1, n2, n1 - n2, max(n1 - 1200, 0) - max(n2 - 1200, 0)] if n1 is not None and n2 is not None else [nan] * 4
        return np.array(o + u + v + [u[0] - v[0], u[1] - v[3], v[1] - u[3]] + kh + ka + [kh[0] - ka[0]] + npm + s._cechy_rynku(d, l, h, a) + (s.kr.cechy(kto[0], kto[1], d, kto[2]) if kto else [nan] * len(DK)), float)

    def dodaj(s, tekst, r):
        d = dzien(tekst); s._dodaj_rynek(d, r); s.kr.espn(d, r); l, h, a, gh, ga = r['l'], r['hi'], r['ai'], r['gh'], r['ga']; k = '|'.join(sorted((h, a))); s.h2[k] = (s.h2.get(k, []) + [[round(d, 1), h, gh, ga]])[-6:]
        x = s._sezon(d, l)
        for i, f, g in ((h, gh, ga), (a, ga, gh)): q = x['p'].setdefault(i, [0, 0, 0]); q[0] += 3 if f > g else 1 if f == g else 0; q[1] += f - g; q[2] += 1
        x['ost'] = d
        for q, f, g in ((s.dw.setdefault(h, [1.4, 1.1, .45, 0]), gh, ga), (s.wy.setdefault(a, [1.1, 1.4, .3, 0]), ga, gh)): q[0] += .12 * (f - q[0]); q[1] += .12 * (g - q[1]); q[2] += .12 * ((f > g) - q[2]); q[3] += 1
        for i in (h, a): s.os[i] = (s.os.get(i, []) + [round(d, 2)])[-10:]

    def zapisz(s, plik, druzyny, od):
        z = lambda q: [round(x, 3) for x in q]; k = lambda v: {i: z(q) for i, q in v.items() if i in druzyny}
        with gzip.open(plik, 'wt', encoding='utf-8') as f: json.dump(dict(h2={i: q for i, q in s.h2.items() if i.split('|')[0] in druzyny and i.split('|')[1] in druzyny and q[-1][0] > od - 1500}, tb={l: x for l, x in s.tb.items() if x['ost'] > od}, dw=k(s.dw), wy=k(s.wy), os=k(s.os), rt={i: [round(x, 4) for x in q] for i, q in s.rt.items() if i in druzyny}, rl={i: [round(x, 5) for x in q] for i, q in s.rl.items()}, kr=s.kr.stan()), f, separators=(',', ':'))

    def wczytaj(s, plik):
        with gzip.open(plik, 'rt', encoding='utf-8') as f: d = json.load(f)
        s.h2, s.tb, s.dw, s.wy, s.os = d['h2'], d['tb'], d['dw'], d['wy'], d['os']; s.rt, s.rl = d.get('rt', {}), d.get('rl', {}); s.kr.ze_stanu(d.get('kr') or {}); return s




# ---------------------------------------------------------------- symulator
BINY = [0, 15, 30, 46, 60, 75, 95]


def symuluj(L, tempo, stan, K=8):
    """L: [[gole gosp., gole gościa]] → rozkłady wyniku do przerwy i końcowego, kto strzeli pierwszy, kiedy padają gole."""
    L = np.asarray(L, float); n = len(L); tempo, stan = np.array(tempo), np.array(stan); mi = np.array([tempo[np.searchsorted(BINY, m + .5, side='right') - 1] for m in range(95)]) / 95
    P = np.zeros((n, K, K)); P[:, 0, 0] = 1; D = np.clip(np.arange(K)[:, None] - np.arange(K)[None], -2, 2) + 2; sh, sa = stan[:, 0][D], stan[:, 1][D]; pf = np.zeros((n, 2)); mg = np.zeros((n, 95)); R = {}
    for m in range(95):
        U = P * (L[:, 0] * mi[m, 0])[:, None, None] * sh; V = P * (L[:, 1] * mi[m, 1])[:, None, None] * sa
        pf[:, 0] += U[:, 0, 0]; pf[:, 1] += V[:, 0, 0]; mg[:, m] = U.sum((1, 2)) + V.sum((1, 2))
        P = P - U - V; P[:, 1:] += U[:, :-1]; P[:, -1] += U[:, -1]; P[:, :, 1:] += V[:, :, :-1]; P[:, :, -1] += V[:, :, -1]
        if m == 45: R['HT'] = P.copy()
    R.update(FT=P, pierw=pf, mg=mg); return R


# ---------------------------------------------------------------- na żywo
NOWE = os.path.join(OUT, 'przebieg_dni')            # dni po ostatniej nauce (relacje dociągane codziennie; po cotygodniowej nauce kasowane)
WAGA_L, WAGA_T = 0.3, 0.25                          # ile wiedza z przebiegu waży obok Pinnacle: w prognozie przebiegu / w cichych typach
STANP = dict(ok=False, bledy=[], dni=0, meczow=0, prognoz=0, z_relacja=0)
_lg = lambda p: math.log(min(max(p, .01), .99) / (1 - min(max(p, .01), .99)))
_sg = lambda x: 1 / (1 + math.exp(-x))


def swieze(info, limit_s=150):
    """Dociąga zakończone dni od ostatniej nauki (i dzień przed nią – do sprawdzania trafności); zwraca mecze spoza stanu bazowego."""
    import nauka_przebieg as NP
    t0 = time.time(); os.makedirs(NOWE, exist_ok=True); od = dt.date.fromisoformat(info['stan_do'][:10]) - dt.timedelta(days=1); teraz = dt.datetime.utcnow(); d = od; W = []
    for f in os.listdir(NOWE):
        if f[:10] < str(od): os.remove(os.path.join(NOWE, f))
    while d < teraz.date():
        f = os.path.join(NOWE, f'{d}.json.gz')
        gotowy = teraz >= dt.datetime.combine(d + dt.timedelta(days=1), dt.time(6, 30))      # Ameryka kończy grać ok. 5–6 UTC
        if not os.path.exists(f) and gotowy and time.time() - t0 < limit_s:
            B = NP.pobierz(str(d))
            if B is not None:
                with gzip.open(f, 'wt', encoding='utf-8') as h: json.dump(B, h, ensure_ascii=False)
        if os.path.exists(f):
            with gzip.open(f, 'rt', encoding='utf-8') as h: B = json.load(h)
            W += [b for b in B if b['d'] > info['stan_do']]; STANP['dni'] += 1
        d += dt.timedelta(days=1)
    W.sort(key=lambda b: b['d']); STANP['meczow'] = len(W); return W


def rozklady(R, i=0):
    F, H = R['FT'][i], R['HT'][i]; K = len(F); a, b = np.meshgrid(range(K), range(K), indexing='ij'); s = lambda M, w: float((M * w).sum())
    return {'1': s(F, a > b), 'X': s(F, a == b), '2': s(F, a < b), 'BTTS Tak': s(F, (a > 0) & (b > 0)), 'BTTS Nie': s(F, (a == 0) | (b == 0)), 'H o0.5': s(F, a > 0), 'H o1.5': s(F, a > 1), 'A o0.5': s(F, b > 0), 'A o1.5': s(F, b > 1),
            **{f'Over {x}': s(F, a + b > x) for x in (1.5, 2.5, 3.5)}, **{f'Under {x}': s(F, a + b < x) for x in (1.5, 2.5, 3.5)}, 'ht1': s(H, a > b), 'htX': s(H, a == b), 'ht2': s(H, a < b), 'htg': s(H, a + b > 0)}


def prognoza(R, i, c):
    """To, co widzi właściciel: kto pierwszy, przerwa, koniec, gole, najbardziej prawdopodobne wyniki, okazje."""
    z = rozklady(R, i); r = lambda x: round(float(x), 3); F, H = R['FT'][i], R['HT'][i]; top = lambda M, n: [[f'{q // len(M)}:{q % len(M)}', r(M.ravel()[q])] for q in np.argsort(-M.ravel())[:n]]
    mg = R['mg'][i]; cz = [r(1 - math.exp(-mg[a:b].sum())) for a, b in zip(BINY, BINY[1:])]; pf = R['pierw'][i]
    o = dict(p1=[r(pf[0]), r(1 - pf.sum()), r(pf[1])], ht=[r(z['ht1']), r(z['htX']), r(z['ht2'])], ft=[r(z['1']), r(z['X']), r(z['2'])], btts=r(z['BTTS Tak']), o25=r(z['Over 2.5']), htg=r(z['htg']), wyn=top(F, 3), wynht=top(H, 1), okna=cz)
    if c is not None:
        g = lambda k: float(c[NAZWY.index(k)])
        if g('nx') >= 5: o['ok'] = [round(max(g('oh_xg'), .1), 1), round(max(g('oa_xg'), .1), 1)]; o['strz'] = [round(max(g('oh_strz'), 1)), round(max(g('oa_strz'), 1))]; o['pos'] = round(min(max(g('oh_possessionPct'), 20), 80)); o['mecze'] = int(g('nx')); o['fx'] = [round(g('forma_xg_h'), 2), round(g('forma_xg_a'), 2)]
    return o


def dolicz(rek, dni, dzis, nauka, model, blad=print):
    """Do każdego nierozpoczętego meczu: prognoza przebiegu ('przeb') i po cichu typ z tą wiedzą ('por' → 'przebieg')."""
    import pandas as pd, nauka_przebieg as NP
    info = json.load(open(os.path.join(DANE, 'info.json'))); M = Pamiec().wczytaj(os.path.join(DANE, 'stan.json.gz')); mod = NP.wczytaj_modele(os.path.join(DANE, 'modele.json.gz')); DD = Dodatki().wczytaj(os.path.join(DANE, 'dodatki.json.gz'))
    for b in swieze(info): M.dodaj(dzien(b['d']), b); DD.dodaj(b['d'], b)
    teraz = pd.Timestamp.now(tz='UTC'); Q = []
    for d in dni:
        for r in rek[d].values():
            t = pd.Timestamp(r['t']); m = model(r)
            if r.get('start') or r.get('koniec') or t <= teraz or not (m.get('H o0.5') and m.get('A o0.5')): continue
            c = None; hi, ai = str(r.get('h_id') or ''), str(r.get('a_id') or '')
            if hi in M.T and ai in M.T: tt = t.strftime('%Y-%m-%dT%H:%M'); c = np.concatenate([M.cechy(dzien(tt), str(r.get('lid') or ''), hi, ai), DD.cechy(tt, str(r.get('lid') or ''), hi, ai, [r.get('h'), r.get('a'), r.get('stad') or ['', '']])])
            Q.append((d, r, m, c))
    if Q:
        ik = NAZWY.index('nx'); C = [i for i, q in enumerate(Q) if q[3] is not None and q[3][ik] >= 5]
        LR = np.array([[-math.log(1 - q[2]['H o0.5']), -math.log(1 - q[2]['A o0.5'])] for q in Q]); LM = LR.copy(); ms = {}
        if C:
            kol = [WSZYSTKIE.index(k) for k in info['nazwy']]                                      # tylko cechy, które zna zapisany model (nowa grupa działa dopiero po nauce)
            p = NP.licz(mod, np.array([Q[i][3] for i in C])[:, kol])
            for j, i in enumerate(C): LM[i] = p['gh'][j], p['ga'][j]; ms[i] = {k: float(p[k][j]) for k in p}
            plik_k = os.path.join(DANE, 'modele_kadry.json.gz'); K = [i for i in C if np.isfinite(Q[i][3][WSZYSTKIE.index('kr_gosp')])] if info.get('nazwy_kadry') and os.path.exists(plik_k) else []
            if K:                                                                                       # reprezentacje: osobny model
                p = NP.licz(NP.wczytaj_modele(plik_k), np.array([Q[i][3] for i in K])[:, [WSZYSTKIE.index(k) for k in info['nazwy_kadry']]]); STANP['kadry'] = len(K)
                for j, i in enumerate(K): LM[i] = p['gh'][j], p['ga'][j]; ms[i] = {k: float(p[k][j]) for k in p}
        try:          # wersja 132: statystyki meczu (rożne, strzały, celne, faule, żółte kartki) – model + gole oczekiwane przez rynek
            import staty as ST
            if C and os.path.exists(ST.PLIK):
                XS = ST.macierz(np.array([Q[i][3] for i in C]), [[float(np.log(max(LR[i][0], .05))), float(np.log(max(LR[i][1], .05)))] for i in C]); mu = ST.licz(ST.wczytaj(), XS)
                for j, i in enumerate(C): Q[i][1]['stat'] = {k: [round(float(v[j][0]), 2), round(float(v[j][1]), 2)] for k, v in mu.items()}
                STANP['ze_statystykami'] = len(C)
        except Exception as e: blad(f'statystyki: {type(e).__name__} {e}')
        L = np.exp((1 - WAGA_L) * np.log(LR) + WAGA_L * np.log(LM)); R, RM = symuluj(L, info['tempo'], info['stan']), symuluj(LM, info['tempo'], info['stan'])
        for i, (d, r, m, c) in enumerate(Q):
            r['przeb'] = prognoza(R, i, c); STANP['prognoz'] += 1
            if r.get('stat'): r['przeb']['st'] = r['stat']
            if i not in ms: continue
            STANP['z_relacja'] += 1; z = rozklady(RM, i); z.update({'1': ms[i]['1'], '2': ms[i]['2'], 'BTTS Tak': ms[i]['BTTS'], 'BTTS Nie': 1 - ms[i]['BTTS'], 'Over 2.5': ms[i]['O25'], 'Under 2.5': 1 - ms[i]['O25']})
            m2 = {k: _sg(_lg(v) + WAGA_T * (_lg(z[k]) - _lg(v))) if k in ('BTTS Tak', 'BTTS Nie') else v for k, v in m.items()}      # tylko „obie strzelą”: przy 1, 2 i golach model nic nie dokłada do Pinnacle (lab/uczenie/pin.py)
            r['pm'] = {k: round(z[k], 3) for k in ('1', '2', 'BTTS Tak', 'Over 2.5')}
            if d == dzis and 'przebieg' not in (r.get('por') or {}):
                y = nauka(dict(r, model=m2))
                if y: r.setdefault('por', {})['przebieg'] = dict(typ=y['typ'], kurs=y['kurs'], p=round(y['p'], 4), e=round(y['e'], 4), buk=y['buk'])
    STANP['ok'] = True


def sprawdz(arch):
    """Trafność prognoz przebiegu na żywo → docs/data/model_przebieg.json (obiecane kontra było)."""
    G = {}
    for f in sorted(os.listdir(NOWE)) if os.path.isdir(NOWE) else []:
        try:
            for b in json.load(gzip.open(os.path.join(NOWE, f))): G['e' + b['id']] = b
        except Exception: continue
    plik = os.path.join(OUT, 'model_przebieg.json')
    try: J = json.load(open(plik))
    except Exception: J = dict(mecze={})
    Z = J['mecze']
    for f in sorted(os.listdir(arch))[-12:]:
        try: R = json.load(gzip.open(os.path.join(arch, f)))
        except Exception: continue
        for mid, r in R.items():
            b, p = G.get(mid), r.get('przeb')
            if not b or not p or mid in Z or sum(z > 0 for _, z in b['p']) != b['gh'] or sum(z < 0 for _, z in b['p']) != b['ga']: continue
            h, a = sum(1 for m, z in b['p'] if m <= 46 and z > 0), sum(1 for m, z in b['p'] if m <= 46 and z < 0); w = lambda x, y: 0 if x > y else 1 if x == y else 2
            Z[mid] = [f[:10], p['p1'], (0 if b['p'][0][1] > 0 else 2) if b['p'] else 1, p['ht'], w(h, a), p['ft'], w(b['gh'], b['ga']), p['btts'], int(b['gh'] > 0 and b['ga'] > 0), p['o25'], int(b['gh'] + b['ga'] > 2), int(any(x[0] == f"{b['gh']}:{b['ga']}" for x in p['wyn'][:1]))]
    if len(Z) > 6000: J['mecze'] = Z = dict(list(Z.items())[-6000:])
    if Z:
        V = list(Z.values()); traf = lambda i: [round(float(np.mean([int(np.argmax(v[i]) == v[i + 1]) for v in V])), 3), round(float(np.mean([max(v[i]) for v in V])), 3)]
        J['wynik'] = dict(meczow=len(V), pierwszy_gol=traf(1), przerwa=traf(3), koniec=traf(5), obie=[round(float(np.mean([(v[7] > .5) == bool(v[8]) for v in V])), 3), round(float(np.mean([max(v[7], 1 - v[7]) for v in V])), 3)], gole25=[round(float(np.mean([(v[9] > .5) == bool(v[10]) for v in V])), 3), round(float(np.mean([max(v[9], 1 - v[9]) for v in V])), 3)], dokladny=round(float(np.mean([v[11] for v in V])), 3))
    J['stan'] = STANP
    with open(plik, 'w', encoding='utf-8') as f: json.dump(J, f, ensure_ascii=False)
    return J.get('wynik')
