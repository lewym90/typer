# Nocne badanie 27.12.2026, krok 4: dlaczego „wiedza” po nauce 27.12 (1: 6246, 2: 5611) jest niższa niż 24.12 (6510 / 5944)?
# Te same ustawienia co main() w nauka_przebieg, te same mecze: z wysokością / bez niej / bez lat 2012; oraz okno sprzed 3 dni.
import os, sys; sys.path.insert(0, 'typer')
import numpy as np, nauka_przebieg as N, przebieg as P
W = N.mecze(); M, X = N.macierz(W); Y = N.cele(W); t = np.array([P.dzien(b['d']) for b in W]); ok = X[:, P.NAZWY.index('nx')] >= 5; w4 = os.cpu_count() or 2
ILE = {'gh': 845, 'ga': 1269, '1': 316, '2': 1367, 'BTTS': 424, 'O25': 277}; ILE2 = dict(ILE, **{'2': 450}); CE = ('1', '2', 'BTTS', 'O25'); b = [i for i, k in enumerate(P.WSZYSTKIE) if not k.startswith('npm_')]; ll = lambda p, y: -(y * np.log(p) + (1 - y) * np.log(1 - p))
kon = t.max(); K0 = P.dzien('2026-12-24T02:00'); od = min(kon, K0) - 120; tr = ok & (t < od); te = ok & (t >= od); st, no = te & (t <= K0), te & (t >= kon - 120); zg = {c: Y[c][tr].mean() for c in CE}
print('ESPN', len(W), W[-1]['d'], 'nauka', tr.sum(), 'okno 24.12', st.sum(), 'okno 27.12', no.sum(), flush=True); PR = {}
for nz, A, T, il in (('bez wysokości', X[:, b], tr, ILE), ('z wysokością', X, tr, ILE), ('z wysokością, krótsze „2”', X, tr, ILE2), ('bez wysokości, od 2013', X[:, b], tr & (t >= P.dzien('2013-01-01T00:00')), ILE)):
    PR[nz] = p = N.licz(N.ucz_model(A, Y, T, il, watki=w4, t=t), A[te]); q = {c: ll(np.full(te.sum(), zg[c]), Y[c][te]) - ll(p[c], Y[c][te]) for c in CE}
    for o, m in (('okno 24.12', st[te]), ('okno 27.12', no[te])): print('WIEDZA', nz, o, {c: round(1e5 * q[c][m].mean()) for c in CE}, flush=True)
    d = {c: ll(PR['bez wysokości'][c], Y[c][te]) - ll(p[c], Y[c][te]) for c in CE}
    if nz != 'bez wysokości': print('WYNIK wobec „bez wysokości”', nz, {c: f'{1e5 * d[c].mean():+.1f} (z={d[c].mean() / d[c].std() * len(d[c]) ** .5:.1f})' for c in CE}, flush=True)
