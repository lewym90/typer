"""Wersja 129 – co tydzień (nauka.yml): dociąga brakujące dni z ESPN (najpierw nowe, potem coraz starsze), uczy modele od zera na wszystkich
meczach i podmienia te w przebieg_dane TYLKO, gdy na ostatnich 4 miesiącach nie są gorsze od obecnych. Dane surowe zostają w pamięci podręcznej
GitHuba (katalog dni/), do repozytorium trafia tylko model i stan drużyn."""
import os, sys, re, json, gzip, glob, time, datetime as dt, concurrent.futures as cf
import numpy as np, requests, lightgbm as lgb
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import przebieg as P

DNI = os.environ.get('PRZEBIEG_DNI', 'dni'); S = requests.Session(); UE = 'https://site.api.espn.com/apis/site/v2/sports/soccer/all/'
LIGI = set(json.load(open(os.path.join(P.DANE, 'ligi.json'))))          # ligi (id ESPN), które mają relacje
SPR = 120                                                               # ostatnie dni = sprawdzian
CELE = {'gh': 'poisson', 'ga': 'poisson', '1': 'binary', '2': 'binary', 'BTTS': 'binary', 'O25': 'binary'}
PAR = dict(learning_rate=.03, num_leaves=8, min_child_samples=400, feature_fraction=.25, bagging_fraction=.7, bagging_freq=1, lambda_l2=30, verbose=-1, max_bin=127)


def g(u, **k):
    for _ in range(3):
        try:
            r = S.get(UE + u, params=k, timeout=30, headers={'User-Agent': 'Mozilla/5.0'})
            if r.status_code == 200: return r.json()
            if r.status_code in (403, 429): time.sleep(30)
            else: return None
        except Exception: time.sleep(2)
    return None


def pobierz(d):
    """Wszystkie mecze męskie dnia (UTC): wynik i minuty goli, a w ligach z relacją pełny przebieg. Zapis do dni/<d>.json.gz."""
    j = g('scoreboard', dates=d.replace('-', ''), limit=1000)
    if not j: return None
    B, ids = [], []
    for e in j.get('events', []):
        try:
            c = e['competitions'][0]; q = {x['homeAway']: x for x in c['competitors']}; st = e['status']['type']; nh, na = q['home']['team']['displayName'], q['away']['team']['displayName']
            if not st.get('completed') or st.get('state') != 'post' or P.KOBIETY.search(f"{e['season']['slug']} {nh} {na} {c.get('altGameNote') or ''}"): continue
            lid = e['uid'].split('~l:')[1].split('~')[0]; hi = q['home']['team']['id']
            p = sorted([round(min(float(x['clock']['value']) / 60, 100), 1), 1 if x['team']['id'] == hi else -1] for x in c.get('details') or [] if x.get('scoringPlay') and not x.get('shootout') and float(x['clock']['value']) <= 6300)
            B.append(dict(id=e['id'], d=e['date'][:16], l=lid, hi=hi, ai=q['away']['team']['id'], h=nh, a=na, gh=int(q['home']['score']), ga=int(q['away']['score']), st=st['name'], p=p))
            if lid in LIGI: ids.append(e['id'])
        except Exception: continue
    P.xg(['attempt'])
    with cf.ThreadPoolExecutor(4) as ex: R = {r['id']: r for r in ex.map(lambda i: P.z_espn(g('summary', event=i) or {}), ids) if r}
    for b in B:
        r = R.get(b['id'])
        if r: b.update(gh=r['gh'], ga=r['ga'], s=r['s']); b['p'] = r['p'] if r['p'] is not None else b['p']
    return B


