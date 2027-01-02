# Model statystyk meczu (rożne, strzały, celne, faule, kartki) kontra prawdziwe kursy Superbetu 10.2026–1.2027.
# Nauka tylko na meczach do 30.09.2026. Łączenie po nazwach drużyn i godzinie, nigdy po wyniku.
import sys, os, glob, json, gzip, re, unicodedata, collections, datetime as dt, pickle, time
sys.path.insert(0, 'typer'); sys.path.insert(0, '/home/claude/typer/typer')
import numpy as np, przebieg as P, nauka_przebieg as N, staty as S
from rapidfuzz import process, fuzz
ARCH = os.environ.get('ARCH', 'docs/data/archiwum/kursy'); KON = '2026-10-01'; t0 = time.time()
W = N.mecze(); M, X = N.macierz(W); nx = X[:, P.NAZWY.index('nx')]; XS = S.macierz(X, [b.get('k') for b in W]); d = np.array([b['d'] for b in W]); print('meczów', len(W), 'z kursem na mecz', sum(1 for b in W if b.get('k')), W[-1]['d'], f'{time.time()-t0:.0f} s', flush=True)
tr = (nx >= 5) & (d < KON) & (d >= '2015-07'); te = (nx >= 5) & (d >= KON)
if os.environ.get('ZRZUT'):
    i_ = np.where(tr | te)[0]; np.save(os.environ['ZRZUT'] + '/XS.npy', XS[i_]); pickle.dump(dict(W=[dict(id=W[i]['id'], d=W[i]['d'], l=W[i]['l'], hi=W[i]['hi'], ai=W[i]['ai'], h=W[i]['h'], a=W[i]['a'], s=W[i].get('s'), k=W[i].get('k'), gh=W[i]['gh'], ga=W[i]['ga']) for i in i_], tr=tr[i_], te=te[i_]), open(os.environ['ZRZUT'] + '/W.pkl', 'wb'))
I = np.where(te)[0]; poz = {W[i]['id']: j for j, i in enumerate(I)}; BEZ = XS.copy(); BEZ[:, -4:] = np.nan; MU = {}
for war, Xw in (('bez kursu na mecz', BEZ), ('z kursem na mecz', XS)):
    mod = S.ucz(W, Xw, tr, nas=2, watki=os.cpu_count()); mu = MU[war] = S.licz(mod, Xw[te]); print('\n' + war, f'{time.time()-t0:.0f} s')
    for c in S.CELE:
        Y = S.wartosci([W[i] for i in I], c); ok = np.isfinite(Y).all(1); m = mu[c][ok]; y = Y[ok]; f = lambda a, b: np.mean(a - b * np.log(a))
        print(f'{c:8s} nauka {mod[c]["n"]} sprawdzian {ok.sum()} średnio {y.sum(1).mean():.2f} model {m.sum(1).mean():.2f} błąd drużyny {1e4*f(m,y):.0f} korelacja sumy {np.corrcoef(m.sum(1),y.sum(1))[0,1]:.3f}', flush=True)
ZB = set('fc cf sc ac afc cd fk sk club de ca if bk ud sv as ss us rc rcd sd the al el'.split())
def nr(s):
    s = unicodedata.normalize('NFKD', s.lower().replace('ł', 'l').replace('ø', 'o')).encode('ascii', 'ignore').decode(); w = re.sub(r'[^a-z0-9 ]', ' ', s).split(); return ' '.join(x for x in w if x not in ZB) or ' '.join(w)
