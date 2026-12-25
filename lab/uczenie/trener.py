# Nocne badanie 25.12.2026: TRENERZY (staż, świeża zmiana, dorobek trenera) – Transfermarkt/transfermarkt-datasets (CC0), games.csv.
# Klub ESPN ↔ klub TM: nazwa + zgodność DAT meczów (nigdy wynik). Mecz: para klubów + data ±1 dzień. Cechy tylko z meczów wcześniejszych.
import os, sys, re, io, math, unicodedata, collections, bisect; sys.path.insert(0, 'typer')
import numpy as np, pandas as pd, requests, lightgbm as lgb, nauka_przebieg as N, przebieg as P
from rapidfuzz import process, fuzz
PROBA = bool(os.environ.get('PROBA')); NAS = 6      # pierwsze uruchomienie: 3
R = requests.get('https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/games.csv.gz', timeout=120); R.raise_for_status()
G = pd.read_csv(io.BytesIO(R.content), compression='gzip', low_memory=False)
G = G[G.competition_type != 'national_team_competition'].drop_duplicates('game_id').drop_duplicates(['date', 'home_club_id', 'away_club_id'])
G['t'] = (pd.to_datetime(G.date) - pd.Timestamp('2010-01-01')).dt.days; G = G.dropna(subset=['home_club_goals', 'away_club_goals', 'home_club_id', 'away_club_id']).sort_values(['t', 'game_id'], kind='stable')
print('TM meczów', len(G), G.date.min(), G.date.max(), flush=True)

# ------------------------------------------------ cechy trenera (stan sprzed meczu)
E, K, KLUB = collections.defaultdict(lambda: 1500.), {}, {}       # siła klubu; dorobek trenera [n, nadwyżka pkt, nadwyżka goli]; klub: [trener, od, meczów, nadwyżka, ostatni dzień, początek znany]
sr = lambda s, n, k: s / (n + k); C = {}; zmian = 0
ZN = ['staz_m', 'staz_d', 'swiezy', 'zmiana_znana', 'dosw', 'jakosc', 'tu', 'gole']
nk = lambda x: unicodedata.normalize('NFKD', str(x)).encode('ascii', 'ignore').decode().lower().strip() if isinstance(x, str) and x.strip() else None
def stan(k, tr, t):
    if tr is None: return [np.nan] * len(ZN)
    q = KLUB.get(k); j = K.get(tr, [0, 0., 0.])
    if q and q[0] == tr: n, od, su, zn = q[2], q[1], q[3], q[5]
    else: n, od, su, zn = 0, t, 0., bool(q and t - q[4] <= 120)       # początek pracy widziany na własne oczy
    return [min(n, 150), min(t - od, 1500), float(zn and n < 6), float(zn), min(j[0], 400), sr(j[1], j[0], 20), sr(su, n, 10), sr(j[2], j[0], 20)]
lg = collections.defaultdict(lambda: [2.7, 0])
for r in G.itertuples():
    h, a, t = int(r.home_club_id), int(r.away_club_id), r.t; m = nk(r.home_club_manager_name), nk(r.away_club_manager_name); C[(h, a, t)] = stan(h, m[0], t) + stan(a, m[1], t)
    gh, ga = r.home_club_goals, r.away_club_goals; w = 1. if gh > ga else .5 if gh == ga else 0.; e = 1 / (1 + 10 ** (-(E[h] - E[a] + 60) / 400)); L = lg[r.competition_id]; dg = min(gh + ga, 7) - L[0]
    for k, tr, z in ((h, m[0], w - e), (a, m[1], e - w)):
        if tr is None: continue
        q = KLUB.get(k)
        if not q or q[0] != tr: zmian += bool(q); q = KLUB[k] = [tr, t, 0, 0., t, bool(q and t - q[4] <= 120)]
        q[2] += 1; q[3] += z; q[4] = t; j = K.setdefault(tr, [0, 0., 0.]); j[0] += 1; j[1] += z; j[2] += dg
    x = 22 * (1 + .5 * math.log1p(abs(gh - ga))) * (w - e); E[h] += x; E[a] -= x; L[1] += 1; L[0] += dg * max(.01, 1 / (L[1] + 10))