def zbierz(minut):
    t0 = time.time(); os.makedirs(DNI, exist_ok=True); d = dt.datetime.utcnow().date() - dt.timedelta(days=1); n = 0
    while d >= dt.date(2012, 1, 1) and time.time() - t0 < minut * 60:
        f = os.path.join(DNI, f'{d}.json.gz')
        if not os.path.exists(f):
            B = pobierz(str(d))
            if B is not None:
                with gzip.open(f, 'wt', encoding='utf-8') as h: json.dump(B, h, ensure_ascii=False)
                n += 1
        d -= dt.timedelta(days=1)
    print('pobrano dni', n, 'do', d, 'razem', len(glob.glob(os.path.join(DNI, '*.gz'))), flush=True)


def mecze():
    W, ids, pary = [], set(), set()
    for f in sorted(glob.glob(os.path.join(DNI, '*.json.gz'))):
        try: B = json.load(gzip.open(f))
        except Exception: continue
        for b in B:
            k = (b['d'][:10], b['hi'], b['ai'])
            if b['id'] in ids or k in pary: continue
            ids.add(b['id']); pary.add(k)
            if ('AET' in b.get('st', '') or 'PEN' in b.get('st', '')) and not b.get('s'):        # po dogrywce: w 90 minutach remis
                x = [z for m, z in b['p'] if m <= 95]; b['gh'], b['ga'] = sum(z > 0 for z in x), sum(z < 0 for z in x)
            W.append(b)
    W.sort(key=lambda b: b['d']); return W


def macierz(W):
    M = P.Pamiec(); X = np.zeros((len(W), len(P.NAZWY)), 'float32')
    for i, b in enumerate(W): t = P.dzien(b['d']); X[i] = M.cechy(t, b['l'], b['hi'], b['ai']); M.dodaj(t, b)
    return M, X


def cele(W):
    gh, ga = np.array([b['gh'] for b in W], float), np.array([b['ga'] for b in W], float)
    return {'gh': gh, 'ga': ga, '1': (gh > ga) * 1., '2': (gh < ga) * 1., 'BTTS': ((gh > 0) & (ga > 0)) * 1., 'O25': (gh + ga > 2.5) * 1.}


def strata(cel, p, y): return float(np.mean(p - y * np.log(p))) if CELE[cel] == 'poisson' else float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ucz_model(X, Y, tr, ile, nas=3, watki=4):
    return {c: [lgb.train(dict(PAR, objective=o, seed=s, num_threads=watki), lgb.Dataset(X[tr], Y[c][tr]), ile[c]) for s in range(nas)] for c, o in CELE.items()}


def licz(M, X): return {c: np.clip(np.mean([m.predict(X) for m in v], 0), 1e-3, .999 if CELE[c] == 'binary' else 9) for c, v in M.items()}


def zapisz_modele(M, plik):
    with gzip.open(plik, 'wt') as f: json.dump({c: [m.model_to_string() for m in v] for c, v in M.items()}, f)


def wczytaj_modele(plik):
    with gzip.open(plik, 'rt') as f: return {c: [lgb.Booster(model_str=m) for m in v] for c, v in json.load(f).items()}


def tempo_stan(W, X, nx, lam):
    """Tempo goli wg części meczu i wg wyniku po odjęciu siły drużyn."""
    B = P.BINY; N_, G_ = np.zeros((6, 2)), np.zeros((6, 2)); g_, e_ = np.zeros((5, 2)), np.zeros((5, 2)); K = [i for i, b in enumerate(W) if b.get('s') and b['p'] is not None and nx[i] >= 5 and sum(z > 0 for _, z in b['p']) == b['gh'] and sum(z < 0 for _, z in b['p']) == b['ga']]
    for i in K:
        for m, z in W[i]['p']: G_[min(np.searchsorted(B, m, side='right') - 1, 5), 0 if z > 0 else 1] += 1
    cz = G_ / np.diff(B)[:, None]; cz /= (cz * np.diff(B)[:, None]).sum(0) / 95
    for i in K:
        t = s = 0
        for m, z in sorted(W[i]['p']) + [[95, 0]]:
            m = min(m, 95); w = min(max(s, -2), 2) + 2
            for q in range(6):
                d = max(0, min(m, B[q + 1]) - max(t, B[q]))
                if d: e_[w] += d / 95 * lam[i] * cz[q]
            if z: g_[w, 0 if z > 0 else 1] += 1; s += z
            t = m
    return cz.round(4).tolist(), (g_ / e_).round(4).tolist(), len(K)


