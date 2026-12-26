# Nocne badanie 26.12.2026: SĘDZIOWIE (dorobek sędziego: gole, obie strzelą, gospodarz, remisy, faule, kartki) i WIELKOŚĆ KLUBU (frekwencja u siebie).
# Źródło: Transfermarkt/transfermarkt-datasets (CC0), games.csv. Klub ESPN ↔ klub TM: nazwa + zgodność DAT meczów (nigdy wynik). Mecz: para klubów + data ±1 dzień.
# Cechy liczone dzień po dniu: najpierw wszystkie mecze dnia dostają stan sprzed dnia, dopiero potem ich wyniki wchodzą do pamięci.
import os, sys, re, io, math, unicodedata, collections, bisect; sys.path.insert(0, 'typer')
import numpy as np, pandas as pd, requests, lightgbm as lgb, nauka_przebieg as N, przebieg as P
from rapidfuzz import process, fuzz
PROBA = bool(os.environ.get('PROBA')); NAS = 6 if not PROBA else 1
R = requests.get('https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/games.csv.gz', timeout=120); R.raise_for_status()
G = pd.read_csv(io.BytesIO(R.content), compression='gzip', low_memory=False)
G = G[G.competition_type != 'national_team_competition'].drop_duplicates('game_id').drop_duplicates(['date', 'home_club_id', 'away_club_id'])
G['t'] = (pd.to_datetime(G.date) - pd.Timestamp('2010-01-01')).dt.days; G = G.dropna(subset=['home_club_goals', 'away_club_goals', 'home_club_id', 'away_club_id']).sort_values(['t', 'game_id'], kind='stable')
print('TM meczów', len(G), G.date.min(), G.date.max(), flush=True)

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

# ------------------------------------------------ mecz ESPN → mecz TM (po parze klubów i dacie)
TM = {(int(r.home_club_id), int(r.away_club_id), r.t): r for r in G.itertuples()}; PAR_, uzyte = {}, set()
for i, b in enumerate(W):
    h, a = mp.get(b['hi']), mp.get(b['ai'])
    if h is None or a is None: continue
    for d in (0, -1, 1):
        r = TM.get((h, a, int(t[i]) + d))
        if r is not None and r.game_id not in uzyte: PAR_[i] = r; uzyte.add(r.game_id); break
OD = {r.game_id: i for i, r in PAR_.items()}; print('meczów połączonych', len(PAR_), flush=True)
print('kontrola łączenia (tylko podgląd): zgodny wynik', round(np.mean([(W[i]['gh'], W[i]['ga']) == (r.home_club_goals, r.away_club_goals) for i, r in PAR_.items()]), 3), flush=True)

# ------------------------------------------------ cechy: stan sprzed dnia meczu
nk = lambda x: unicodedata.normalize('NFKD', x.replace('ø', 'o').replace('ł', 'l')).encode('ascii', 'ignore').decode().lower().strip() if isinstance(x, str) and x.strip() else None
ZS = ['s_n', 's_gole', 's_obie', 's_gosp', 's_remis', 's_nrel', 's_faule', 's_kartki', 's_kosz']; ZF = ['w_h', 'w_a', 'w_roz', 'w_lig_h', 'w_lig_a', 'w_forma', 'w_pelny']
E = collections.defaultdict(lambda: 1500.); LG = {}; SE = {}; FR = {}; LF = {}; iF, iK = P.CECHY.index('foulsCommitted'), P.CECHY.index('yellowCards'); CS, CF = {}, {}; nan = float('nan')
def liga(k): return LG.setdefault(k, [2.7, .52, .26, 1., 25., 3.9, 1.])          # średnie ligi: gole, obie, remis, licznik, faule, kartki, licznik relacji
def ses(n):
    q = SE.get(n)
    if n is None: return [nan] * len(ZS)
    if q is None: return [0.] * len(ZS)
    k, m = q[0], q[5]; return [min(k, 300), q[1] / (k + 30), q[2] / (k + 30), q[3] / (k + 30), q[4] / (k + 30), min(m, 200), q[6] / (m + 15), q[7] / (m + 15), q[8] / (k + 30)]
def fre(h, a, l):
    u, v = FR.get(h), FR.get(a); z = LF.get(l); x = u[0] if u and u[3] >= 3 else nan; y = v[0] if v and v[3] >= 3 else nan; s = z[0] if z else nan
    return [x, y, x - y, x - s, y - s, u[1] - u[0] if u and u[3] >= 3 else nan, u[0] - u[2] if u and u[3] >= 3 else nan]      # logarytmy widzów: poziom, świeży ruch, ile do rekordu
