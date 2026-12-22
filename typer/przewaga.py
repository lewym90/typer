# -*- coding: utf-8 -*-
"""Wersja 125 – typy na zwycięzcę z CAŁEJ oferty polskich firm, liczone przez trzech niezależnych „sędziów”:
 1. rynek zagraniczny (Pinnacle bez marży) po korekcie z archiwum: rynek zaniża faworytów i zawyża outsiderów (`szansa`, uczy się co tydzień);
 2. rynek zagraniczny + kurs tej polskiej firmy (`szansa2`; polska firma też coś wie – waga 0,42 obok 0,75);
 3. typerzy i serwisy z internetu (Radar): ktoś wskazuje tę samą stronę i nikt nie wskazuje przeciwnej (`zgoda`).

UWAGA NA TESTY: `archiwum/przewagi` i `rozliczone` mają przy Superbecie „kurs_rano” z POPRZEDNIEGO WIECZORA zestawiony z rynkiem z rana
(wykryte 22.12.2026) – stąd dawne „+50…+90%” przy dużej przewadze. Tych pieniędzy nie dało się zagrać. Uczciwy test: surowe pliki
`archiwum/kursy` z godziną odczytu `czas` ≥ godzina odczytu Pinnacle. Wyniki uczciwe (58 dni, uczenie tylko na wcześniejszych dniach, przed podatkiem):
 – WYŻSZE 1,6–2,6, kurs × szansa ≥ 1 i zgoda typerów: 310 typów, weszło 58%, śr. kurs 1,80, +5% (połowy +4 / +6); bez zgody typerów 50%, −2…−7%;
 – NIESPODZIANKI 2,6–8, kurs × szansa ≥ 0,98: 129 typów, weszło 33%, śr. kurs 3,33, +10% (niepewne: −11…+30%); zwykły typ w tym przedziale −14%;
 – KUPON 2 typy z powyższych: 17 z 44 dni (39%), śr. kurs 3,2."""
import datetime as dt, glob, json, math, os
import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'data')
PLIK = os.path.join(OUT, 'model_przewaga.json')
WYZ = (1.6, 2.6); NIE = (2.6, 8.0)
PROG_WYZ, PROG_NIE, PRZEWAGA_MAX = 1.00, 0.98, 1.50      # powyżej +50% to niemal zawsze pomyłka w dopasowaniu albo w ofercie
NIE_TE = r'U-?\d\d\b|\(K\)|\(W\)|\bWomen|\bW\b|Kobiet|Frauen|Femin|Reserve|Rezerw|Youth|Junior|Friendl|Towarzysk|\bII\b|Primavera'
M2 = (0.0782, 0.7466, 0.4223, 0.0468)      # wagi `szansa2` z uczciwych odczytów (nie uczyć z archiwum `przewagi` – stare kursy Superbetu)
PODATEK = {'betclic': 1.0}          # ile z wygranej zostaje: Betclic sam płaci 12% podatku od stawki, reszta potrąca
BEZ_ULGI = 0.88
STAN = {}
_M = {}


