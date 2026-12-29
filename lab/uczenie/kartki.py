# Nocne badanie 29.12.2026: ZAWIESZENIA ZA KARTKI i GRA W OSŁABIENIU (czerwone kartki w poprzednich meczach).
# Źródło: Transfermarkt/transfermarkt-datasets (CC0): games.csv, game_events.csv (kartki z minutą i numerem żółtej), appearances.csv (minuty). Klub ESPN ↔ klub TM: nazwa + zgodność DAT meczów (nigdy wynik).
# Zawieszony = wyrzucony w ostatnim meczu klubu w tych samych rozgrywkach albo ukarany tam żółtą, po której w tej lidze dotąd (tylko z meczów wcześniejszych) prawie nikt nie grał w następnym meczu.
# Data w TM bywa o dzień wcześniejsza niż w ESPN (mecze po północy UTC), dlatego liczą się tylko mecze TM sprzed co najmniej 2 dni – inaczej wszedłby ten sam mecz.
# WARUNEK ZAPISANY PRZED URUCHOMIENIEM (pełny model, sezony 2022/23–2025/26): z ≥ 2 w co najmniej jednym pytaniu i nic ≤ −1,5; potem to samo pytanie na 2018/19–2021/22 z ≥ 1,6 i nic ≤ −1,5.
import os, sys, re, io, math, json, unicodedata, collections, bisect; sys.path.insert(0, 'typer')
import numpy as np, pandas as pd, requests, lightgbm as lgb, nauka_przebieg as N, przebieg as P
from rapidfuzz import process, fuzz
PROBA = os.environ.get('PROBA'); U = 'https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/'
def csv(n):
    if PROBA: return pd.read_csv(f'{PROBA}/{n}.csv.gz', low_memory=False)
    R = requests.get(U + n + '.csv.gz', timeout=300); R.raise_for_status(); return pd.read_csv(io.BytesIO(R.content), compression='gzip', low_memory=False)
G = csv('games'); G = G[G.competition_type != 'national_team_competition'].drop_duplicates('game_id').drop_duplicates(['date', 'home_club_id', 'away_club_id']).dropna(subset=['home_club_id', 'away_club_id'])
dn = lambda s: (pd.to_datetime(s, errors='coerce') - pd.Timestamp('2010-01-01')).dt.days
G['t'] = dn(G.date); G = G.sort_values(['t', 'game_id'], kind='stable'); print('TM meczów', len(G), G.date.min(), G.date.max(), flush=True)
if PROBA:                                                                   # próba na miejscu: mecze z samego TM udają bazę ESPN (tylko sprawdzenie, czy skrypt działa)
    N.mecze = lambda: [dict(id=str(r.game_id), d=r.date + 'T15:00', l=str(r.competition_id), hi='e%d' % r.home_club_id, ai='e%d' % r.away_club_id, h=str(r.home_club_name), a=str(r.away_club_name), gh=int(r.home_club_goals), ga=int(r.away_club_goals), p=[]) for r in G[(G.t > 4000) & G.home_club_name.notna() & G.away_club_name.notna()].itertuples()]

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

