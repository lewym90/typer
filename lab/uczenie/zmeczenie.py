# Nocne badanie 1.01.2027: ZMĘCZENIE PIŁKARZY (minuty podstawowej jedenastki w ostatnich dniach, we wszystkich rozgrywkach) i BUDOWA KADRY (wzrost, wiek).
# Źródło: Transfermarkt/transfermarkt-datasets (CC0): appearances.csv (minuty), players.csv (wzrost, data urodzenia). Łączenie klubów i meczów jak w kartki.py: nazwa i DATY, nigdy wynik.
# „Jedenastka” = 11 piłkarzy z największą liczbą minut w klubie w ostatnich 120 dniach. Liczą się tylko mecze sprzed co najmniej 2 dni (data w TM bywa o dzień wcześniejsza) – skład na ten mecz NIE jest używany.
# WARUNEK ZAPISANY PRZED URUCHOMIENIEM (pełny model, grupa „razem”, sezony 2022/23–2025/26): z ≥ 2 w co najmniej jednym pytaniu i nic ≤ −1,5; potem to samo pytanie na 2018/19–2021/22 z ≥ 1,6 i nic ≤ −1,5.
# Przetasowana grupa musi wyjść w okolicach zera. Podgrupy „zmęczenie” i „budowa” (tylko drzewa) to podgląd, nie decyzja.
import sys
exec(open('lab/uczenie/kartki.py').read().split('# ------------------------------------------------ cechy: kartki')[0])

# ------------------------------------------------ cechy
nan = float('nan'); Q = csv('players').drop_duplicates('player_id').set_index('player_id'); WZ = {int(k): float(v) for k, v in Q.height_in_cm.items() if 150 <= v <= 215}; UR = {int(k): float(v) for k, v in dn(Q.date_of_birth).items() if v == v}; BR = set(Q.index[Q.position == 'Goalkeeper'].astype(int))
A_ = csv('appearances').drop_duplicates(['game_id', 'player_id']); A_['t'] = dn(A_.date); A_ = A_[A_.t.notna() & (A_.minutes_played > 0)].sort_values('t', kind='stable'); print('występów', len(A_), 'z meczów reprezentacji', int((~A_.game_id.isin(set(G.game_id))).sum()), 'piłkarzy', A_.player_id.nunique(), 'ze wzrostem', len(WZ), flush=True)
PI, KL_ = collections.defaultdict(lambda: ([], [])), collections.defaultdict(lambda: ([], []))
for c_, p_, d_, m_ in zip(A_.player_club_id.astype(int), A_.player_id.astype(int), A_.t.astype(int), A_.minutes_played.clip(upper=120).astype(float)):
    PI[p_][0].append(d_); PI[p_][1].append(m_); KL_[c_][0].append(d_); KL_[c_][1].append((p_, m_))
PS = {p: np.r_[0, np.cumsum(v[1])] for p, v in PI.items()}
ZN = ['m8', 'm15', 'm30', 'przec', 'odp', 'wiek', 'starsi', 'mlodzi', 'wzrost', 'wysocy']; J = len(ZN); ZM, BU = [0, 1, 2, 3, 4], [5, 6, 7, 8, 9]; PAM = {}
def minuty(p, d, ile): v = PI[p][0]; return PS[p][bisect.bisect_right(v, d - 2)] - PS[p][bisect.bisect_left(v, d - ile)]          # mecze z dni d − ile … d − 2
def ces(k, d):
    if (k, d) in PAM: return PAM[(k, d)]
    v, w = KL_[k] if k in KL_ else ([], []); i, j = bisect.bisect_left(v, d - 120), bisect.bisect_right(v, d - 2); r = None
    if len(set(v[i:j])) >= 5:
        s = collections.Counter()
        for p, m in w[i:j]: s[p] += m
        T = [p for p, _ in s.most_common(11)]; q = lambda ile: np.array([minuty(p, d, ile) for p in T]); m15 = q(15); su = sum(s.values())
        od = np.mean([min(d - PI[p][0][bisect.bisect_right(PI[p][0], d - 2) - 1], 40) for p in T]); wi = [(m, (d - UR[p]) / 365.25) for p, m in s.items() if p in UR]; wz = [(m, WZ[p]) for p, m in s.items() if p in WZ and p not in BR]; f = lambda z: sum(m * x for m, x in z) / sum(m for m, _ in z)
        r = [q(8).mean(), m15.mean(), q(30).mean(), (m15 >= 260).sum(), od] + ([f(wi), sum(m for m, x in wi if x >= 32) / su, sum(m for m, x in wi if x < 21.5) / su] if sum(m for m, _ in wi) > .6 * su else [nan] * 3) + \
            ([f(wz), np.mean(sorted((WZ[p] for p in T if p in WZ and p not in BR), reverse=True)[:4] or [nan])] if sum(m for m, _ in wz) > .5 * su else [nan] * 2)
    PAM[(k, d)] = r; return r
TMP = {(int(r.home_club_id), int(r.away_club_id), int(r.t)) for r in G.itertuples()}; V = np.full((len(W), 3 * J), nan, 'float32')
for i, b in enumerate(W):
    h, a = mp.get(b['hi']), mp.get(b['ai']); d = int(t[i])
    if h is None or a is None or not any((h, a, q) in TMP for q in (d, d - 1, d + 1)): continue
    u, v = ces(h, d), ces(a, d)
    if u and v: V[i] = u + v + [x - y for x, y in zip(u, v)]
