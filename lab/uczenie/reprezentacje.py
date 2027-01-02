# Nocne badanie 2.01.2027: REPREZENTACJE – boisko neutralne / kto naprawdę jest gospodarzem oraz wieloletnia siła kadr (od 1872 r., razem ze sparingami, których nasza baza nie ma).
# Źródło: github.com/martj42/international_results (CC0, ok. 50 tys. meczów). Łączenie: nazwa reprezentacji + para + data ±1 dzień, NIGDY wynik (zgodność wyniku tylko wypisana do kontroli).
# Oceny liczone są wyłącznie z meczów sprzed co najmniej 2 dni. O samym meczu używane jest tylko to, co wiadomo wcześniej: gospodarz / boisko neutralne.
# Stałe ocen (tempo uczenia, przewaga gospodarza) dobrane na latach 1990–2011, czyli przed okresem naszego modelu.
# WARUNEK ZAPISANY PRZED URUCHOMIENIEM (pełny model, grupa „razem”, mecze reprezentacji, sezony 2022/23–2026/27): z ≥ 2 choć w jednym pytaniu i nic ≤ −1,5;
#   na POZOSTAŁYCH meczach (kluby) nic ≤ −2; potwierdzenie 2018/19–2021/22: to samo pytanie z ≥ 1,6 i nic ≤ −1,5. Przetasowana grupa musi wyjść w okolicach zera (albo na minusie).
#   Podgrupy „gospodarz” i „siła” (tylko drzewa) to podgląd, nie decyzja.
import os, sys, io, csv, math, bisect, unicodedata, collections; sys.path.insert(0, 'typer')
import numpy as np, requests, lightgbm as lgb, nauka_przebieg as N, przebieg as P
PROBA = os.environ.get('PROBA'); nan = float('nan'); URL = 'https://raw.githubusercontent.com/martj42/international_results/master/results.csv'
tx = open(PROBA, encoding='utf-8').read() if PROBA else requests.get(URL, timeout=60).content.decode('utf-8')
dz = lambda s: (P.dt.date.fromisoformat(s[:10]) - P.dt.date(2010, 1, 1)).days
I_ = sorted([(dz(r['date']), r['home_team'], r['away_team'], int(r['home_score']), int(r['away_score']), r['neutral'].upper() != 'TRUE', r['tournament'] == 'Friendly') for r in csv.DictReader(io.StringIO(tx)) if r['home_score'].isdigit() and r['away_score'].isdigit()], key=lambda r: r[0])

def nor(s): return ' '.join(''.join(c if c.isalnum() else ' ' for c in unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower().replace('&', ' and ')).split())
ALIAS = {'usa': 'united states', 'usmnt': 'united states', 'ireland': 'republic of ireland', 'rep of ireland': 'republic of ireland', 'czechia': 'czech republic', 'turkiye': 'turkey', 'bosnia herzegovina': 'bosnia and herzegovina', 'bosnia': 'bosnia and herzegovina', 'korea republic': 'south korea', 'korea dpr': 'north korea', 'congo dr': 'dr congo',
         'democratic republic of congo': 'dr congo', 'dr of congo': 'dr congo', 'congo brazzaville': 'congo', 'republic of congo': 'congo', 'cote d ivoire': 'ivory coast', 'cape verde islands': 'cape verde', 'cabo verde': 'cape verde', 'macedonia': 'north macedonia', 'fyr macedonia': 'north macedonia', 'swaziland': 'eswatini', 'chinese taipei': 'taiwan', 'kyrgyz republic': 'kyrgyzstan', 'uae': 'united arab emirates',
         'hong kong china': 'hong kong', 'timor leste': 'timor leste', 'east timor': 'timor leste', 'st kitts and nevis': 'saint kitts and nevis', 'st lucia': 'saint lucia', 'st vincent and the grenadines': 'saint vincent and the grenadines', 'st vincent and grenadines': 'saint vincent and the grenadines', 'st martin': 'saint martin', 'sint maarten': 'sint maarten', 'us virgin islands': 'united states virgin islands', 'sao tome e principe': 'sao tome and principe', 'guinea bissau': 'guinea bissau',
         'the gambia': 'gambia', 'trinidad tobago': 'trinidad and tobago', 'antigua barbuda': 'antigua and barbuda', 'faeroe islands': 'faroe islands', 'palestinian territories': 'palestine', 'brunei darussalam': 'brunei', 'burma': 'myanmar', 'curacao': 'curacao', 'turks and caicos': 'turks and caicos islands', 'central african rep': 'central african republic', 'ir iran': 'iran'}
