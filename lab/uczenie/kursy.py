# Nocne badanie 30.12.2026: SIŁA DRUŻYN WEDŁUG BUKMACHERÓW – kursy z POPRZEDNICH meczów drużyny (nigdy z tego, który przewidujemy).
# Źródło: kursy przedmeczowe z ESPN po id meczu (kursy_pobierz.py, od 7.2022). Z 1X2 i linii goli wyliczane są oczekiwane gole obu drużyn, z nich ocena ataku i obrony każdej drużyny.
# WARUNEK ZAPISANY PRZED URUCHOMIENIEM (pełny model, te same mecze, nauka tylko na wcześniejszych): sezony 2024/25–2026/27: z ≥ 2 w co najmniej jednym pytaniu i nic ≤ −1,5;
# potem potwierdzenie na 2023/24: w tym samym pytaniu z ≥ 1,6 i nic ≤ −1,5. Osobno (tylko podgląd): czy zostaje zysk, gdy zna się kurs na TEN mecz (mieszanka 70% rynek + 30% model, jak w aplikacji).
import os, sys, json, gzip, glob, math, collections; sys.path.insert(0, 'typer')
import numpy as np, lightgbm as lgb, nauka_przebieg as N, przebieg as P
PROBA = os.environ.get('PROBA'); nan = float('nan')

# ------------------------------------------------ kurs → oczekiwane gole (siatka Poissona)
SI = np.exp(np.linspace(math.log(.12), math.log(5), 130)); K = 13; fk = np.array([math.factorial(k) for k in range(K)], float); PO = np.exp(-SI)[:, None] * SI[:, None] ** np.arange(K) / fk; a_, b_ = np.meshgrid(range(K), range(K), indexing='ij')
siat = lambda m: np.einsum('ik,kl,jl->ij', PO, m.astype(float), PO, optimize=True)
G1, G2, GX = siat(a_ > b_), siat(a_ < b_), siat(a_ == b_); GO = {l: siat(a_ + b_ > l) for l in (.5, 1.5, 2.5, 3.5, 4.5, 5.5)}; LG = lambda p: np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
T12, TX, TO = np.log(G1 / G2), LG(GX), {l: LG(v) for l, v in GO.items()}; GB = np.outer(1 - np.exp(-SI), 1 - np.exp(-SI))
im = lambda a: nan if a is None or abs(a) < 100 else 100 / (a + 100) if a > 0 else -a / (-a + 100)
def gole(x):
    """Jeden bukmacher → (log goli gosp., log goli gościa) albo None."""
    h, d, a = (im(v) for v in x['ml'])
    if not (h == h and a == a): return None
    s = h + a + (d if d == d else 0)
    if d == d and not .97 < s < 1.25: return None                           # śmieci i kursy z trakcie meczu bez marży
    if d != d and not .55 < s < 1.05: return None
    if d == d and not .04 < d / s < .5: return None                         # remis prawie pewny albo prawie wykluczony = kurs z końcówki
    e = (T12 - math.log(h / a)) ** 2; ma = False
    l, o, u = x['g']; o, u = im(o), im(u)
    if l in TO and o == o and u == u and .97 < o + u < 1.25: e = e + (TO[l] - math.log(o / u)) ** 2; ma = True
    if d == d: e = e + (.25 if ma else 1) * (TX - LG(d / s)) ** 2
    elif not ma: return None
    i, j = np.unravel_index(np.argmin(e), e.shape); return (math.log(SI[i]), math.log(SI[j])) if e[i, j] < .3 else None

W = N.mecze(); KU = {}
for f in glob.glob('kursy/*.json.gz'): KU.update(json.load(gzip.open(f)))
if PROBA:                                                                   # próba na miejscu: sztuczna liga ze znaną siłą
    R = np.random.RandomState(0); sl = {str(i): R.normal(0, .35, 2) for i in range(120)}; W = []; dz = 0
    for q in range(26000):
        i, j = R.choice(120, 2, replace=False); d_ = P.dt.datetime(2019, 7, 1) + P.dt.timedelta(days=int(q / 9.6)); lh, la = math.exp(.35 + sl[str(i)][0] - sl[str(j)][1]), math.exp(.1 + sl[str(j)][0] - sl[str(i)][1]); W.append(dict(id=str(q), d=d_.strftime('%Y-%m-%dT15:00'), l=str(i % 1), hi=str(i), ai=str(j), h='h', a='a', gh=int(R.poisson(lh)), ga=int(R.poisson(la)), p=[], s=[[1., 1.]] * P.N))
        x, y = np.argmin(abs(SI - lh)), np.argmin(abs(SI - la)); A = lambda p: (lambda k: -100 * k / (1 - k) if k > .5 else 100 * (1 - k) / k)(min(p * 1.05, .97)); KU[str(q)] = [dict(b='1', n='proba', ml=[A(G1[x, y]), A(GX[x, y]), A(G2[x, y])], g=[2.5, A(GO[2.5][x, y]), A(1 - GO[2.5][x, y])], ot=[None] * 3)] if R.rand() < .8 else []