cz = lambda s: dt.datetime.strptime(s[:16].replace('T', ' '), '%Y-%m-%d %H:%M')
RY = {'liczba rzutów rożnych': ('rozne', 's'), '{h} - liczba rzutów rożnych': ('rozne', 'h'), '{a} - liczba rzutów rożnych': ('rozne', 'a'), 'liczba strzałów': ('strzaly', 's'), 'liczba strzałów {h}': ('strzaly', 'h'), 'liczba strzałów {a}': ('strzaly', 'a'),
      'liczba celnych strzałów': ('celne', 's'), 'liczba celnych strzałów - {h}': ('celne', 'h'), 'liczba celnych strzałów - {a}': ('celne', 'a'), 'liczba fauli': ('faule', 's'), 'liczba fauli {h}': ('faule', 'h'), 'liczba fauli {a}': ('faule', 'a'), 'liczba fauli - {h}': ('faule', 'h'), 'liczba fauli - {a}': ('faule', 'a'),
      '{h} - liczba fauli': ('faule', 'h'), '{a} - liczba fauli': ('faule', 'a'), 'liczba kartek': ('zolte', 's'), '{h} - liczba kartek': ('zolte', 'h'), '{a} - liczba kartek': ('zolte', 'a')}
O = {}
for f in sorted(glob.glob(ARCH + '/*_superbet_*.json.gz')):
    for m in json.load(gzip.open(f))['mecze']:
        if m.get('sp') != 'pilka' or '(K)' in m['h'] or cz(m['czas']) >= cz(m['t']): continue
        r = collections.defaultdict(dict)
        for n, v in m.get('r') or []:
            n = str(n)
            if ';' in n: continue
            for t, z in sorted(((m['h'], '{h}'), (m['a'], '{a}')), key=lambda x: -len(x[0])): n = n.replace(t, z)
            q = RY.get(n.lower().strip())
            if not q: continue
            for o, l, k in v:
                g = re.match(r'(?i)(poniżej|powyżej)\s*(\d+\.5)', str(o))
                if g: r[q + (float(g[2]),)]['o' if g[1].lower() == 'powyżej' else 'u'] = k
        r = {k: v for k, v in r.items() if len(v) == 2}
        if r: O[m['id']] = dict(h=m['h'], a=m['a'], t=cz(m['t']), r=r)
DD = collections.defaultdict(list)
for i in I: DD[W[i]['d'][:10]].append(W[i])
sc = lambda a, b: np.maximum(process.cdist(a, b, scorer=fuzz.token_set_ratio) * .95, process.cdist(a, b, scorer=fuzz.ratio)); J = {}; G = collections.defaultdict(list)
for i, o in O.items(): G[o['t'].date()].append((i, o))
for D, L in G.items():
    Y = [b for q in (-1, 0, 1) for b in DD.get(str(D + dt.timedelta(days=q)), [])]
    if not Y: continue
    s = np.minimum(sc([nr(o['h']) for _, o in L], [nr(b['h']) for b in Y]), sc([nr(o['a']) for _, o in L], [nr(b['a']) for b in Y])) * (np.abs(np.array([[(o['t'] - cz(b['d'])).total_seconds() for b in Y] for _, o in L])) < 6000)
    for k, (i, o) in enumerate(L):
        j = s[k].argmax()
        if s[k, j] >= 78 and s[:, j].max() == s[k, j]: J[i] = Y[j]
print('meczów z kursami na statystyki', len(O), 'połączonych', len(J), flush=True)
import pandas as pd, itertools
from scipy.optimize import minimize
from scipy.stats import nbinom
def ll(t, g): mu = np.exp(t[1] + t[0] * np.log(g['mod']) + (1 - t[0]) * np.log(g['mk'])); r = np.exp(min(t[2], 7)); return -nbinom.logpmf(g['y'], r, r / (r + mu)).mean()
def dopas(g): G = dict(mod=g['mod'].values, mk=g['mk'].values, y=g['y'].values.astype(int)); o = minimize(ll, [.5, 0, 3.5], args=(G,), method='Nelder-Mead'); return [min(max(float(o.x[0]), 0), 1), float(o.x[1]) * .5, float(np.exp(min(o.x[2], 7)))], len(g) * (ll([0, 0, o.x[2]], G) - ll(o.x, G))
def rap(g, n):
    if len(g) < 15: print(n, len(g)); return
    z = g.k * g.y; print(f'{n:30s} {len(g):5d} weszło {g.y.mean():.1%} (obiecane {g.p.mean():.1%}) kurs {g.k.mean():.2f} zwrot {z.mean():.3f} ± {z.std()/len(g)**.5:.3f}')
