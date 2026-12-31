# Nocne badanie 31.12.2026: KALENDARZ DO PRZODU (czy drużyna za ≤ 5 dni gra w INNYCH rozgrywkach, z jak mocnym rywalem – oszczędzanie składu) i REWANŻE (wynik pierwszego meczu pary).
# Źródło: terminarz ESPN z naszej bazy (id meczu, id drużyny, data). Terminarz jest znany przed meczem, wynik następnego meczu NIE jest nigdzie używany.
# PUŁAPKI (dlatego takie reguły): 1) w pucharze następny mecz ma tylko ZWYCIĘZCA, więc następny mecz liczy się tylko z INNYCH rozgrywek; 2) baraże po ostatniej kolejce też zależą od wyniku,
#   więc drużyna musi już wcześniej grać w tamtych rozgrywkach (≤ 250 dni); 3) powtórka po remisie (Puchar Anglii): nie ma cechy „będzie rewanż”, jest tylko „to jest rewanż”.
# WARUNEK ZAPISANY PRZED URUCHOMIENIEM (pełny model, grupa „razem”, mecze z informacją = następny mecz ≤ 5,5 dnia u którejś drużyny albo rewanż):
#   sezony 2022/23–2026/27: z ≥ 2 choć w jednym pytaniu i nic ≤ −1,5, także na WSZYSTKICH meczach nic ≤ −1,5; potwierdzenie 2018/19–2021/22: to samo pytanie z ≥ 1,6 i nic ≤ −1,5.
#   Przetasowana grupa musi wyjść w okolicach zera. Podgrupy (tylko drzewa) to podgląd, nie decyzja.
import os, sys, bisect, collections; sys.path.insert(0, 'typer')
import numpy as np, lightgbm as lgb, nauka_przebieg as N, przebieg as P
PROBA = os.environ.get('PROBA'); nan = float('nan')
if PROBA:                                                                    # próba na miejscu: liga + puchar; przed pucharem gospodarz i gość strzelają mniej
    R = np.random.RandomState(0); W = []; q = 0
    for d in range(0, 3000):
        l = '1' if d % 7 == 0 else '2' if d % 7 == 3 else None
        if not l: continue
        p = R.permutation(80 if l == '1' else 30)
        gra = set(range(30)) if l == '1' else set()                          # drużyny 0–29 grają puchar 3 dni po lidze
        for i, j in zip(p[::2], p[1::2]):
            q += 1; W.append(dict(id=str(q), d=(P.dt.datetime(2017, 7, 1) + P.dt.timedelta(days=d)).strftime('%Y-%m-%dT15:00'), l=l, hi=str(i), ai=str(j), h='h', a='a', gh=int(R.poisson(1.5 * (.7 if i in gra else 1))), ga=int(R.poisson(1.2 * (.7 if j in gra else 1))), p=[], s=[[1., 1.]] * P.N))
else: W = N.mecze()

TE = collections.defaultdict(list)
for i, b in enumerate(W):
    for k in (b['hi'], b['ai']): TE[k].append((P.dzien(b['d']), i))
CZ = {k: [x[0] for x in v] for k, v in TE.items()}
ZN = [f'{x}_{q}' for x in 'ha' for q in ('za', 'sila', 'uteraz', 'upotem')] + ['za_roz', 'rew', 'rew_przew', 'rew_abs', 'rew_gole']; NAST, REW = list(range(9)), list(range(9, 13)); V = np.full((len(W), len(ZN)), nan, 'float32'); PARY = {}

def nastepny(k, d, l, M):
    """[za ile dni, siła następnego rywala wobec siebie, udział tych rozgrywek w ostatnich 250 dniach, udział następnych]"""
    T, C = TE[k], CZ[k]; a = bisect.bisect_left(C, d - 250); b = bisect.bisect_left(C, d); w = [W[i]['l'] for _, i in T[a:b]]; n = len(w) or 1; u = w.count(l) / n
    for x, i in T[bisect.bisect_right(C, d + .5):]:
        if x - d > 5.5: break
        m = W[i]
        if m['l'] == l or m['l'] not in w: continue
        r = m['ai'] if m['hi'] == k else m['hi']; e = lambda z: (M.T.get(z) or M._t())['w'][0]; return [x - d, (e(r) - e(k)) / 100, u, w.count(m['l']) / n]
    return [9., nan, u, nan]

M, D = P.Pamiec(), P.Dodatki(); nn = len(P.NAZWY); X = np.zeros((len(W), len(P.WSZYSTKIE)), 'float32')
for i, b in enumerate(W):
    t_ = P.dzien(b['d']); X[i, :nn] = M.cechy(t_, b['l'], b['hi'], b['ai']); X[i, nn:] = D.cechy(b['d'], b['l'], b['hi'], b['ai'])
    h, a = nastepny(b['hi'], t_, b['l'], M), nastepny(b['ai'], t_, b['l'], M); V[i, :9] = h + a + [h[0] - a[0]]; V[i, 9] = 0
    z = PARY.get((b['l'], b['ai'], b['hi']))
    if z and .5 < t_ - z[0] <= 35: V[i, 9:] = [1, z[2] - z[1], abs(z[2] - z[1]), z[1] + z[2]]                      # przewaga dzisiejszego gospodarza z pierwszego meczu
    PARY[(b['l'], b['hi'], b['ai'])] = (t_, b['gh'], b['ga']); M.dodaj(t_, b); D.dodaj(b['d'], b)