M, X = N.macierz(W); Y = N.cele(W); t = np.array([P.dzien(b['d']) for b in W]); nx = X[:, P.NAZWY.index('nx')]; ok = nx >= 5
print('meczów', len(W), 'z relacją', int(ok.sum()), 'sprawdzonych kursów', len(KU), 'z kursem', sum(bool(v) for v in KU.values()), flush=True)

# ------------------------------------------------ kontrola kursów: czy są sprzed meczu (kurs z trakcie dawałby za dobrą trafność)
RY = np.full((len(W), 2), nan); BU = collections.defaultdict(list)
for i, b in enumerate(W):
    v = []
    for x in KU.get(b['id'], []):
        z = gole(x)
        if z: v.append(z); BU[(x['n'], b['d'][:4])].append((i, *z))
    if v: RY[i] = np.median(np.array(v), 0)
idx = lambda l: np.clip(np.round((np.asarray(l) - math.log(SI[0])) / (math.log(SI[-1] / SI[0]) / (len(SI) - 1))).astype(int), 0, len(SI) - 1)
def rynek(l): i, j = idx(l[:, 0]), idx(l[:, 1]); return {'1': G1[i, j], '2': G2[i, j], 'BTTS': GB[i, j], 'O25': GO[2.5][i, j]}
ll = lambda p, y: -(y * np.log(np.clip(p, 1e-3, .999)) + (1 - y) * np.log(1 - np.clip(p, 1e-3, .999)))
r1 = np.array([(b['gh'] > b['ga']) * 0 + (b['gh'] == b['ga']) * 1 + (b['gh'] < b['ga']) * 2 for b in W])
def opis(I, l): p = rynek(l); q = np.c_[p['1'], 1 - p['1'] - p['2'], p['2']]; return f"n={len(I)} 1X2 logloss {-np.log(np.clip(q[np.arange(len(I)), r1[I]], 1e-3, 1)).mean():.4f}, „1” {p['1'].mean():.3f}/{Y['1'][I].mean():.3f}, ponad 2,5 {p['O25'].mean():.3f}/{Y['O25'][I].mean():.3f}, BTTS {p['BTTS'].mean():.3f}/{Y['BTTS'][I].mean():.3f}"
for k in sorted(BU):
    if len(BU[k]) >= 300: v = np.array(BU[k]); print('KURSY', *k, opis(v[:, 0].astype(int), v[:, 1:]), flush=True)
mk = np.isfinite(RY[:, 0])
for r in sorted({b['d'][:4] for b in W}):
    I = np.where(mk & np.array([b['d'][:4] == r for b in W]))[0]
    if len(I) > 50: print('RAZEM', r, opis(I, RY[I]), flush=True)

# ------------------------------------------------ ocena drużyny z kursów poprzednich meczów
ZN = ['eh', 'ea', 'roz', 'suma', 'p1', 'p2', 'pbtts', 'po25'] + [f'{x}_{q}' for x in 'ha' for q in ('at', 'ob', 'n', 'dni', 'ruch', 'szcz')]; V = np.full((len(W), len(ZN)), nan, 'float32'); T, L = {}, {}
for i, b in enumerate(W):
    l = L.setdefault(b['l'], [.28, .25, 0]); h, a = (T.setdefault(k, [0., 0., 0, None, 0., 0.]) for k in (b['hi'], b['ai'])); eh, ea = l[0] + l[1] / 2 + h[0] + a[1], l[0] - l[1] / 2 + a[0] + h[1]      # [atak, strata obrony, n, dzień, ruch ostatnio, wynik ponad kurs]
    if h[2] >= 5 and a[2] >= 5 and t[i] - h[3] < 250 and t[i] - a[3] < 250:
        z = rynek(np.array([[eh, ea]])); V[i] = [eh, ea, eh - ea, math.exp(eh) + math.exp(ea), z['1'][0], z['2'][0], z['BTTS'][0], z['O25'][0]] + [v for q in (h, a) for v in (q[0], q[1], min(q[2], 60), min(t[i] - q[3], 99), q[4], q[5])]
    if not mk[i]: continue
    r, s = RY[i][0] - eh, RY[i][1] - ea; r, s = max(min(r, 1), -1), max(min(s, 1), -1); w = b['gh'] - b['ga'] - math.exp(RY[i][0]) + math.exp(RY[i][1]); g = lambda q: max(.28, 1.1 / (q[2] + 1.3)) * .5
    x, y = g(h), g(a); l[2] += 1; c = max(.004, .5 / (l[2] + 10)); l[0] += c * (r + s) / 2; l[1] += c * (r - s)
    for q, u, v, k, z in ((h, r, s, x, w), (a, s, r, y, -w)): q[0] += k * u; q[1] += k * v; q[2] += 1; q[3] = t[i]; q[4] += .3 * (u - v - q[4]); q[5] += .15 * (max(min(z, 3), -3) - q[5])
