# -*- coding: utf-8 -*-
"""Wersja 132 – ŁOWCA: wybór typów dnia z CAŁEJ oferty. Dwa źródła typów:
 1. model statystyk (staty.py): faule, rożne, strzały i celne strzały – własny model zna je lepiej niż bukmacher;
 2. skaner (skaner.py): każdy zakład na gole i wynik, za który polska firma płaci więcej, niż wynika z kursów Pinnacle z tej samej chwili.
Typ powstaje tylko wtedy, gdy kurs × szansa ≥ próg. Mecz trafia na najwyżej jedną listę, więc jeden pechowy mecz nie psuje kilku typów."""
import json, math, os, re
import numpy as np
import skaner as SK

TU = os.path.dirname(os.path.abspath(__file__))
LISTY = {'najp': (1.4, 1.75), 'wyzsze': (1.75, 3.2), 'niesp': (3.2, 9.0)}
PROG_SK, PROG_ST, PROG_BEZ_PODATKU = 1.05, 1.02, 1.02
MAKS, MAKS_BC = 1.35, 1.20                     # większa „przewaga” to prawie zawsze pomyłka w ofercie, w dopasowaniu meczu albo stary kurs
# ile z przewagi, którą widzi model, zostaje naprawdę (sprawdzone na 1900 meczach z kursami 10–12.2026: bez tej poprawki obiecywał 64%, a wchodziło 60%)
PRAWDA = {'faule': .7, 'rozne': .6, 'strzaly': .5, 'celne': .4}
_lg = lambda p: math.log(p / (1 - p))
RYNKI_ST = {'liczba rzutów rożnych': ('rozne', 's'), '{h} - liczba rzutów rożnych': ('rozne', 'h'), '{a} - liczba rzutów rożnych': ('rozne', 'a'), 'liczba strzałów': ('strzaly', 's'), 'liczba strzałów {h}': ('strzaly', 'h'), 'liczba strzałów {a}': ('strzaly', 'a'),
            'liczba celnych strzałów': ('celne', 's'), 'liczba celnych strzałów - {h}': ('celne', 'h'), 'liczba celnych strzałów - {a}': ('celne', 'a'), 'liczba fauli': ('faule', 's'), 'liczba fauli - {h}': ('faule', 'h'), 'liczba fauli - {a}': ('faule', 'a')}
STAN = dict(meczow=0, z_oferta=0, ze_statystykami=0, skaner=0, staty=0)
try: MIX = json.load(open(os.path.join(TU, 'przebieg_dane', 'staty_mix.json')))
except Exception: MIX = {}
FORMY = {'faule': ('faul', 'faule', 'fauli'), 'rozne': ('rzut rożny', 'rzuty rożne', 'rzutów rożnych'), 'strzaly': ('strzał', 'strzały', 'strzałów'), 'celne': ('celny strzał', 'celne strzały', 'celnych strzałów'), 'zolte': ('żółta kartka', 'żółte kartki', 'żółtych kartek')}
CZAS = {'faule': 'popełni', 'rozne': 'wykona', 'strzaly': 'odda', 'celne': 'odda', 'zolte': 'dostanie'}


def nazwy(n, H, A):
    """Nazwy drużyn w ofercie → {H} / {A} (najpierw dłuższa, żeby „Inter” nie zjadł „Inter Miami”)."""
    for t, z in sorted(((H, '{H}'), (A, '{A}')), key=lambda x: -len(x[0])): n = n.replace(t, z)
    return n


def oferta_superbetu(odds, H, A):
    """Surowa lista zakładów Superbetu → ([(rynek, wybór, kurs)], {(statystyka, kto): [(linia, powyżej, poniżej)]})."""
    G, S = [], {}
    for o in odds or []:
        n = str(o.get('marketName') or '')
        try: k = round(float(o.get('price') or 0), 2)
        except Exception: continue
        if k <= 1.01 or ';' in n or 'awodnik' in n or str(o.get('status') or 'active').lower() not in ('active', '1', 'open'): continue
        n, w = nazwy(n, H, A), nazwy(str(o.get('name') or ''), H, A); q = RYNKI_ST.get(n.lower().strip())
        if not q: G.append((n, w, k)); continue
        m = re.match(r'(?i)(poniżej|powyżej)\s*(\d+\.5)', w)
        if m: S.setdefault(q, {}).setdefault(float(m[2]), {})['o' if m[1].lower() == 'powyżej' else 'u'] = k
    return G, {q: [(l, v['o'], v['u']) for l, v in sorted(x.items()) if len(v) == 2] for q, x in S.items()}


