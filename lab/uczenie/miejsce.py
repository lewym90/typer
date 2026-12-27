# Nocne badanie 27.12.2026, krok 2: MIESZKAŃCY i WYSOKOŚĆ n.p.m. miasta klubu (dane: miejsca.py → miejsca.json, po id drużyny ESPN).
# Cechy stałe klubu, nic z wyników. Kontrola: te same dane z miastami przetasowanymi między klubami (nie między meczami).
# Główne pytanie ustalone z góry: grupa „razem” wobec modelu bez niej; pozostałe grupy to podział zysku.
import os, sys, json, math; sys.path.insert(0, 'typer')
import numpy as np, lightgbm as lgb, nauka_przebieg as N, przebieg as P
NAS = int(os.environ.get('NAS', 6)); Z = json.load(open('lab/uczenie/miejsca.json')); nan = float('nan')
W = N.mecze(); M, X = N.macierz(W); Y = N.cele(W); t = np.array([P.dzien(b['d']) for b in W]); nx = X[:, P.NAZWY.index('nx')]; ok = nx >= 5
print('meczów', len(W), W[0]['d'], W[-1]['d'], 'z relacją', int(ok.sum()), flush=True)
lp = lambda v: math.log10(max(v or 0, 1000))
def tab(Q):
    L, H = np.full((len(W), 5), nan, 'float32'), np.full((len(W), 4), nan, 'float32')
    for i, b in enumerate(W):
        h, a = Q.get(b['hi']), Q.get(b['ai'])
        if not h or not a: continue
        if h[0] and a[0]: L[i] = [lp(h[0]), lp(a[0]), lp(h[0]) - lp(a[0]), lp(h[1]), lp(h[1]) - lp(a[1])]
        H[i] = [h[2], a[2], h[2] - a[2], max(h[2] - 1200, 0) - max(a[2] - 1200, 0)]
    return L, H
k = list(Z); q = np.random.RandomState(7).permutation(len(k)); L, H = tab(Z); Ll, Hl = tab({k[i]: Z[k[j]] for i, j in enumerate(q)}); ma = np.isfinite(L[:, 0]) & np.isfinite(H[:, 0])
print('z miejscem', int(ma.sum()), 'z relacją', int((ma & ok).sum()), 'gospodarz wyżej o >1000 m', int((ma & ok & (H[:, 2] > 1000)).sum()), 'gość wyżej o >1000 m', int((ma & ok & (H[:, 2] < -1000)).sum()), flush=True)
GR = {'razem': np.hstack([L, H]), 'mieszkańcy': L, 'wysokość': H, 'razem losowo': np.hstack([Ll, Hl])}
ILE = {'1': 400, '2': 450, 'BTTS': 330, 'O25': 260}; w4 = os.cpu_count() or 2; ll = lambda p, y: -(y * np.log(p) + (1 - y) * np.log(1 - p)); WYN = {(g, c): [] for g in GR for c in ILE}; RE = {c: [] for c in ILE}
for s0 in (2022, 2023, 2024, 2025):
    ta, tb = P.dzien(f'{s0}-07-10T00:00'), P.dzien(f'{s0 + 1}-07-10T00:00'); tr, te = ok & (t < ta), ok & ma & (t >= ta) & (t < tb); print(s0, 'nauka', int(tr.sum()), 'sprawdzian', int(te.sum()), flush=True)
    for c, il in ILE.items():
        f = lambda A: np.mean([lgb.train(dict(N.PAR, objective='binary', seed=s, num_threads=w4), lgb.Dataset(A[tr], Y[c][tr]), il).predict(A[te]) for s in range(NAS)], 0); y = Y[c][te]; pb = f(X); RE[c].append(np.c_[y - pb, pb * (1 - pb), H[te][:, 2], L[te][:, 2]])
        for g, A in GR.items(): WYN[(g, c)].append(ll(pb, y) - ll(f(np.hstack([X, A])), y))
        print(' ', c, {g: '%+.0f' % (1e5 * WYN[(g, c)][-1].mean()) for g in GR}, flush=True)
zz = lambda d: f'{1e5 * d.mean():+.1f} (z={d.mean() / d.std() * len(d) ** .5:.1f}, n={len(d)})'
for g in GR: print('WYNIK', g, {c: zz(np.concatenate(WYN[(g, c)])) for c in ILE}, flush=True)
for g in ('razem', 'mieszkańcy', 'wysokość'): print('KONTRA LOSOWE', g, {c: zz(np.concatenate(WYN[(g, c)]) - np.concatenate(WYN[('razem losowo', c)])) for c in ILE}, flush=True)
for c in ILE:                                                              # błąd modelu bez grupy, gdy jedna drużyna mieszka dużo wyżej / w dużo większym mieście
    r = np.concatenate(RE[c])
    for n, m in (('gospodarz >1000 m wyżej', r[:, 2] > 1000), ('gość >1000 m wyżej', r[:, 2] < -1000), ('miasto gosp. 10× większe', r[:, 3] > 1), ('miasto gościa 10× większe', r[:, 3] < -1)): print('BŁĄD MODELU', c, n, f'n={int(m.sum())} {100 * r[m, 0].mean():+.2f} pkt proc. z={r[m, 0].sum() / r[m, 1].sum() ** .5:+.1f}')