ma = np.isfinite(V[:, 0]); print('z oceną z kursów', int(ma.sum()), 'z relacją', int((ma & ok).sum()), 'według lat', dict(collections.Counter(W[i]['d'][:4] for i in np.where(ma & ok)[0])), flush=True)
q = ma & mk; print('przewidywanie kursu z ocen (korelacja przewagi)', round(float(np.corrcoef(V[q, 2], RY[q, 0] - RY[q, 1])[0, 1]), 3), 'sumy goli', round(float(np.corrcoef(V[q, 3], np.exp(RY[q]).sum(1))[0, 1]), 3), flush=True)

# ------------------------------------------------ sprawdzian kroczący: pełny model, te same mecze z grupą i bez
per = np.arange(len(W)); I = np.where(ma)[0]; per[I] = np.random.RandomState(7).permutation(I); GR = {'rynek': V, 'rynek losowo': V[per]}
ILE = {'1': 400, '2': 450, 'BTTS': 330, 'O25': 260}; CE = list(ILE); w4 = os.cpu_count() or 2; WYN = {}; sg = lambda x: 1 / (1 + np.exp(-x))
zz = lambda d: f'{1e5 * d.mean():+.0f} (z={d.mean() / d.std() * len(d) ** .5:.1f}, n={len(d)})'
dod = lambda *k_v: WYN.setdefault(k_v[:-1], []).append(k_v[-1])
for s0 in ((2024, 2025, 2026, 2023) if not PROBA else (2025,)):
    ta, tb = P.dzien(f'{s0}-07-10T00:00'), P.dzien(f'{s0 + 1}-07-10T00:00'); tr, te = ok & (t < ta), ok & ma & (t >= ta) & (t < tb); o = 'główny 2024–26' if s0 >= 2024 else 'potwierdzenie 2023'; print(s0, 'nauka', int(tr.sum()), 'w tym z ocenami', int((tr & ma).sum()), 'sprawdzian', int(te.sum()), flush=True)
    def f(A):
        D = {c: np.mean([lgb.train(dict(N.PAR, objective='binary', seed=100 + s, num_threads=w4), lgb.Dataset(A[tr], Y[c][tr]), ILE[c]).predict(A[te]) for s in range(6 if not PROBA else 1)], 0) for c in CE}; S = N.licz_sieci(N.ucz_sieci(A, Y, t, tr), A[te])
        return {c: (D[c], np.clip(.5 * D[c] + .5 * S[:, N.KOL.index(c)], 1e-3, .999)) for c in CE}
    p0 = f(X); m = mk[te]; R0 = rynek(RY[te][m]); mie = lambda p, c, w: sg((1 - w) * LG(R0[c]) + w * LG(p[m])); yy = {c: Y[c][te] for c in CE}; z0 = {c: Y[c][tr].mean() for c in CE}
    for c in CE: dod(o, 'WIEDZA modelu bez grupy', c, ll(np.full(te.sum(), z0[c]), yy[c]) - ll(p0[c][1], yy[c])); dod(o, 'TEN SAM MECZ: kurs lepszy od modelu', c, ll(p0[c][1][m], yy[c][m]) - ll(R0[c], yy[c][m])); dod(o, 'TEN SAM MECZ: mieszanka 30% starego modelu kontra sam kurs', c, ll(R0[c], yy[c][m]) - ll(mie(p0[c][1], c, .3), yy[c][m]))
    for g_, A in GR.items():
        p = f(np.hstack([X, A]))
        for c in CE:
            for j, w in enumerate(('drzewa', 'pełny')): dod(o, f'WYNIK {w} {g_}', c, ll(p0[c][j], yy[c]) - ll(p[c][j], yy[c]))
            dod(o, f'TEN SAM MECZ: mieszanka 30% nowego kontra 30% starego ({g_})', c, ll(mie(p0[c][1], c, .3), yy[c][m]) - ll(mie(p[c][1], c, .3), yy[c][m]))
        print(' ', g_, {c: '%+.0f / %+.0f' % tuple(1e5 * WYN[(o, f'WYNIK {w} {g_}', c)][-1].mean() for w in ('drzewa', 'pełny')) for c in CE}, '(drzewa / pełny)', flush=True)
for o, n in dict.fromkeys(k[:2] for k in WYN): print(o, '|', n, {c: zz(np.concatenate(WYN[(o, n, c)])) for c in CE}, flush=True)