def main():
    if len(sys.argv) > 1: zbierz(float(sys.argv[1]))
    W = mecze(); print('meczów', len(W), 'z relacją', sum(1 for b in W if b.get('s') and b['s'][0][0] is not None), W[0]['d'], W[-1]['d'], flush=True)
    M, X = macierz(W); Y = cele(W); nx = X[:, P.NAZWY.index('nx')]; t = np.array([P.dzien(b['d']) for b in W]); kon = t.max(); ok = nx >= 5
    tr, va, te = ok & (t < kon - SPR - 120), ok & (t >= kon - SPR - 120) & (t < kon - SPR), ok & (t >= kon - SPR); print('nauka', tr.sum(), 'dobór', va.sum(), 'sprawdzian', te.sum(), flush=True); w4 = os.cpu_count() or 2
    ile = {}
    for c, o in CELE.items():
        m = lgb.train(dict(PAR, objective=o, num_threads=w4), lgb.Dataset(X[tr], Y[c][tr]), 3000, valid_sets=[lgb.Dataset(X[va], Y[c][va])], callbacks=[lgb.early_stopping(100, verbose=False)]); ile[c] = max(m.best_iteration, 50)
    N1 = ucz_model(X, Y, tr | va, ile, watki=w4); pn = licz(N1, X[te]); nowe = {c: strata(c, pn[c], Y[c][te]) for c in CELE}; zero = {c: strata(c, np.full(te.sum(), Y[c][tr].mean()), Y[c][te]) for c in CELE}
    plik = os.path.join(P.DANE, 'modele.json.gz'); info = os.path.join(P.DANE, 'info.json'); stary = None
    try:
        I = json.load(open(info)); ost = I['uczony_do']                                       # uczciwie: stary model tylko na meczach, których nie widział
        if I.get('nazwy') == P.NAZWY: k = te & (t > ost); stary = {c: (strata(c, licz(wczytaj_modele(plik), X[k])[c], Y[c][k]), strata(c, licz(N1, X[k])[c], Y[c][k])) for c in ('1', '2', 'BTTS', 'O25')} if k.sum() > 300 else None
    except Exception as e: print('brak starego modelu', e)
    print({c: (ile[c], round(1e5 * (zero[c] - nowe[c]))) for c in CELE}, 'stary/nowy', stary, flush=True)
    lepszy = stary is None or np.mean([a - b for a, b in stary.values()]) > -5e-4
    lam = licz(N1, X); tm, sn, nk = tempo_stan(W, X, nx, np.column_stack([lam['gh'], lam['ga']]))
    if lepszy:
        ost = ucz_model(X, Y, ok, ile, watki=w4); zapisz_modele(ost, plik)                    # wersja końcowa uczona na wszystkim
        json.dump(dict(uczony=str(dt.date.today()), uczony_do=float(kon), do=W[-1]['d'], meczow=len(W), relacji=int(sum(1 for b in W if b.get('s'))), nauka=int(ok.sum()), wiedza={c: round(1e5 * (zero[c] - nowe[c])) for c in CELE}, tempo=tm, stan=sn, nazwy=P.NAZWY), open(info, 'w'), ensure_ascii=False)
    M.zapisz(os.path.join(P.DANE, 'stan.json.gz'), od=kon - 400)
    J = json.load(open(info)); J['stan_do'] = W[-1]['d']; json.dump(J, open(info, 'w'), ensure_ascii=False); print('zapisano; nowy model:', lepszy)


if __name__ == '__main__': main()