NZ = {nor(x): x for r in I_ for x in r[1:3]}
kraj = lambda s: NZ.get(nor(s)) or NZ.get(ALIAS.get(nor(s), ''))

class Kadry:
    """Ocena reprezentacji: [elo, atak, strata obrony (ujemna), ile meczów, ostatni dzień, forma wobec oczekiwań, dni ostatnich meczów]."""
    def __init__(s): s.T = {}
    def t(s, k): return s.T.get(k) or [1500., 0., 0., 0, None, 0., []]
    def ocz(s, H, A, g):                                                       # g: 1 = gospodarz pierwszy, 0 = neutralnie, −1 = gospodarzem jest drugi
        c = lambda x: math.exp(min(max(x, -2.5), 2)); return c(.2 + .23 * g + H[1] - A[2]), c(.2 - .23 * g + A[1] - H[2]), 1 / (1 + 10 ** (-(H[0] - A[0] + 100 * g) / 400))
    def dodaj(s, r):
        d, h, a, gh, ga, dom, fr = r; H, A = s.T.setdefault(h, s.t(h)), s.T.setdefault(a, s.t(a)); lh, la, e = s.ocz(H, A, 1 if dom else 0); w = .8 if fr else 1.; z = 1. if gh > ga else .5 if gh == ga else 0.
        x = 30 * w * (1 + .5 * math.log1p(abs(gh - ga))) * (z - e); H[0] += x; A[0] -= x; c = lambda y: min(max(y, -3), 3); u, v = c(min(gh, 8) - lh), c(min(ga, 8) - la)
        for q, i, j, f in ((H, u, v, z - e), (A, v, u, e - z)): b = max(.06, .15 / (1 + q[3] / 3)) * w * .6; q[1] += b * i; q[2] -= b * j; q[3] += 1; q[4] = d; q[5] += .2 * (f - q[5]); q[6] = [y for y in q[6] if d - y <= 365] + [d]
    def cechy(s, h, a, g, d):
        H, A = s.t(h), s.t(a)
        if H[3] < 10 or A[3] < 10: return None
        lh, la, e = s.ocz(H, A, g); q = np.exp(-np.array([lh, la])); F = [np.array([m ** k * math.exp(-m) / math.factorial(k) for k in range(9)]) for m in (lh, la)]; M = np.outer(*F)
        return [g, abs(g), H[0], A[0], H[0] - A[0], e, lh, la, lh + la, math.log(lh / la), np.tril(M, -1).sum(), np.triu(M, 1).sum(), (1 - q[0]) * (1 - q[1]), sum(d - y <= 365 for y in H[6]), sum(d - y <= 365 for y in A[6]), min(d - H[4], 400), min(d - A[4], 400), H[5], A[5]]
ZN = ['gosp', 'nie_neutr', 'elo_h', 'elo_a', 'elo_roz', 'elo_p', 'gole_h', 'gole_a', 'gole_suma', 'gole_roz', 'p1', 'p2', 'obie', 'n365_h', 'n365_a', 'dni_h', 'dni_a', 'forma_h', 'forma_a']

if PROBA:                                                                     # próba na miejscu: mecze z CSV od 2013 jako „ESPN”, połowa z odwróconą parą przy boisku neutralnym
    R = np.random.RandomState(0); W = []
    for i, (d, h, a, gh, ga, dom, fr) in enumerate(I_):
        if d < 1100 or fr: continue
        if not dom and R.rand() < .5: h, a, gh, ga = a, h, ga, gh
        W.append(dict(id=str(i), d=(P.dt.datetime(2010, 1, 1) + P.dt.timedelta(days=d)).strftime('%Y-%m-%dT18:00'), l='1', hi=str(hash(h) % 10 ** 9), ai=str(hash(a) % 10 ** 9), h=h, a=a, gh=gh, ga=ga, p=[], s=[[1., 1.]] * P.N))