def _forma(c, n): f = FORMY[c]; return f[0] if n == 1 else f[1] if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else f[2]


def opis(k, H, A):
    if not k.startswith('ST|'): return SK.opis(k, H, A)
    _, c, kto, l, st = k.split('|'); n = int(float(l)); n = n + 1 if st == 'powyżej' else n; f = _forma(c, n); ile = ('co najmniej' if st == 'powyżej' else 'najwyżej') + f' {n} {f}'; w = f" ({st} {l.replace('.', ',')})"
    if kto == 's': return f"W meczu {'będą' if f == FORMY[c][1] else 'będzie'} {ile}{w}"
    return f"{H if kto == 'h' else A} {CZAS[c]} {ile}{w}"


def trafiony_st(k, st):
    """st = {'faule': [gospodarz, gość], …} po 90 minutach."""
    _, c, kto, l, s = k.split('|'); v = (st or {}).get(c)
    if not v or v[0] is None or v[1] is None: return None
    x = v[0] + v[1] if kto == 's' else v['ha'.index(kto)]; return x > float(l) if s == 'powyżej' else x < float(l)


def _staty(c, kto, mu, L):
    """Zakłady na statystykę z ostrożną szansą: [(linia, strona, kurs, szansa)]."""
    import staty
    if c not in PRAWDA: return []
    q = {l: (1 / o) / (1 / o + 1 / u) for l, o, u in L}; o = []
    for l, st, k, p in staty.zaklady(c, kto, mu[0] + mu[1] if kto == 's' else mu['ha'.index(kto)], L, MIX):
        r = q[l] if st == 'powyżej' else 1 - q[l]; r, p = min(max(r, .02), .98), min(max(p, .02), .98); x = _lg(r) + PRAWDA[c] * (_lg(p) - _lg(r)); o.append((l, st, k, 1 / (1 + math.exp(-x))))
    return o


def kandydaci(r, oferty, buk_zwrot):
    """Wszystkie zakłady meczu z przewagą: [dict(typ, p, kurs, buk, e, rodzaj)]. oferty = {buk: (zakłady, statystyki)}."""
    rn = r.get('rynek') or {}; o = []; t = [rn[f'S:{i}'] for i in range(3)] if rn.get('S:0') is not None else None
    for buk, (G, S) in oferty.items():
        bez = buk_zwrot(buk) >= 1; pr, mx = (PROG_BEZ_PODATKU, MAKS_BC) if bez else (PROG_SK, MAKS)
        if t and G:
            for k, p, c in SK.zakladki(t, G):
                e = p * c
                if 1 <= e <= mx and c >= LISTY['najp'][0]: o.append(dict(typ=k, p=p, kurs=c, buk=buk, e=e, prog=pr, rodzaj='skaner'))
        if r.get('stat') and S and MIX and not r.get('puchar'):
            for (c_, kto), L in S.items():
                mu = r['stat'].get(c_)
                if not mu: continue
                for l, st, c, p in _staty(c_, kto, mu, L):
                    e = p * c
                    if 1 <= e <= MAKS and LISTY['najp'][0] <= c < LISTY['wyzsze'][1]: o.append(dict(typ=f'ST|{c_}|{kto}|{l}|{st}', p=p, kurs=c, buk=buk, e=e, prog=PROG_ST, rodzaj='staty'))
    return o