# ------------------------------------------------ cechy: kartki z meczów sprzed co najmniej 2 dni
E = csv('game_events'); E = E[(E.type == 'Cards') & E.game_id.isin(set(G.game_id))].drop_duplicates('game_event_id'); x = E.description.fillna('').str.extract(r'^\s*(?:(\d+)\.\s*)?([^,]*)'); E['nr'] = pd.to_numeric(x[0]).fillna(0).astype(int); E['cz'] = x[1].str.strip().isin(['Red card', 'Second yellow'])
KK = collections.defaultdict(list)
for r in E.itertuples(): KK[(int(r.game_id), int(r.club_id) if r.club_id == r.club_id else -1)].append((int(r.player_id) if r.player_id == r.player_id else -1, bool(r.cz), int(r.nr), float(r.minute) if r.minute == r.minute and r.minute >= 0 else 75.))
zk = set(E.game_id.astype(int)); A_ = csv('appearances'); A_ = A_[A_.game_id.isin(set(G.game_id))]; MI = collections.defaultdict(dict)
for g_, c_, p_, m_ in zip(A_.game_id, A_.player_club_id, A_.player_id, A_.minutes_played): MI[(int(g_), int(c_))][int(p_)] = float(m_)
nan = float('nan'); ZN = ['zaw_n', 'zaw_waga', 'zol_n', 'zol_waga', 'oslab', 'przew', 'oslab_f', 'przew_f']; J = len(ZN); CZ, STN, KL = collections.defaultdict(list), collections.defaultdict(list), {}
REG = collections.defaultdict(lambda: [0, 0]); ost = {}; hist = collections.defaultdict(list); fo = collections.defaultdict(lambda: [0., 0., 0]); spr = [0, 0]
def waga(k, p): v = [MI[(g, k)] for g in hist[k][-10:] if (g, k) in MI]; return sum(q.get(p, 0.) for q in v) / (90 * len(v)) if len(v) >= 4 else nan
for r in G.itertuples():                                                    # po kolei w czasie; stan po meczu zapisany z jego dniem
    g, h, a, l, d = int(r.game_id), int(r.home_club_id), int(r.away_club_id), r.competition_id, int(r.t); KL[(h, a, d)] = l
    for k, o in ((h, a), (a, h)):
        u = ost.get((k, l))
        if u and d - u[0] <= 40 and (g, k) in MI and MI[(g, k)]:
            for p, cz, nr, _ in u[1]:
                if not cz: q = REG[(l, nr)]; q[0] += p in MI[(g, k)]; q[1] += 1
                elif r.competition_type == 'domestic_league': spr[0] += p in MI[(g, k)]; spr[1] += 1
    for k, o in ((h, a), (a, h)):
        if g not in zk: ost[(k, l)] = (d, []); hist[k].append(g); CZ[(k, l)].append((d, None)); continue
        w = KK.get((g, k), []); w2 = KK.get((g, o), []); cz = {x[0] for x in w if x[1]}; w = [x for x in w if x[1] or x[0] not in cz]; ost[(k, l)] = (d, w); hist[k].append(g)
        zo = [x[0] for x in w if not x[1] and x[2] >= 3 and REG[(l, x[2])][1] >= 30 and REG[(l, x[2])][0] / REG[(l, x[2])][1] < .35]
        s = lambda v: sum(waga(k, p) for p in v) if v else 0.; m1, m2 = (sum(max(95 - x[3], 0) for x in z if x[1]) for z in (w, w2)); f = fo[k]; f[0] += .25 * (m1 - f[0]); f[1] += .25 * (m2 - f[1]); f[2] += 1
        CZ[(k, l)].append((d, (len(cz), s(cz), len(zo), s(zo)))); STN[k].append((d, (m1, m2, f[0], f[1], f[2])))
print('kontrola: wyrzucony zagrał w następnym meczu ligi', round(spr[0] / max(spr[1], 1), 3), 'z', spr[1], '| żółte dające karę', sorted((k[0], k[1], round(q[0] / q[1], 2), q[1]) for k, q in REG.items() if k[1] >= 3 and q[1] >= 100 and q[0] / q[1] < .35), flush=True)
def przed(v, d, ile):
    i = bisect.bisect_left(v, d - 1, key=lambda z: z[0]) - 1; return v[i][1] if i >= 0 and d - v[i][0] <= ile else None      # tylko dzień ≤ d − 2
def ces(k, l, d):
    u, w = przed(CZ.get((k, l), []), d, 100), przed(STN.get(k, []), d, 100)
    return None if u is None or w is None or w[4] < 5 else list(u) + list(w[:4])
V = np.full((len(W), 2 * J + 3), nan, 'float32')
for i, b in enumerate(W):
    h, a = mp.get(b['hi']), mp.get(b['ai'])
    if h is None or a is None: continue
    d = int(t[i]); l = next((KL[(h, a, q)] for q in (d, d - 1, d + 1) if (h, a, q) in KL), None)
    if l is None: continue
    u, v = ces(h, l, d), ces(a, l, d)
    if u and v: V[i] = u + v + [u[1] + u[3] - v[1] - v[3], (u[6] - u[7]) - (v[6] - v[7]), u[0] + u[2] + v[0] + v[2]]
ok = nx >= 5; ma = np.isfinite(V[:, 0])
if PROBA: ok = X[:, P.NAZWY.index('nmin')] >= 1
print('meczów z kartkami', int(ma.sum()), 'z relacją', int((ma & ok).sum()), 'z choć jednym zawieszonym', int((ma & ok & (V[:, 2 * J + 2] > 0)).sum()), 'średnio', dict(zip(ZN, np.nanmean(V[ma][:, :J], 0).round(3))), flush=True)