else: W = N.mecze()

M, X = N.macierz(W); Y = N.cele(W); t = np.array([P.dzien(b['d']) for b in W]); ok = X[:, P.NAZWY.index('nx')] >= 5
PARA = collections.defaultdict(list)
for r in I_: PARA[frozenset(r[1:3])].append(r)
V = np.full((len(W), len(ZN)), nan, 'float32'); K = Kadry(); j = 0; zg = nz_ = 0; br = collections.Counter(); ROZ = np.full(len(W), nan); ligi = collections.Counter(); ligi_n = collections.Counter(); LK = collections.defaultdict(set)
for i, b in enumerate(W):
    h, a = kraj(b['h']), kraj(b['a']); d = dz(b['d'])
    while j < len(I_) and I_[j][0] <= d - 2: K.dodaj(I_[j]); j += 1           # tylko mecze sprzed co najmniej 2 dni
    if not h or not a:
        if h or a: LK[b['l']].add(b['a'] if h else b['h'])
        continue
    C = [r for r in PARA.get(frozenset((h, a)), []) if abs(r[0] - d) <= 1]
    if len(C) != 1: nz_ += 1; br[b['l']] += 1; continue
    r = C[0]; g = 0 if not r[5] else 1 if r[1] == h else -1; c = K.cechy(h, a, g, d); ligi[b['l']] += 1; zg += (b['gh'], b['ga']) == ((r[3], r[4]) if r[1] == h else (r[4], r[3])); ligi_n[b['l']] += g == 0
    if c: V[i] = c
kr = np.isfinite(V[:, 0]); print('meczów', len(W), 'z relacją', int(ok.sum()), '| reprezentacje połączone', int(sum(ligi.values())), 'wynik zgodny (tylko kontrola)', round(zg / max(sum(ligi.values()), 1), 3), 'obie nazwy znane, brak meczu w zbiorze', nz_, dict(br.most_common(8)), flush=True)
print('z grupą i relacją', int((kr & ok).sum()), 'neutralne', int((kr & ok & (V[:, 1] == 0)).sum()), 'gospodarzem jest „gość”', int((kr & ok & (V[:, 0] == -1)).sum()), '| ligi (mecze, neutralne)', {l: (n, ligi_n[l]) for l, n in ligi.most_common(30)}, flush=True)
print('nazwy bez pary w rozgrywkach reprezentacji', {l: sorted(v)[:25] for l, v in LK.items() if ligi[l] >= 20}, flush=True)
for tx_, m in (('gospodarz u siebie', V[:, 0] == 1), ('neutralnie', V[:, 0] == 0), ('gospodarzem „gość”', V[:, 0] == -1)): print('ILE WYGRYWA PIERWSZY', tx_, int(m.sum()), {c: round(float(Y[c][m].mean()), 3) for c in ('1', '2', 'BTTS', 'O25')} if m.sum() else '', flush=True)