def kupony(P_, ile, lo, hi):
    o = []
    for d_, g in P_.groupby('d'):
        X_ = list(g.sort_values('p', ascending=False).head(12)[['k', 'p', 'y']].itertuples(index=False)); b = None
        for q in itertools.combinations(X_, ile):
            k = np.prod([x.k for x in q]); p = np.prod([x.p for x in q])
            if lo <= k <= hi and (b is None or p > b[1]): b = (k, p, all(x.y for x in q))
        if b: o.append(b)
    if len(o) > 7: o = np.array(o, float); z = o[:, 0] * o[:, 2]; print(f'   kupon {ile} typy kurs {lo}–{hi}: {len(o)} dni, weszło {o[:,2].mean():.0%} (obiecane {o[:,1].mean():.0%}), kurs {o[:,0].mean():.2f}, zwrot {z.mean():.2f} ± {z.std()/len(z)**.5:.2f}')
for war, mu in MU.items():
    Z = []
    for i, b in J.items():
        g = collections.defaultdict(list)
        for (c, kto, l), v in O[i]['r'].items(): g[c, kto].append((l, v['o'], v['u']))
        for (c, kto), L in g.items():
            s = b['s'][S.IDX[c]] if b.get('s') else [None]
            if None in s or (c in ('rozne', 'faule') and sum(s) == 0): continue
            m = mu[c][poz[b['id']]]; m = float(m.sum() if kto == 's' else m['ha'.index(kto)]); mk = S.srednia_rynku(c, kto, L, m)
            if mk: Z.append(dict(i=i, d=b['d'][:10], c=c, kto=kto, y=sum(s) if kto == 's' else s['ha'.index(kto)], mod=m, mk=mk, L=L))
    Z = pd.DataFrame(Z); dn = sorted(Z.d.unique()); md = dn[len(dn) // 2]; MIX = {}; BET = []; print('\n=====', war, 'meczów z kursami', Z.i.nunique(), dn[0], dn[-1])
    for (c, kto), g in Z.groupby(['c', 'kto']):
        if len(g) < 300: print(c, kto, len(g)); continue
        x, zy = dopas(g); MIX[f'{c}_{kto}'] = [round(v, 3) for v in x]; print(f'{c:8s}{kto} n={len(g)} było {g.y.mean():.2f} rynek {g.mk.mean():.2f} model {g["mod"].mean():.2f} waga modelu {x[0]:.2f} zysk nad samym rynkiem {zy:.1f}')
        for dal in (0, 1):
            x, _ = dopas(g[(g.d < md) != bool(dal)])
            for z in g[(g.d < md) == bool(dal)].itertuples():
                for l, st, k, p in S.zaklady(c, kto, z.mod, z.L, {f'{c}_{kto}': x}):
                    if 1.3 <= k < 5: BET.append((z.i, z.d, c, kto, k, p, (z.y > l) == (st == 'powyżej'), k * p))
    B = pd.DataFrame(BET, columns='i d c kto k p y e'.split()); print('MIX =', json.dumps(MIX))
    for prog in (1.03, 1.06, 1.1):
        naj = lambda g: g[g.e >= prog].sort_values('e', ascending=False).drop_duplicates('i'); print('EV ≥', prog); rap(naj(B[B.c != 'zolte']), 'wszystko bez kartek')
        for c in S.CELE: rap(naj(B[B.c == c]), '   ' + c)
        for naz, Q in (('faule', B[B.c == 'faule']), ('bez kartek', B[B.c != 'zolte'])):
            P_ = naj(Q[(Q.k >= 1.5) & (Q.k < 2.8)]); print('  ', naz)
            for a in ((2, 2.5, 5), (3, 5, 14)): kupony(P_, *a)