Y = N.cele(W); t = np.array([P.dzien(b['d']) for b in W]); ok = X[:, P.NAZWY.index('nx')] >= 5; wh, wa, re = V[:, 0] < 9, V[:, 4] < 9, V[:, 9] == 1; inf = wh | wa | re
print('meczów', len(W), 'z relacją', int(ok.sum()), 'z kursem', sum(bool(b.get('k')) for b in W), '| z następnym w innych rozgrywkach', int(((wh | wa) & ok).sum()), 'rewanże', int((re & ok).sum()), 'z informacją', int((inf & ok).sum()), flush=True)
print('następny mecz: gosp.', int((wh & ok).sum()), 'gość', int((wa & ok).sum()), 'oboje', int((wh & wa & ok).sum()), flush=True)

ILE = {'1': 400, '2': 450, 'BTTS': 330, 'O25': 260}; CE = list(ILE); w4 = os.cpu_count() or 2; WYN = {}; ZB = {}; per = np.arange(len(W)); I = np.where(ok)[0]; per[I] = np.random.RandomState(11).permutation(I)
GR = {'razem': (V, 1), 'razem losowo': (V[per], 1), 'następny': (V[:, NAST], 0), 'rewanż': (V[:, REW], 0)}
ll = lambda p, y: -(y * np.log(np.clip(p, 1e-3, .999)) + (1 - y) * np.log(1 - np.clip(p, 1e-3, .999))); zz = lambda d: f'{1e5 * d.mean():+.0f} (z={d.mean() / (d.std() + 1e-12) * len(d) ** .5:.1f}, n={len(d)})' if len(d) > 30 else 'mało'
for s0 in ((2022, 2023, 2024, 2025, 2026, 2018, 2019, 2020, 2021) if not PROBA else (2023,)):
    ta, tb = P.dzien(f'{s0}-07-10T00:00'), P.dzien(f'{s0 + 1}-07-10T00:00'); tr, te = ok & (t < ta), ok & (t >= ta) & (t < tb); o = 'główny 2022–26' if s0 >= 2022 else 'potwierdzenie 2018–21'; print(s0, 'nauka', int(tr.sum()), 'sprawdzian', int(te.sum()), 'z informacją', int((te & inf).sum()), flush=True)
    def f(A, siec=1):
        T = {c: np.mean([lgb.train(dict(N.PAR, objective='binary', seed=100 + s, num_threads=w4), lgb.Dataset(A[tr], Y[c][tr]), ILE[c]).predict(A[te]) for s in range(6 if not PROBA else 1)], 0) for c in CE}; S = N.licz_sieci(N.ucz_sieci(A, Y, t, tr), A[te]) if siec else None
        return {c: (T[c], np.clip(.5 * T[c] + .5 * S[:, N.KOL.index(c)], 1e-3, .999) if siec else T[c]) for c in CE}
    p0 = f(X); ZB.setdefault(o, []).append((np.where(te)[0], {c: p0[c][1] for c in CE}))
    for g, (A, siec) in GR.items():
        p = f(np.hstack([X, A]), siec)
        for c in CE:
            for j, w in enumerate(('drzewa', 'pełny') if siec else ('drzewa',)): WYN.setdefault((o, w, g, c), []).append(ll(p0[c][j], Y[c][te]) - ll(p[c][j], Y[c][te]))
        print(' ', g, {c: ' / '.join('%+.0f' % (1e5 * WYN[(o, w, g, c)][-1][inf[te]].mean()) for w in ('drzewa', 'pełny') if (o, w, g, c) in WYN) for c in CE}, '(mecze z informacją)', flush=True)
for o in ZB:
    J = np.concatenate([x[0] for x in ZB[o]]); B = {c: np.concatenate([x[1][c] for x in ZB[o]]) for c in CE}
    for (o_, w, g) in dict.fromkeys(k[:3] for k in WYN):
        if o_ != o: continue
        for nz, m in (('z informacją', inf), ('wszystkie', ok), ('następny', wh | wa), ('rewanż', re)): print('WYNIK', o, '|', w, '|', g, '|', nz, {c: zz(np.concatenate(WYN[(o, w, g, c)])[m[J]]) for c in CE}, flush=True)
    sl = V[:, 1], V[:, 5]
    for nz, m in (('tylko gosp. ma następny', wh & ~wa), ('tylko gość ma następny', wa & ~wh), ('oboje', wh & wa), ('gosp. ma mocniejszego rywala', wh & (sl[0] > 0)), ('gość ma mocniejszego rywala', wa & (sl[1] > 0)), ('gosp. ma słabszego', wh & (sl[0] < -1)), ('gość ma słabszego', wa & (sl[1] < -1)), ('rewanż, gosp. prowadzi', re & (V[:, 10] > 0)), ('rewanż, gosp. przegrywa', re & (V[:, 10] < 0)), ('rewanż, różnica ≥ 3', re & (V[:, 11] >= 3))):
        q = m[J]; r = {}
        for c in CE: e = Y[c][J][q] - B[c][q]; r[c] = f'{100 * e.mean():+.1f} pkt (z={e.mean() / (e.std() + 1e-9) * max(len(e), 1) ** .5:.1f})' if q.sum() > 50 else 'mało'
        print('BŁĄD OBECNEGO MODELU', o, '|', nz, int(q.sum()), r, flush=True)
