# Nocne badanie 27.12.2026, krok 3: POTWIERDZENIE samej wysokości n.p.m. W miejsce.py była tylko podgrupą (1 z 3 × 4 pytania; „2” z 2,9), więc osobny sprawdzian
# na NIETKNIĘTYCH sezonach 2018/19–2021/22, pełnym modelem (drzewa + sieci, jak w aplikacji). Nauka zawsze tylko na meczach wcześniejszych.
# WARUNEK ZAPISANY PRZED URUCHOMIENIEM: przyjąć, gdy na 2018–2021 „2” ma z ≥ 1,6 i żadne pytanie nie ma z ≤ −1,5. Sezony 2022–2025 pełnym modelem: tylko podgląd.
import os, sys, json; sys.path.insert(0, 'typer')
import numpy as np, lightgbm as lgb, nauka_przebieg as N, przebieg as P
Z = json.load(open('lab/uczenie/miejsca.json')); W = N.mecze(); M, X = N.macierz(W); Y = N.cele(W); t = np.array([P.dzien(b['d']) for b in W]); ok = X[:, P.NAZWY.index('nx')] >= 5
def tab(Q):
    H = np.full((len(W), 4), np.nan, 'float32')
    for i, b in enumerate(W):
        h, a = Q.get(b['hi']), Q.get(b['ai'])
        if h and a: H[i] = [h[2], a[2], h[2] - a[2], max(h[2] - 1200, 0) - max(a[2] - 1200, 0)]
    return H
k = list(Z); q = np.random.RandomState(11).permutation(len(k)); H = tab(Z); GR = {'wysokość': H, 'wysokość losowo': tab({k[i]: Z[k[j]] for i, j in enumerate(q)})}; ma = np.isfinite(H[:, 0])
ILE = {'gh': 400, 'ga': 400, '1': 400, '2': 450, 'BTTS': 330, 'O25': 260}; w4 = os.cpu_count() or 2; ll = lambda p, y: -(y * np.log(p) + (1 - y) * np.log(1 - p)); CE = ('1', '2', 'BTTS', 'O25'); WYN = {}; DH = {}
zz = lambda d: f'{1e5 * d.mean():+.1f} (z={d.mean() / d.std() * len(d) ** .5:.1f}, n={len(d)})'
for s0 in (2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025):
    ta, tb = P.dzien(f'{s0}-07-10T00:00'), P.dzien(f'{s0 + 1}-07-10T00:00'); tr, te = ok & (t < ta), ok & ma & (t >= ta) & (t < tb); o = 'nowe' if s0 < 2022 else 'podgląd'; print(s0, 'nauka', int(tr.sum()), 'sprawdzian', int(te.sum()), flush=True)
    def f(A):
        T = {c: np.mean([lgb.train(dict(N.PAR, objective='binary', seed=100 + s, num_threads=w4), lgb.Dataset(A[tr], Y[c][tr]), ILE[c]).predict(A[te]) for s in range(6)], 0) for c in CE}; S = N.licz_sieci(N.ucz_sieci(A, Y, t, tr), A[te])
        return {c: (T[c], np.clip(.5 * T[c] + .5 * S[:, N.KOL.index(c)], 1e-3, .999)) for c in CE}
    p0 = f(X); DH.setdefault(o, []).append(H[te][:, 2])
    for g, A in GR.items():
        p = f(np.hstack([X, A]))
        for c in CE:
            for j, w in enumerate(('drzewa', 'pełny')): WYN.setdefault((o, w, g, c), []).append(ll(p0[c][j], Y[c][te]) - ll(p[c][j], Y[c][te]))
        print(' ', g, {c: '%+.0f / %+.0f' % tuple(1e5 * WYN[(o, w, g, c)][-1].mean() for w in ('drzewa', 'pełny')) for c in CE}, '(drzewa / pełny)', flush=True)
for o in ('nowe', 'podgląd'):
    for w in ('pełny', 'drzewa'):
        for g in GR: print('WYNIK', o, w, g, {c: zz(np.concatenate(WYN[(o, w, g, c)])) for c in CE}, flush=True)
    r = np.abs(np.concatenate(DH[o]))
    for nz, m in (('różnica >1000 m', r > 1000), ('300–1000 m', (r > 300) & (r <= 1000)), ('<300 m', r <= 300)): print('GDZIE ZYSK', o, nz, {c: zz(np.concatenate(WYN[(o, 'pełny', 'wysokość', c)])[m]) for c in CE}, flush=True)