# ------------------------------------------------ sprawdzian kroczący
ILE = {'1': 400, '2': 450, 'BTTS': 330, 'O25': 260}; CE = list(ILE); w4 = os.cpu_count() or 2; WYN, ZB = {}, {}; per = np.arange(len(W)); I = np.where(kr)[0]; per[I] = np.random.RandomState(11).permutation(I); DOM = [0, 1]; SI = list(range(2, len(ZN)))
GR = {'razem': (V, 1), 'razem losowo': (V[per], 1), 'gospodarz': (V[:, DOM], 0), 'siła': (V[:, SI], 0)}
ll = lambda p, y: -(y * np.log(np.clip(p, 1e-3, .999)) + (1 - y) * np.log(1 - np.clip(p, 1e-3, .999))); zz = lambda d: f'{1e5 * d.mean():+.0f} (z={d.mean() / (d.std() + 1e-12) * len(d) ** .5:.1f}, n={len(d)})' if len(d) > 30 else 'mało'
for s0 in ((2022, 2023, 2024, 2025, 2026, 2018, 2019, 2020, 2021) if not PROBA else (2023,)):
    ta, tb = P.dzien(f'{s0}-07-10T00:00') - (40 if s0 % 2 == 0 else 0), P.dzien(f'{s0 + 1}-07-10T00:00') - (40 if s0 % 2 else 0)      # lata parzyste: turniej (MŚ, ME) w czerwcu w całości w nowym okresie
    tr, te = ok & (t < ta), ok & (t >= ta) & (t < tb); o = 'główny 2022–26' if s0 >= 2022 else 'potwierdzenie 2018–21'; print(s0, 'nauka', int(tr.sum()), 'w tym kadry', int((tr & kr).sum()), 'sprawdzian', int(te.sum()), 'kadry', int((te & kr).sum()), flush=True)
    def f(A, siec=1):
        T = {c: np.mean([lgb.train(dict(N.PAR, objective='binary', seed=100 + s, num_threads=w4), lgb.Dataset(A[tr], Y[c][tr]), ILE[c]).predict(A[te]) for s in range(6 if not PROBA else 1)], 0) for c in CE}; S = N.licz_sieci(N.ucz_sieci(A, Y, t, tr), A[te]) if siec else None
        return {c: (T[c], np.clip(.5 * T[c] + .5 * S[:, N.KOL.index(c)], 1e-3, .999) if siec else T[c]) for c in CE}
    p0 = f(X); ZB.setdefault(o, []).append((np.where(te)[0], {c: p0[c][1] for c in CE}))
    for g, (A, siec) in GR.items():
        p = f(np.hstack([X, A]), siec)
        for c in CE:
            for q, w in enumerate(('drzewa', 'pełny') if siec else ('drzewa',)): WYN.setdefault((o, w, g, c), []).append(ll(p0[c][q], Y[c][te]) - ll(p[c][q], Y[c][te]))
        print(' ', g, {c: ' / '.join('%+.0f' % (1e5 * WYN[(o, w, g, c)][-1][kr[te]].mean()) for w in ('drzewa', 'pełny') if (o, w, g, c) in WYN) for c in CE}, '(kadry; drzewa / pełny)', flush=True)
for o in ZB:
    J = np.concatenate([x[0] for x in ZB[o]]); B = {c: np.concatenate([x[1][c] for x in ZB[o]]) for c in CE}; g0 = V[:, 0]; wz = np.abs(V[:, 4])
    for (o_, w, g) in dict.fromkeys(k[:3] for k in WYN):
        if o_ != o: continue
        for nz, m in (('reprezentacje', kr), ('kluby', ~kr), ('neutralne', kr & (g0 == 0)), ('u siebie', kr & (g0 == 1)), ('gospodarzem „gość”', kr & (g0 == -1)), ('różnica elo > 300', kr & (wz > 300)), ('bez kursu w cechach', kr & ~np.isfinite(X[:, P.WSZYSTKIE.index('r_eh')]))): print('WYNIK', o, '|', w, '|', g, '|', nz, {c: zz(np.concatenate(WYN[(o, w, g, c)])[m[J]]) for c in CE}, flush=True)
    for c in CE: print('KONTRA LOSOWE', o, c, zz((np.concatenate(WYN[(o, 'pełny', 'razem', c)]) - np.concatenate(WYN[(o, 'pełny', 'razem losowo', c)]))[kr[J]]), flush=True)
    for nz, m in (('neutralne', kr & (g0 == 0)), ('u siebie', kr & (g0 == 1)), ('gospodarzem „gość”', kr & (g0 == -1)), ('zwykłe mecze klubów', ~kr)):
        q = m[J]; r = {}
        for c in CE: e = Y[c][J][q] - B[c][q]; r[c] = f'{100 * e.mean():+.1f} pkt (z={e.mean() / (e.std() + 1e-9) * max(len(e), 1) ** .5:.1f})' if q.sum() > 50 else 'mało'
        print('BŁĄD OBECNEGO MODELU', o, '|', nz, int(q.sum()), r, flush=True)