for _, B in G.groupby('t', sort=True):
    B = list(B.itertuples())
    for r in B: CS[r.game_id] = ses(nk(r.referee)); CF[r.game_id] = fre(int(r.home_club_id), int(r.away_club_id), r.competition_id)
    for r in B:
        h, a = int(r.home_club_id), int(r.away_club_id); gh, ga = r.home_club_goals, r.away_club_goals; w = 1. if gh > ga else .5 if gh == ga else 0.; e = 1 / (1 + 10 ** (-(E[h] - E[a] + 60) / 400)); L = liga(r.competition_id)
        g_, o_, x_ = min(gh + ga, 7) - L[0], float(gh > 0 and ga > 0) - L[1], float(gh == ga) - L[2]; n = nk(r.referee); q = SE.setdefault(n, [0, 0., 0., 0., 0., 0, 0., 0., 0.]) if n else None; i = OD.get(r.game_id)
        if q is not None: q[0] += 1; q[1] += g_; q[2] += o_; q[3] += w - e; q[4] += x_
        if i is not None:
            p = X[i, [P.NAZWY.index('lh'), P.NAZWY.index('la')]]
            if q is not None: q[8] += min(gh + ga, 7) - float(p.sum())                                                       # gole ponad to, czego model spodziewał się po tych drużynach przed meczem
            s = W[i].get('s')
            if s and s[iF][0] is not None and s[iK][0] is not None:
                f, k = sum(s[iF]) - L[4], sum(s[iK]) - L[5]; L[6] += 1; al = max(.01, 1 / (L[6] + 10)); L[4] += al * f; L[5] += al * k
                if q is not None: q[5] += 1; q[6] += f; q[7] += k
        x = 22 * (1 + .5 * math.log1p(abs(gh - ga))) * (w - e); E[h] += x; E[a] -= x; L[3] += 1; al = max(.01, 1 / (L[3] + 10)); L[0] += al * g_; L[1] += al * o_; L[2] += al * x_
        if r.attendance and r.attendance > 50:
            z = math.log(r.attendance); u = FR.setdefault(h, [z, z, z, 0]); u[0] += .12 * (z - u[0]); u[1] += .4 * (z - u[1]); u[2] = max(u[2], z); u[3] += 1; v = LF.setdefault(r.competition_id, [z]); v[0] += .01 * (z - v[0])
print('sędziów', len(SE), 'z ≥30 meczami', sum(q[0] >= 30 for q in SE.values()), 'klubów z frekwencją', len(FR), flush=True)
S_, F_ = np.full((len(W), len(ZS)), nan, 'float32'), np.full((len(W), len(ZF)), nan, 'float32')
for i, r in PAR_.items(): S_[i] = CS[r.game_id]; F_[i] = CF[r.game_id]
ma = np.zeros(len(W), bool); ma[list(PAR_)] = True; ma &= np.isfinite(S_[:, 0]); ok = nx >= 5
if PROBA: ok = X[:, P.NAZWY.index('nmin')] >= 1
print('meczów z sędzią', int(ma.sum()), 'z relacją', int((ma & ok).sum()), 'sędzia ≥30 meczów', int((ma & ok & (S_[:, 0] >= 30)).sum()), 'z frekwencją obu', int((ma & ok & np.isfinite(F_[:, 2])).sum()), flush=True)

# ------------------------------------------------ sprawdzian kroczący: cztery sezony, nauka tylko na wcześniejszych, te same mecze
ILE = {'1': 400, '2': 450, 'BTTS': 330, 'O25': 260}; w4 = os.cpu_count() or 2; ll = lambda p, y: -(y * np.log(p) + (1 - y) * np.log(1 - p)); rg = np.random.RandomState(7)
per = np.arange(len(W)); I = np.where(ma)[0]; per[I] = rg.permutation(I)
GR = {'sędzia': S_, 'sędzia losowo': S_[per], 'frekwencja': F_, 'frekwencja losowo': F_[per]}; RE = {c: [] for c in ILE}; WY = {(g_, c): [] for g_ in GR for c in ILE}
OK = [(f'{y}-07-10', f'{y + 1}-07-10') for y in (2022, 2023, 2024, 2025)] if not PROBA else [('2026-05-01', '2026-07-10')]
for a, b in OK:
    ta, tb = P.dzien(a + 'T00:00'), P.dzien(b + 'T00:00'); tr, te = ok & (t < ta), ok & ma & (t >= ta) & (t < tb); print(a, 'nauka', int(tr.sum()), 'sprawdzian', int(te.sum()), flush=True)
    for c, il in ILE.items():
        f = lambda A: np.mean([lgb.train(dict(N.PAR, objective='binary', seed=s, num_threads=w4), lgb.Dataset(A[tr], Y[c][tr]), il).predict(A[te]) for s in range(NAS)], 0); y = Y[c][te]; pb = f(X); p0 = ll(pb, y); RE[c].append(np.c_[y - pb, pb * (1 - pb), S_[te], F_[te]])
        for g_, A in GR.items(): WY[(g_, c)].append(p0 - ll(f(np.hstack([X, A])), y))
        print(' ', c, {g_: '%+.0f' % (1e5 * WY[(g_, c)][-1].mean()) for g_ in GR}, flush=True)
zz = lambda d: f'{1e5 * d.mean():+.1f} (z={d.mean() / d.std() * len(d) ** .5:.1f}, n={len(d)})'
for g_ in GR: print('WYNIK', g_, {c: zz(np.concatenate(WY[(g_, c)])) for c in ILE}, flush=True)
for g_ in ('sędzia', 'frekwencja'): print('KONTRA LOSOWE', g_, {c: zz(np.concatenate(WY[(g_, c)]) - np.concatenate(WY[(g_ + ' losowo', c)])) for c in ILE}, flush=True)
# czy zwykły model myli się zgodnie ze skłonnością sędziego / wielkością klubu? (bez uczenia)
for c in ILE:
    q = np.concatenate(RE[c]); r, v = q[:, 0], q[:, 1]; o = {}
    for j, nz in enumerate(ZS + ZF):
        x = q[:, 2 + j].copy(); k = np.isfinite(x); x[k] -= x[k].mean() if j >= len(ZS) or nz in ('s_n', 's_nrel') else 0; x[~k] = 0; o[nz] = round(float((r * x).sum() / max((v * x * x).sum(), 1e-9) ** .5), 1)
    print('BŁĄD MODELU (z)', c, o, flush=True)