def skanuj(mecze, oferty, sledzone, buk_zwrot):
    """mecze = lista rekordów; oferty = {mid: {buk: (zakłady, statystyki)}}; sledzone = {mid: {typy już pokazane albo czekające}}.
    Wpisuje do rekordu szanse i kursy wybranych zakładów, a do r['_kand'] najlepszy zakład na każdą listę."""
    for r in mecze:
        STAN['meczow'] += 1; r.pop('_kand', None); of = oferty.get(r['mid'])
        if not of: continue
        STAN['z_oferta'] += 1; STAN['ze_statystykami'] += int(bool(r.get('stat')) and any(s for _, s in of.values()))
        rn, ceny = r.setdefault('rynek', {}), r.setdefault('ceny', {}); K = kandydaci(r, of, buk_zwrot); sl = sledzone.get(r['mid']) or set(); t = [rn[f'S:{i}'] for i in range(3)] if rn.get('S:0') is not None else None
        for buk, (G, S) in of.items():                                     # aktualny kurs typów, które już są na liście albo czekają na drugie sprawdzenie
            if t and any(x.startswith('SK|') for x in sl):
                for k, p, c in SK.zakladki(t, G):
                    if k in sl: ceny.setdefault(buk, {})[k] = c
            for k in sl:
                if not k.startswith('ST|') or not r.get('stat'): continue
                _, c_, kto, l, st = k.split('|'); mu = r['stat'].get(c_); L = S.get((c_, kto))
                if not mu or not L: continue
                for l2, s2, c, p in _staty(c_, kto, mu, L):
                    if f'{l2}' == l and s2 == st: ceny.setdefault(buk, {})[k] = c; rn[k] = round(p, 4)
        W = {}
        for lista, (a, b) in LISTY.items():
            C = [x for x in K if a <= x['kurs'] < b and x['e'] >= (x['prog'] - .01 if x['typ'] in sl else x['prog'])]
            if C: W[lista] = max(C, key=lambda x: (x['typ'] in sl, x['p']))      # typ już obserwowany ma pierwszeństwo; poza tym największa szansa
        for x in W.values():
            ceny.setdefault(x['buk'], {})[x['typ']] = x['kurs']
            if x['rodzaj'] == 'staty': rn[x['typ']] = round(x['p'], 4)
            STAN[x['rodzaj']] += 1
        if W: r['_kand'] = W


def przydziel(karty, zajete):
    """Każdy mecz najwyżej na jedną listę. zajete = {mid: lista} (już opublikowane albo czekające) – zostają, gdzie były.
    Zwraca {mid: lista}."""
    pole = {'najp': 'pewny', 'wyzsze': 'wyzszy', 'niesp': 'niesp'}; il = {}; o = {}
    for m, (l, d) in zajete.items(): il[d, l] = il.get((d, l), 0) + 1
    M = [(max((k[p].get('przewaga') or 0) for p in pole.values() if k.get(p)), k) for k in karty if any(k.get(p) for p in pole.values())]
    for _, k in sorted(M, key=lambda x: (-x[0], x[1]['mid'])):
        ma = [l for l, p in pole.items() if k.get(p)]; z = zajete.get(k['mid']); d = k['data']
        if z: l = z[0] if z[0] in ma else None
        else: l = min(ma, key=lambda x: (il.get((d, x), 0) * (1 if x == 'wyzsze' else 1.6), x != 'wyzsze')); il[d, l] = il.get((d, l), 0) + 1
        for q, p in pole.items():
            if q != l: k[p] = None
        if l: o[k['mid']] = l
    return o


def wynik_statystyk(mid):
    """Statystyki zakończonego meczu z relacji ESPN (jedno zapytanie na mecz z typem). Po dogrywce – {} (zakład liczy 90 minut, a dane całość)."""
    import requests, przebieg as P
    try:
        j = requests.get(f'https://site.api.espn.com/apis/site/v2/sports/soccer/all/summary?event={str(mid).lstrip("e")}', timeout=25, headers={'User-Agent': 'Mozilla/5.0'}).json(); nz = str(j['header']['competitions'][0]['status']['type'].get('name'))
        if any(x in nz for x in ('AET', 'PEN', 'EXTRA')): return {}
        b = P.z_espn(j)
        if not b: return None
        import staty
        return {c: [None if v is None else int(v) for v in b['s'][i]] for c, i in staty.IDX.items()}
    except Exception: return None


def kupon(typy, ile, kmin, kmax, omin=()):
    """Najlepszy kupon z typów dnia u jednego bukmachera: mecze różne, kurs łączny w przedziale, największa szansa. ile = (min, max) typów."""
    import itertools
    pula = {}
    for y in typy:
        if y['mid'] in omin or not y.get('buk'): continue
        q = pula.setdefault(y['buk'], {})
        if y['mid'] not in q or y['szansa'] * y['kurs'] > q[y['mid']]['szansa'] * q[y['mid']]['kurs']: q[y['mid']] = y
    best = None
    for buk, q in pula.items():
        L = sorted(q.values(), key=lambda y: -y['szansa'] * y['kurs'])[:13]
        for n in range(ile[0], ile[1] + 1):
            for c in itertools.combinations(L, n):
                k = math.prod(y['kurs'] for y in c); p = math.prod(y['szansa'] for y in c)
                if kmin <= k <= kmax and (best is None or p > best[0]): best = (p, k, buk, list(c))
    return best