def zwrot(buk): return PODATEK.get(str(buk or '').lower(), BEZ_ULGI)
def _lg(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def _s(x): return 1 / (1 + np.exp(-x))


def _logit(X, y, l2=0.1):
    """Regresja logistyczna (Newton) z małą karą – bez dodatkowych bibliotek."""
    X = np.column_stack([np.ones(len(X)), X]); w = np.zeros(X.shape[1]); R = np.eye(X.shape[1]) * l2; R[0, 0] = 0
    for _ in range(30):
        p = _s(X @ w); g = X.T @ (p - y) + R @ w; H = (X * (p * (1 - p))[:, None]).T @ X + R
        d = np.linalg.solve(H, g); w -= d
        if np.abs(d).max() < 1e-7: break
    return w


def _dane():
    import pandas as pd
    L = []
    for f in sorted(glob.glob(os.path.join(OUT, 'archiwum', 'przewagi', '*.csv.gz'))):
        try: x = pd.read_csv(f)
        except Exception: continue
        L.append(x[(x.sp == 'pilka') & x.kategoria.isin(['1X2', 'podwójna szansa'])])
    P = pd.concat(L, ignore_index=True)
    P = P[~P.mecz.str.contains(NIE_TE, regex=True, na=False)].drop_duplicates(['data', 'buk', 'mecz', 'rynek'])
    return P


def _ucz_na(P):
    m = {'grupy': {}}
    for g, t in P.groupby('rynek'):
        t = t.drop_duplicates(['data', 'mecz'])
        if len(t) >= 1000: m['grupy'][g] = [round(float(v), 5) for v in _logit(_lg(t.pp.values)[:, None], t.traf.values)]
    return m


def ucz():
    """Co tydzień: nowe wagi z całego archiwum, po sprawdzianie na ostatnich 14 dniach."""
    P = _dane(); dni = sorted(P.data.unique())
    if len(dni) < 40: return False
    A, B = P[P.data < dni[-14]], P[(P.data >= dni[-14]) & P.rynek.isin(['1', '2'])]
    m = _ucz_na(A); q = np.array([szansa(k, p, m) for k, p in zip(B.rynek, B.pp)])
    ll = lambda p: float(-(B.traf * np.log(p) + (1 - B.traf) * np.log(1 - p)).mean())
    n, r = ll(q), ll(B.pp)
    STAN['sprawdzian'] = dict(nowy=round(n, 5), rynek=round(r, 5), mecze=int(len(B)))
    if n > r + 0.0005: return False
    m = _ucz_na(P); m.update(data=dt.date.today().isoformat(), do=str(dni[-1]), sprawdzian=STAN['sprawdzian'])
    json.dump(m, open(PLIK, 'w'), ensure_ascii=False, indent=1); _M.clear(); return True


def model():
    if not _M:
        try: _M.update(json.load(open(PLIK)))
        except Exception: pass
    return _M


def odswiez():
    try: stary = (dt.date.today() - dt.date.fromisoformat(model().get('data', '2000-01-01'))).days
    except Exception: stary = 999
    if stary >= 7: STAN['uczenie'] = ucz()


def szansa(k, p, m=None):
    """Szansa z rynku po korekcie (1, X, 2, 1X, X2, 12); inne zakłady bez zmian."""
    w = ((m or model()).get('grupy') or {}).get(k)
    if not w or not p: return p
    return float(_s(w[0] + w[1] * _lg(p)))


def szansa2(k, p, kursy):
    """Rynek zagraniczny + ta polska firma (1/2). kursy = {'1','X','2'} tej firmy."""
    w = M2
    if not p or not all(kursy.get(x) for x in ('1', 'X', '2')): return None
    pb = 1 / kursy[k] / sum(1 / kursy[x] for x in ('1', 'X', '2'))
    return float(_s(w[0] + w[1] * _lg(p) + w[2] * _lg(pb) + w[3] * (k == '1')))


def zgoda(typerzy, k):
    """(ile serwisów za, ile przeciw) – tylko typy na zwycięzcę."""
    T = typerzy or {}; f = lambda x: int((T.get(x) or {}).get('ile_serwisow') or 0)
    return f(k), f('2' if k == '1' else '1')


def ocen(r, lo, hi):
    """Najlepszy typ 1/2 meczu w przedziale kursu albo None. r: rynek (Pinnacle bez marży), ceny {firma: {'1','X','2'}}, typerzy."""
    rn = r.get('rynek') or {}; best = None
    if not all(rn.get(x) for x in ('1', 'X', '2')): return None
    for k in ('1', '2'):
        za, prz = zgoda(r.get('typerzy'), k)
        if prz and not za: continue                       # typerzy wskazują drugą stronę
        zg = za >= 1 and not prz
        for buk, c in (r.get('ceny') or {}).items():
            kurs = c.get(k)
            if not kurs or not (lo <= kurs < hi): continue
            q = szansa(k, rn[k]); m2 = szansa2(k, rn[k], c)
            if m2 is None: continue
            p = (q + m2) / 2; e = kurs * p
            if e > PRZEWAGA_MAX or not ((zg and e >= PROG_WYZ) if lo < NIE[0] else e >= PROG_NIE): continue
            if best is None or e > best['e']:
                best = dict(typ=k, p=p, kurs=kurs, buk=buk, e=e, zgoda=za if zg else 0, min_kurs=round(0.96 / p, 2))
    return best


def warto_sledzic(rn, c):
    """Czy mecz spoza zwykłej listy w ogóle zapisywać (kurs × szansa ≥ 0,97 przy kursie 1,6–8)."""
    for k in ('1', '2'):
        if not (rn.get(k) and c.get(k)) or not (WYZ[0] <= c[k] < NIE[1]): continue
        m2 = szansa2(k, rn[k], c)
        if m2 and 0.97 <= c[k] * (szansa(k, rn[k]) + m2) / 2 <= PRZEWAGA_MAX: return True
    return False


if __name__ == '__main__':
    print(ucz(), STAN); print(open(PLIK).read())