print('trenerów', len(K), 'zmian', zmian, flush=True)

# ------------------------------------------------ łączenie klubów: nazwa i terminarz
W = N.mecze(); M, X = N.macierz(W); Y = N.cele(W); t = np.array([P.dzien(b['d']) for b in W]); nx = X[:, P.NAZWY.index('nx')]; print('ESPN meczów', len(W), W[0]['d'], W[-1]['d'], 'z relacją', int((nx >= 5).sum()), flush=True)
ST = set('fc cf sc ac afc cd ud sv as us rc club de sk ca cr ec 1 calcio futbol football fk if bk ssc ss'.split())
def n_(s): s = unicodedata.normalize('NFKD', str(s).replace('ø', 'o').replace('ł', 'l')).encode('ascii', 'ignore').decode().lower(); w = re.sub(r'[^a-z0-9 ]', ' ', s).split(); return ' '.join(x for x in w if x not in ST) or ' '.join(w)
TD = collections.defaultdict(set); TN = {}
for r in G.itertuples():
    for k, z in ((int(r.home_club_id), r.home_club_name), (int(r.away_club_id), r.away_club_name)):
        TD[k].add(r.t)
        if isinstance(z, str): TN[k] = z
ED = collections.defaultdict(set); EN = {}
for b, x in zip(W, t):
    for i, z in ((b['hi'], b['h']), (b['ai'], b['a'])): ED[i].add(int(x)); EN[i] = z
ei, ti = [i for i in EN if len(ED[i]) >= 10], [k for k in TN if len(TD[k]) >= 10]; a_, b_ = [n_(EN[i]) for i in ei], [n_(TN[k]) for k in ti]
S = np.maximum(process.cdist(a_, b_, scorer=fuzz.ratio), process.cdist(a_, b_, scorer=fuzz.token_set_ratio) * .95); od = min(min(v) for v in ED.values()); KA = []
for j, i in enumerate(ei):
    for q in np.argsort(-S[j])[:12]:
        if S[j, q] < 55: break
        k = ti[q]; D = [d for d in TD[k] if d >= od and d <= t.max()]
        if len(D) < 10: continue
        f = np.mean([(d in ED[i]) or (d + 1 in ED[i]) or (d - 1 in ED[i]) for d in D]); KA.append((f + S[j, q] / 200, f, S[j, q], i, k))
mp, uz = {}, set()
for w, f, s, i, k in sorted(KA, reverse=True):
    if i in mp or k in uz or f < .6 or (s < 80 and f < .85) or (s < 65 and f < .95): continue
    mp[i] = k; uz.add(k)
print('klubów ESPN', len(ei), 'TM', len(ti), 'połączone', len(mp), [(EN[i], TN[mp[i]]) for i in list(mp)[-15:]], flush=True)
V = np.full((len(W), 2 * len(ZN)), np.nan, 'float32'); zg = 0; zn = 0
for i, b in enumerate(W):
    h, a = mp.get(b['hi']), mp.get(b['ai'])
    if h is None or a is None: continue
    for d in (0, -1, 1):
        v = C.get((h, a, int(t[i]) + d))
        if v is not None: V[i] = v; zn += 1; break
V = np.hstack([V, V[:, [5]] - V[:, [5 + len(ZN)]], V[:, [6]] - V[:, [6 + len(ZN)]]]); ma = np.isfinite(V[:, 0]) & np.isfinite(V[:, len(ZN)]); ok = nx >= 5
if PROBA: ok = X[:, P.NAZWY.index('nmin')] >= 3
print('meczów z trenerem', int(ma.sum()), 'w tym z relacją', int((ma & ok).sum()), 'świeży trener u gospodarza', np.nanmean(V[ma, 2]).round(3), flush=True)

