# Nocne badanie 28.12.2026: TRANSFERY – przebudowa kadry (kto przyszedł, kto odszedł, za ile, największa strata, wydatki).
# Źródło: Transfermarkt/transfermarkt-datasets (CC0), transfers.csv + games.csv (stan 5.09.2026). Klub ESPN ↔ klub TM: nazwa + zgodność DAT meczów (nigdy wynik).
# Liczą się tylko transfery z datą WCZEŚNIEJSZĄ niż dzień meczu; wartość piłkarza z dnia transferu. Zbiór ma pełne kadry tylko klubów z objętych lig, a piłkarz spoza nich
# trafia do niego dopiero, gdy później się przebije (= wiedza z przyszłości), więc bierzemy klub tylko, gdy grał w objętej lidze w ostatnich 400 dniach PRZED meczem i też rok wcześniej.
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

# ------------------------------------------------ cechy: transfery sprzed dnia meczu
T = csv('transfers'); T['t'] = dn(T.transfer_date); T = T.dropna(subset=['t']).drop_duplicates(['player_id', 'transfer_date', 'from_club_id', 'to_club_id']).sort_values('t', kind='stable'); T['w'] = T.market_value_in_eur.fillna(0.); T['f'] = T.transfer_fee.fillna(0.)
WE, WY_ = collections.defaultdict(list), collections.defaultdict(list)
for r in T.itertuples(): WE[int(r.to_club_id)].append((int(r.t), r.w, r.f, r.player_id)); WY_[int(r.from_club_id)].append((int(r.t), r.w, r.f, r.player_id))
LD = collections.defaultdict(list)
for r in G[G.competition_type == 'domestic_league'].itertuples(): LD[int(r.home_club_id)].append(r.t); LD[int(r.away_club_id)].append(r.t)
for v in LD.values(): v.sort()
gral = lambda k, a, b: bisect.bisect_left(LD.get(k, []), b) > bisect.bisect_left(LD.get(k, []), a)
K = P.Dodatki(); nan = float('nan'); ZN = ['przyszlo', 'odeszlo', 'w_przysz', 'w_odesz', 'w_saldo', 'gwiazda', 'saldo30', 'wydane']; J = len(ZN)
okno = lambda v, a, b: v[bisect.bisect_left(v, (a,)):bisect.bisect_left(v, (b,))]          # [a, b) – dzień meczu nie wchodzi
def ces(i, k, d, tekst):
    if k is None or not gral(k, d - 400, d) or not gral(k, d - 765, d - 365): return None
    S = math.exp(K._kadra(i, tekst)[0]) if np.isfinite(K._kadra(i, tekst)[0]) else nan
    p, o, p3, o3, r = okno(WE[k], d - 150, d), okno(WY_[k], d - 150, d), okno(WE[k], d - 30, d), okno(WY_[k], d - 30, d), okno(WE[k], d - 400, d); s = lambda v: sum(x[1] for x in v) / S
    return [len(p), len(o), s(p), s(o), s(p) - s(o), max([x[1] for x in o], default=0) / S, s(p3) - s(o3), sum(x[2] for x in r) / S]
V = np.full((len(W), 2 * J + 3), nan, 'float32')
for i, b in enumerate(W):
    h, a = mp.get(b['hi']), mp.get(b['ai'])
    if h is None or a is None or t[i] > dn(pd.Series(['2026-09-01']))[0]: continue
    u, v = ces(b['hi'], h, int(t[i]), b['d']), ces(b['ai'], a, int(t[i]), b['d'])
    if u and v: V[i] = u + v + [u[4] - v[4], u[7] - v[7], u[0] + u[1] + v[0] + v[1]]
V = np.where(np.isfinite(V), np.clip(V, -60, 60), nan); ok = nx >= 5; ma = np.isfinite(V[:, 0])
if PROBA: ok = X[:, P.NAZWY.index('nmin')] >= 1
print('meczów z transferami', int(ma.sum()), 'z relacją', int((ma & ok).sum()), 'z wartością kadry', int((ma & ok & np.isfinite(V[:, 4])).sum()), dict(zip(ZN, np.nanmedian(V[ma][:, :J], 0).round(2))), flush=True)

# ------------------------------------------------ sprawdzian kroczący: pełny model (drzewa + sieci), nauka tylko na wcześniejszych, te same mecze
per = np.arange(len(W)); I = np.where(ma)[0]; per[I] = np.random.RandomState(7).permutation(I); GR = {'transfery': V, 'transfery losowo': V[per]}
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
    print('KONTRA LOSOWE', o, {c: zz(np.concatenate(WYN[(o, 'pełny', 'transfery', c)]) - np.concatenate(WYN[(o, 'pełny', 'transfery losowo', c)])) for c in CE}, flush=True)
    for c in CE:
        q = np.concatenate(RE[(o, c)]); r, v, B = q[:, 0], q[:, 1], q[:, 2:-1]; e = {}
        for j, nz in ((2 * J, 'saldo gosp−gość'), (2 * J + 1, 'wydatki gosp−gość'), (2 * J + 2, 'ruch kadrowy razem')):
            x = B[:, j].copy(); k = np.isfinite(x); x[k] -= x[k].mean(); x[~k] = 0; e[nz] = round(float((r * x).sum() / (v * x * x).sum() ** .5), 1)
        print('BŁĄD MODELU (z)', o, c, e, flush=True)
    m = np.concatenate(RE[(o, '1')])[:, -1]
    for nz, k in (('sierpień–październik', (m >= 8) & (m <= 10)), ('luty–kwiecień', (m >= 2) & (m <= 4))): print('GDZIE ZYSK', o, nz, {c: zz(np.concatenate(WYN[(o, 'pełny', 'transfery', c)])[k]) for c in CE}, flush=True)