ok = nx >= 5; ma = np.isfinite(V[:, 0]); R = lambda q: [x + j * J for j in range(3) for x in q]
if PROBA: ok = X[:, P.NAZWY.index('nmin')] >= 1
print('meczów z grupą', int(ma.sum()), 'z relacją', int((ma & ok).sum()), 'średnio gosp.', dict(zip(ZN, np.nanmean(V[ma][:, :J], 0).round(2).tolist())), 'braki', dict(zip(ZN, np.isnan(V[ma][:, :J]).mean(0).round(3).tolist())), flush=True)

# ------------------------------------------------ sprawdzian kroczący: nauka tylko na wcześniejszych, te same mecze
per = np.arange(len(W)); I = np.where(ma)[0]; per[I] = np.random.RandomState(7).permutation(I); GR = {'razem': (V, 1), 'razem losowo': (V[per], 1), 'zmęczenie': (V[:, R(ZM)], 0), 'budowa': (V[:, R(BU)], 0)}
ILE = {'1': 400, '2': 450, 'BTTS': 330, 'O25': 260}; CE = list(ILE); w4 = os.cpu_count() or 2; ll = lambda p, y: -(y * np.log(np.clip(p, 1e-3, .999)) + (1 - y) * np.log(1 - np.clip(p, 1e-3, .999))); WYN, RE = {}, {}
zz = lambda d: f'{1e5 * d.mean():+.1f} (z={d.mean() / (d.std() + 1e-12) * len(d) ** .5:.1f}, n={len(d)})' if len(d) > 30 else 'mało'
for s0 in ((2022, 2023, 2024, 2025, 2018, 2019, 2020, 2021) if not PROBA else (2025,)):
    ta, tb = P.dzien(f'{s0}-07-10T00:00'), P.dzien(f'{s0 + 1}-07-10T00:00'); tr, te = ok & (t < ta), ok & ma & (t >= ta) & (t < tb); o = 'główny 2022–25' if s0 >= 2022 else 'potwierdzenie 2018–21'; print(s0, 'nauka', int(tr.sum()), 'w tym z grupą', int((tr & ma).sum()), 'sprawdzian', int(te.sum()), flush=True)
    def f(A, siec=1):
        D = {c: np.mean([lgb.train(dict(N.PAR, objective='binary', seed=100 + s, num_threads=w4), lgb.Dataset(A[tr], Y[c][tr]), ILE[c]).predict(A[te]) for s in range(6 if not PROBA else 1)], 0) for c in CE}; S = N.licz_sieci(N.ucz_sieci(A, Y, t, tr), A[te]) if siec else None
        return {c: (D[c], np.clip(.5 * D[c] + .5 * S[:, N.KOL.index(c)], 1e-3, .999) if siec else D[c]) for c in CE}
    p0 = f(X)
    for c in CE: RE.setdefault((o, c), []).append(np.c_[Y[c][te] - p0[c][1], p0[c][1] * (1 - p0[c][1]), V[te]])
    for g_, (A, siec) in GR.items():
        p = f(np.hstack([X, A]), siec)
        for c in CE:
            for j, w in enumerate(('drzewa', 'pełny') if siec else ('drzewa',)): WYN.setdefault((o, w, g_, c), []).append(ll(p0[c][j], Y[c][te]) - ll(p[c][j], Y[c][te]))
        print(' ', g_, {c: ' / '.join('%+.0f' % (1e5 * WYN[(o, w, g_, c)][-1].mean()) for w in ('drzewa', 'pełny') if (o, w, g_, c) in WYN) for c in CE}, '(drzewa / pełny)', flush=True)
for o in dict.fromkeys(k[0] for k in WYN):
    for w, g_ in dict.fromkeys(k[1:3] for k in WYN if k[0] == o): print('WYNIK', o, w, g_, {c: zz(np.concatenate(WYN[(o, w, g_, c)])) for c in CE}, flush=True)
    print('KONTRA LOSOWE', o, {c: zz(np.concatenate(WYN[(o, 'pełny', 'razem', c)]) - np.concatenate(WYN[(o, 'pełny', 'razem losowo', c)])) for c in CE}, flush=True)
    for c in CE:
        q = np.concatenate(RE[(o, c)]); r, v, B = q[:, 0], q[:, 1], q[:, 2:]; e = {}
        for j, nz in enumerate(ZN):
            for tx, x in (('różnica', B[:, 2 * J + j].copy()), ('suma', B[:, j] + B[:, J + j])): k = np.isfinite(x); x[k] -= x[k].mean(); x[~k] = 0; e[f'{nz} {tx}'] = round(float((r * x).sum() / ((v * x * x).sum() + 1e-12) ** .5), 1)
        print('BŁĄD OBECNEGO MODELU (z; podgląd, 80 porównań)', o, c, e, flush=True)
    m = np.concatenate(RE[(o, '1')])[:, 2 + 2 * J + 1]
    for nz, k in (('gosp. > 60 min bardziej zmęczony (15 dni)', m > 60), ('gość > 60 min bardziej zmęczony', m < -60), ('podobnie', abs(m) <= 60)):
        print('GDZIE ZYSK', o, nz, {c: zz(np.concatenate(WYN[(o, 'pełny', 'razem', c)])[k]) for c in CE}, '| wynik minus obietnica modelu, pkt', {c: round(100 * float(np.concatenate(RE[(o, c)])[k, 0].mean()), 1) for c in CE}, flush=True)