# opis: świeży trener (pierwsze 6 meczów) kontra oczekiwanie z siły drużyn
de = X[:, P.NAZWY.index('de')]; e = 1 / (1 + 10 ** (-(de + 60) / 400)); pk = Y['1'] + .5 * (1 - Y['1'] - Y['2'])
for nz, k in (('gospodarz świeży', (V[:, 2] == 1) & (V[:, 10] == 0)), ('gość świeży', (V[:, 2] == 0) & (V[:, 10] == 1)), ('żaden', (V[:, 2] == 0) & (V[:, 10] == 0))):
    z = (pk - e)[k & ma]; print(f'{nz}: {len(z)} meczów, wynik ponad oczekiwanie {z.mean():+.4f} ± {z.std() / max(len(z), 1) ** .5:.4f}', flush=True)

# ------------------------------------------------ sprawdzian kroczący: cztery sezony, nauka tylko na wcześniejszych, te same mecze
ILE = {'1': 400, '2': 450, 'BTTS': 330, 'O25': 260}; w4 = os.cpu_count() or 2; ll = lambda p, y: -(y * np.log(p) + (1 - y) * np.log(1 - p)); rg = np.random.RandomState(7)
g1 = [0, 1, 2, 3, 8, 9, 10, 11]; per = np.arange(len(W)); I = np.where(ma)[0]; per[I] = rg.permutation(I)
GR = {'trener (wszystko)': V, 'losowe (kontrola)': V[per]}; RE = {c: [] for c in ILE}; WY = {(g_, c): [] for g_ in GR for c in ILE}
OK = [(f'{y}-07-10', f'{y + 1}-07-10') for y in (2022, 2023, 2024, 2025)] if not PROBA else [('2026-03-01', '2026-07-10')]
for a, b in OK:
    ta, tb = P.dzien(a + 'T00:00'), P.dzien(b + 'T00:00'); tr, te = ok & (t < ta), ok & ma & (t >= ta) & (t < tb); print(a, 'nauka', int(tr.sum()), 'sprawdzian', int(te.sum()), flush=True)
    for c, il in ILE.items():
        f = lambda A: np.mean([lgb.train(dict(N.PAR, objective='binary', seed=s, num_threads=w4), lgb.Dataset(A[tr], Y[c][tr]), il).predict(A[te]) for s in range(NAS)], 0); y = Y[c][te]; pb = f(X); p0 = ll(pb, y); RE[c].append(np.c_[y - pb, pb * (1 - pb), V[te][:, [2, 10, 5, 13, 7, 15]]])
        for g_, A in GR.items(): d = p0 - ll(f(np.hstack([X, A])), y); WY[(g_, c)].append(d)
        print(' ', c, {g_: '%+.0f' % (1e5 * WY[(g_, c)][-1].mean()) for g_ in GR}, flush=True)
for g_ in GR:
    o = {}
    for c in ILE: d = np.concatenate(WY[(g_, c)]); o[c] = f'{1e5 * d.mean():+.1f} (z={d.mean() / d.std() * len(d) ** .5:.1f}, n={len(d)})'
    print('WYNIK', g_, o, flush=True)
for c in ILE:
    d = np.concatenate(WY[('trener (wszystko)', c)]) - np.concatenate(WY[('losowe (kontrola)', c)]); print('TRENER kontra LOSOWE', c, f'{1e5 * d.mean():+.1f} z={d.mean() / d.std() * len(d) ** .5:.1f}', flush=True)
# czy zwykły model (bez trenera) myli się przy świeżym trenerze / dobrym trenerze? (jedna liczba na pytanie, bez uczenia)
for c in ILE:
    q = np.concatenate(RE[c]); r, v = q[:, 0], q[:, 1]
    for nz, x in (('świeży u gosp.', q[:, 2] * (1 - q[:, 3])), ('świeży u gościa', q[:, 3] * (1 - q[:, 2])), ('różnica dorobku', q[:, 4] - q[:, 5]), ('bramkowość trenerów', q[:, 6] + q[:, 7])):
        x = np.nan_to_num(x); k = x != 0; print('BŁĄD MODELU', c, nz, f'n={int(k.sum())}', f'średni błąd {r[k].mean() * 100:+.2f} pkt proc.' if nz[0] == 'ś' else '', f'z={(r * x).sum() / (v * x * x).sum() ** .5:+.1f}', flush=True)