# ------------------------------------------------ sprawdzian kroczący: pełny model (drzewa + sieci), nauka tylko na wcześniejszych, te same mecze
per = np.arange(len(W)); I = np.where(ma)[0]; per[I] = np.random.RandomState(7).permutation(I); GR = {'kartki': V, 'kartki losowo': V[per]}
ILE = {'1': 400, '2': 450, 'BTTS': 330, 'O25': 260}; CE = list(ILE); w4 = os.cpu_count() or 2; ll = lambda p, y: -(y * np.log(p) + (1 - y) * np.log(1 - p)); WYN, RE = {}, {}
zz = lambda d: f'{1e5 * d.mean():+.1f} (z={d.mean() / d.std() * len(d) ** .5:.1f}, n={len(d)})'
for s0 in ((2022, 2023, 2024, 2025, 2018, 2019, 2020, 2021) if not PROBA else (2025,)):
    ta, tb = P.dzien(f'{s0}-07-10T00:00'), P.dzien(f'{s0 + 1}-07-10T00:00'); tr, te = ok & (t < ta), ok & ma & (t >= ta) & (t < tb); o = 'główny 2022–25' if s0 >= 2022 else 'potwierdzenie 2018–21'; print(s0, 'nauka', int(tr.sum()), 'sprawdzian', int(te.sum()), flush=True)
    def f(A):
        D = {c: np.mean([lgb.train(dict(N.PAR, objective='binary', seed=100 + s, num_threads=w4), lgb.Dataset(A[tr], Y[c][tr]), ILE[c]).predict(A[te]) for s in range(6 if not PROBA else 1)], 0) for c in CE}; S = N.licz_sieci(N.ucz_sieci(A, Y, t, tr), A[te])
        return {c: (D[c], np.clip(.5 * D[c] + .5 * S[:, N.KOL.index(c)], 1e-3, .999)) for c in CE}
    p0 = f(X); mies = np.array([int(W[i]['d'][5:7]) for i in np.where(te)[0]])
    for c in CE: RE.setdefault((o, c), []).append(np.c_[Y[c][te] - p0[c][1], p0[c][1] * (1 - p0[c][1]), V[te], mies])
    for g_, A in GR.items():
        p = f(np.hstack([X, A]))
        for c in CE:
            for j, w in enumerate(('drzewa', 'pełny')): WYN.setdefault((o, w, g_, c), []).append(ll(p0[c][j], Y[c][te]) - ll(p[c][j], Y[c][te]))
        print(' ', g_, {c: '%+.0f / %+.0f' % tuple(1e5 * WYN[(o, w, g_, c)][-1].mean() for w in ('drzewa', 'pełny')) for c in CE}, '(drzewa / pełny)', flush=True)
for o in dict.fromkeys(k[0] for k in WYN):
    for w in ('pełny', 'drzewa'):
        for g_ in GR: print('WYNIK', o, w, g_, {c: zz(np.concatenate(WYN[(o, w, g_, c)])) for c in CE}, flush=True)
    print('KONTRA LOSOWE', o, {c: zz(np.concatenate(WYN[(o, 'pełny', 'kartki', c)]) - np.concatenate(WYN[(o, 'pełny', 'kartki losowo', c)])) for c in CE}, flush=True)
    for c in CE:
        q = np.concatenate(RE[(o, c)]); r, v, B = q[:, 0], q[:, 1], q[:, 2:-1]; e = {}
        for j, nz in ((2 * J, 'zawieszeni gosp−gość'), (2 * J + 1, 'osłabienie gosp−gość'), (2 * J + 2, 'zawieszonych razem')):
            x = B[:, j].copy(); k = np.isfinite(x); x[k] -= x[k].mean(); x[~k] = 0; e[nz] = round(float((r * x).sum() / (v * x * x).sum() ** .5), 1)
        print('BŁĄD MODELU (z)', o, c, e, flush=True)
    m = np.concatenate(RE[(o, '1')])[:, 2 + 2 * J + 2]
    for nz, k in (('ktoś zawieszony', m > 0), ('nikt', m == 0)): print('GDZIE ZYSK', o, nz, {c: zz(np.concatenate(WYN[(o, 'pełny', 'kartki', c)])[k]) for c in CE}, flush=True)
