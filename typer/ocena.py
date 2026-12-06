"""Wersja 111 – JEDNA OCENA MECZU: szansa każdego typu liczona z WSZYSTKIEGO naraz – kursy (zdanie rynku) + forma, dom/wyjazd,
remisy, gole, obie strzelają, czyste konta, tabela sezonu, mecze bezpośrednie. Model sam uczy się, ile waży każdy fakt
(LightGBM, uczony na football-data.co.uk: 19 lig × sezony od 2015/16; uczenie do 2021/22, test od 2022/23 na meczach,
których nie widział). Wynik: szanse 1/X/2 (→ 1X, X2, 12), powyżej 1,5 / 2,5, poniżej 3,5, obie strzelą.

Braki kadrowe i zmęczenie NIE są w modelu (brak danych historycznych) – pokazywane jako informacja.
Uczenie: python typer/ocena.py [katalog_football_data]  (zapis tylko, gdy model nie gorszy od samych kursów w teście).
"""
import os, sys, re, json, glob, collections
import numpy as np

KAT = os.path.dirname(__file__)
PLIKI = {c: os.path.join(KAT, f'model_ocena_{c}.txt') for c in ('wyn', 'o25', 'o15', 'u35', 'btts')}
DRUZ = ['pkt5', 'gf5', 'ga5', 'pkt_dom', 'd5', 'o25_5', 'bt5', 'cs5', 'fts5', 'ppg', 'gd', 'm', 'dr', 'gpm',
        'opp5', 'odp', 'do_spadku', 'do_lidera', 'dominacja']        # wersja 112: siła rywali w formie, odpoczynek, stawka, jakość gry
CECHY = [f'{s}_{c}' for s in 'ha' for c in DRUZ] + ['h2h_n', 'h2h_w', 'h2h_d', 'h2h_l', 'h2h_g', 'etap', 'r1', 'rX', 'r2', 'ro25']
MASKA = 0.4          # w uczeniu część „jakości gry” ukryta – na żywo xG z FotMob jest tylko dla części lig
_M = {}


def _gole(w):
    try: a, b = [int(x) for x in re.findall(r'\d+', str(w))[:2]]; return a, b
    except Exception: return None


def _forma_cechy(mecze, gosp):
    """mecze: lista (nasze_gole, ich_gole, u_siebie) – najstarszy pierwszy, maks. 5 ostatnich."""
    L = mecze[-5:]; x = {}
    f = lambda v: float(np.mean(v)) if v else np.nan
    pk = [3 if g > s else (1 if g == s else 0) for g, s, _ in L]
    x['pkt5'], x['gf5'], x['ga5'] = f(pk), f([g for g, _, _ in L]), f([s for _, s, _ in L])
    x['pkt_dom'] = f([3 if g > s else (1 if g == s else 0) for g, s, d in L if d == gosp])
    n = len(L)
    x['d5'] = sum(1 for g, s, _ in L if g == s) if n else np.nan
    x['o25_5'] = sum(1 for g, s, _ in L if g + s >= 3) if n else np.nan
    x['bt5'] = sum(1 for g, s, _ in L if g > 0 and s > 0) if n else np.nan
    x['cs5'] = sum(1 for g, s, _ in L if s == 0) if n else np.nan
    x['fts5'] = sum(1 for g, s, _ in L if g == 0) if n else np.nan
    return x, n


def _sezon_cechy(pkt, w, d, l, gf, ga):
    m = w + d + l
    if not m: return dict(ppg=np.nan, gd=np.nan, m=0.0, dr=np.nan, gpm=np.nan)
    return dict(ppg=pkt / m, gd=(gf - ga) / m, m=float(m), dr=d / m, gpm=(gf + ga) / m)


def _rynek_cechy(r1, rX, r2, ro25):
    return dict(r1=r1, rX=rX, r2=r2, ro25=ro25)


# ------------------------------------------------------------------ na żywo (teczka FotMob + rynek Pinnacle)
def _podobne(a, b):
    a, b = a.lower(), b.lower()
    return a in b or b in a or a.split()[:1] == b.split()[:1]


def cechy_meczu(T, h, a, rynek):
    T = T or {}; rn = rynek or {}; x = {}
    for s, k, gosp in (('h', 'forma_h', True), ('a', 'forma_a', False)):
        M = []
        for m in (T.get(k) or [])[-5:]:
            g = _gole(m.get('wynik'))
            if not g: continue
            M.append((g[0], g[1], True) if m.get('dom') else (g[1], g[0], False))
        f, n = _forma_cechy(M, gosp)
        x.update({f'{s}_{c}': v for c, v in f.items()}); x[f'{s}_n'] = n
        tb = (T.get('tabela') or {}).get(s) or {}
        try:
            w, d, l = [int(v) for v in str(tb['bilans']).split('-')]; gf, ga = _gole(tb.get('bramki'))
            sz = _sezon_cechy(float(tb['pkt']), w, d, l, gf, ga)
        except Exception: sz = _sezon_cechy(0, 0, 0, 0, 0, 0); sz['m'] = np.nan
        x.update({f'{s}_{c}': v for c, v in sz.items()})
    tb = T.get('tabela') or {}
    wsz = tb.get('wszystkie') or {}          # nazwa → [pkt, mecze]
    def ppg_rywala(nazwa):
        for n_, v in wsz.items():
            if nazwa and _podobne(n_, str(nazwa)) and v[1]: return v[0] / v[1]
        return np.nan
    li = tb.get('linie') or {}
    for s, k in (('h', 'forma_h'), ('a', 'forma_a')):
        L = (T.get(k) or [])[-5:]
        v = [ppg_rywala(m.get('rywal')) for m in L]; v = [q for q in v if q == q]
        x[f'{s}_opp5'] = float(np.mean(v)) if len(v) >= 3 else np.nan
        o = (T.get(f'odpoczynek_{s}') or {}).get('dni_od_ostatniego')
        x[f'{s}_odp'] = float(min(max(o, 1), 21)) if isinstance(o, (int, float)) else np.nan
        r_ = tb.get(s) or {}
        try:
            x[f'{s}_do_spadku'] = (float(r_['pkt']) - float(li['spadek'])) / max(float(r_['mecze']), 1)
            x[f'{s}_do_lidera'] = (float(li['lider']) - float(r_['pkt'])) / max(float(r_['mecze']), 1)
        except Exception: x[f'{s}_do_spadku'] = x[f'{s}_do_lidera'] = np.nan
        xg = tb.get(f'xg_{s}') or {}
        try: x[f'{s}_dominacja'] = float(xg['xg']) / (float(xg['xg']) + float(xg['xga']))
        except Exception: x[f'{s}_dominacja'] = np.nan
    try: x['etap'] = float((tb.get('h') or {})['mecze']) / max(2 * (int(tb['druzyn']) - 1), 1)
    except Exception: x['etap'] = np.nan
    w = d = l = 0; gg = []
    for m in ((T.get('h2h') or {}).get('ostatnie') or [])[:5]:
        g = _gole(m.get('wynik')); mecz = str(m.get('mecz', ''))
        if not g or ' – ' not in mecz: continue
        gh, ga_ = g if _podobne(mecz.split(' – ', 1)[0].strip(), h) else (g[1], g[0])
        w += gh > ga_; d += gh == ga_; l += gh < ga_; gg.append(g[0] + g[1])
    x.update(h2h_n=w + d + l, h2h_w=w, h2h_d=d, h2h_l=l, h2h_g=float(np.mean(gg)) if gg else np.nan)
    x.update(_rynek_cechy(rn.get('1', np.nan), rn.get('X', np.nan), rn.get('2', np.nan), rn.get('Over 2.5', np.nan)))
    return x


def szanse(T, h, a, rynek):
    """Szanse wszystkich typów z jednej oceny albo None (za mało danych o formie / brak kursów 1X2)."""
    try:
        x = cechy_meczu(T, h, a, rynek)
        if x['h_n'] < 4 or x['a_n'] < 4 or not (x['r1'] == x['r1']): return None
        import lightgbm as lgb
        for c, p in PLIKI.items():
            if c not in _M: _M[c] = lgb.Booster(model_file=p)
        v = np.array([[x[c] for c in CECHY]], dtype=float)
        p1, pX, p2 = _M['wyn'].predict(v)[0]
        o25, o15, u35, bt = (float(_M[c].predict(v)[0]) for c in ('o25', 'o15', 'u35', 'btts'))
        return {'1': float(p1), 'X': float(pX), '2': float(p2), '1X': float(p1 + pX), 'X2': float(p2 + pX), '12': float(p1 + p2),
                'Over 2.5': o25, 'Under 2.5': 1 - o25, 'Over 1.5': o15, 'Under 3.5': u35, 'BTTS Tak': bt, 'BTTS Nie': 1 - bt}
    except Exception:
        return None


# ------------------------------------------------------------------ historia (football-data.co.uk) i uczenie
def _kol(d, *nazwy):
    for n in nazwy:
        if n in d.columns: return d[n]
    return None


def dane_historyczne(kat):
    import pandas as pd
    R = []
    for f in sorted(glob.glob(os.path.join(kat, '*_*.csv'))):
        try: d = pd.read_csv(f, encoding='latin1', on_bad_lines='skip')
        except Exception: continue
        if 'FTHG' not in d or 'HomeTeam' not in d: continue
        d = d.dropna(subset=['HomeTeam', 'AwayTeam', 'FTHG', 'FTAG']).copy()
        nm = os.path.basename(f)[:-4]; d['lig'], d['sez'] = nm.split('_')[0], nm.split('_')[-1]
        d['dt'] = pd.to_datetime(d['Date'], dayfirst=True, errors='coerce')
        out = d[['lig', 'sez', 'dt', 'HomeTeam', 'AwayTeam', 'FTHG', 'FTAG']].copy()
        for s, k in (('H', 'k1'), ('D', 'kX'), ('A', 'k2')):
            c = _kol(d, f'PS{s}', f'Avg{s}', f'B365{s}', f'BbAv{s}'); out[k] = c if c is not None else np.nan
        for s, k in (('>2.5', 'ko'), ('<2.5', 'ku')):
            c = _kol(d, f'P{s}', f'Avg{s}', f'B365{s}', f'BbAv{s}'); out[k] = c if c is not None else np.nan
        for c in ('HST', 'AST'): out[c] = d[c] if c in d else np.nan
        R.append(out)
    D = pd.concat(R).dropna(subset=['dt']).sort_values('dt', kind='stable').reset_index(drop=True)
    D.columns = ['lig', 'sez', 'dt', 'h', 'a', 'gh', 'ga', 'k1', 'kX', 'k2', 'ko', 'ku', 'hst', 'ast']
    for c in ('k1', 'kX', 'k2', 'ko', 'ku', 'hst', 'ast'): D[c] = pd.to_numeric(D[c], errors='coerce')
    druzyn = D.groupby(['lig', 'sez']).h.nunique().to_dict()
    sot = collections.defaultdict(lambda: [0.0, 0.0])                # celne strzały za/przeciw w sezonie
    ostatni = {}
    rng = np.random.default_rng(7)
    tab_ls = collections.defaultdict(dict)
    hist = collections.defaultdict(list); h2h = collections.defaultdict(list)
    tab = collections.defaultdict(lambda: [0, 0, 0, 0, 0, 0])      # pkt, w, d, l, gf, ga
    rows = []
    for r in D.itertuples():
        x = {}
        lig_tab = list(tab_ls[(r.lig, r.sez)].values())
        nd = druzyn.get((r.lig, r.sez), 20)
        pk_sort = sorted((v[0] for v in lig_tab), reverse=True)
        lider = pk_sort[0] if pk_sort else np.nan
        spadek = pk_sort[nd - 3] if len(pk_sort) >= nd - 2 else np.nan       # punkty pierwszego miejsca spadkowego (3 spadają)
        maska = rng.random() < MASKA
        for s, t, gosp in (('h', r.h, True), ('a', r.a, False)):
            f, n = _forma_cechy([(g, q, dd) for g, q, dd, *_ in hist[t]], gosp); x.update({f'{s}_{c}': v for c, v in f.items()}); x[f'{s}_n'] = n
            T = tab[(r.lig, r.sez, t)]; x.update({f'{s}_{c}': v for c, v in _sezon_cechy(*T).items()})
            op = [o for *_, o in hist[t][-5:] if o == o]
            x[f'{s}_opp5'] = float(np.mean(op)) if len(op) >= 3 else np.nan
            x[f'{s}_odp'] = float(min(max((r.dt - ostatni[t]).days, 1), 21)) if t in ostatni else np.nan
            m_ = max(T[1] + T[2] + T[3], 1)
            x[f'{s}_do_spadku'] = (T[0] - spadek) / m_ if T[1] + T[2] + T[3] and spadek == spadek else np.nan
            x[f'{s}_do_lidera'] = (lider - T[0]) / m_ if T[1] + T[2] + T[3] and lider == lider else np.nan
            so = sot[(r.lig, r.sez, t)]
            x[f'{s}_dominacja'] = so[0] / (so[0] + so[1]) if (so[0] + so[1]) >= 20 and not maska else np.nan
        x['etap'] = (tab[(r.lig, r.sez, r.h)][1] + tab[(r.lig, r.sez, r.h)][2] + tab[(r.lig, r.sez, r.h)][3]) / max(2 * (nd - 1), 1)
        k = tuple(sorted((r.h, r.a))); hh = h2h[k][-5:]
        x.update(h2h_n=len(hh), h2h_w=sum(1 for w, g1, g2 in hh if (g1 > g2) == (w == r.h) and g1 != g2),
                 h2h_d=sum(1 for _, g1, g2 in hh if g1 == g2), h2h_g=float(np.mean([g1 + g2 for _, g1, g2 in hh])) if hh else np.nan)
        x['h2h_l'] = len(hh) - x['h2h_w'] - x['h2h_d']
        inv = [1 / v if v and v > 1 else np.nan for v in (r.k1, r.kX, r.k2)]; S = sum(inv)
        io = [1 / v if v and v > 1 else np.nan for v in (r.ko, r.ku)]
        x.update(_rynek_cechy(inv[0] / S, inv[1] / S, inv[2] / S, io[0] / (io[0] + io[1])))
        x.update(sez=r.sez, dt=r.dt, gh=r.gh, ga=r.ga, lig=r.lig, dh=r.h, da=r.a)
        rows.append(x)
        ppg = lambda t: (lambda T: T[0] / (T[1] + T[2] + T[3]) if (T[1] + T[2] + T[3]) else np.nan)(tab[(r.lig, r.sez, t)])
        hist[r.h].append((r.gh, r.ga, True, ppg(r.a))); hist[r.a].append((r.ga, r.gh, False, ppg(r.h))); h2h[k].append((r.h, r.gh, r.ga))
        ostatni[r.h] = ostatni[r.a] = r.dt
        if r.hst == r.hst and r.ast == r.ast:
            sot[(r.lig, r.sez, r.h)][0] += r.hst; sot[(r.lig, r.sez, r.h)][1] += r.ast
            sot[(r.lig, r.sez, r.a)][0] += r.ast; sot[(r.lig, r.sez, r.a)][1] += r.hst
        for t, gf, ga in ((r.h, r.gh, r.ga), (r.a, r.ga, r.gh)):
            T = tab[(r.lig, r.sez, t)]; tab_ls[(r.lig, r.sez)][t] = T; T[0] += 3 if gf > ga else (1 if gf == ga else 0)
            T[1 + (0 if gf > ga else (1 if gf == ga else 2))] += 1; T[4] += gf; T[5] += ga
    X = pd.DataFrame(rows)
    X['wyn'] = np.select([X.gh > X.ga, X.gh == X.ga], [0, 1], 2)
    s = X.gh + X.ga
    X['o25'], X['o15'], X['u35'], X['btts'] = (s >= 3).astype(int), (s >= 2).astype(int), (s <= 3).astype(int), ((X.gh > 0) & (X.ga > 0)).astype(int)
    return X


PARAM = dict(n_estimators=400, learning_rate=0.02, num_leaves=7, min_child_samples=400, reg_lambda=10, subsample=0.8, subsample_freq=1,
             colsample_bytree=0.8, random_state=1, verbose=-1)


def ucz(kat='/tmp/fd', zapisz=True):
    import lightgbm as lgb
    from sklearn.metrics import log_loss
    X = dane_historyczne(kat)
    X = X[(X.h_n >= 4) & (X.a_n >= 4) & X.r1.notna()].copy()
    tr, te = X[X.sez < '2223'], X[X.sez >= '2223']
    raport = {}
    m = lgb.LGBMClassifier(objective='multiclass', **PARAM).fit(tr[CECHY], tr.wyn)
    p = m.predict_proba(te[CECHY]); r = te[['r1', 'rX', 'r2']].values
    raport['wyn'] = dict(rynek=round(log_loss(te.wyn, r), 5), model=round(log_loss(te.wyn, p), 5), n=len(te))
    ok = raport['wyn']['model'] <= raport['wyn']['rynek'] + 0.0005      # równy rynkowi (nie gorszy niż o 0,05%)
    for c in ('o25', 'o15', 'u35', 'btts'):
        t2 = te if c != 'o25' else te[te.ro25.notna()]
        pm = lgb.LGBMClassifier(**PARAM).fit(tr[CECHY], tr[c]).predict_proba(t2[CECHY])[:, 1]
        raport[c] = dict(model=round(log_loss(t2[c], pm), 5), bazowo=round(log_loss(t2[c], np.full(len(t2), tr[c].mean())), 5), n=len(t2))
        if c == 'o25': raport[c]['rynek'] = round(log_loss(t2[c], t2.ro25.clip(0.01, 0.99)), 5)
    print(json.dumps(raport, indent=1))
    if not zapisz: return raport, te.assign(p1=p[:, 0], pX=p[:, 1], p2=p[:, 2])
    if not ok: print('Model 1/X/2 gorszy od samych kursów – nie zapisuję.'); return raport, None
    lgb.LGBMClassifier(objective='multiclass', **PARAM).fit(X[CECHY], X.wyn).booster_.save_model(PLIKI['wyn'])
    for c in ('o25', 'o15', 'u35', 'btts'):
        lgb.LGBMClassifier(**PARAM).fit(X[CECHY], X[c]).booster_.save_model(PLIKI[c])
    print('zapisano'); return raport, None


if __name__ == '__main__':
    ucz(sys.argv[1] if len(sys.argv) > 1 else '/tmp/fd')


# ------------------------------------------------------------------ wersja 113: wyjaśnienie oceny (co podniosło / obniżyło szansę)
_SR = {}
GRUPY = {
    'wyniki': ['pkt5', 'pkt_dom', 'opp5'],
    'gole': ['gf5', 'ga5', 'o25_5', 'bt5', 'cs5', 'fts5', 'd5'],
    'sezon': ['ppg', 'gd', 'dr', 'gpm'],
    'stawka': ['do_spadku', 'do_lidera'],
    'jakosc': ['dominacja'],
    'odpoczynek': ['odp'],
}


def _p_typ(v, typ):
    if typ in ('1', 'X', '2', '1X', 'X2', '12'):
        p1, pX, p2 = _M['wyn'].predict(v)[0]
        return {'1': p1, 'X': pX, '2': p2, '1X': p1 + pX, 'X2': p2 + pX, '12': p1 + p2}[typ]
    c = {'Over 2.5': 'o25', 'Under 2.5': 'o25', 'Over 1.5': 'o15', 'Under 3.5': 'u35', 'BTTS Tak': 'btts', 'BTTS Nie': 'btts'}[typ]
    p = float(_M[c].predict(v)[0])
    return 1 - p if typ in ('Under 2.5', 'BTTS Nie') else p


def _opis_grupy(g, s, nazwa, x):
    f = lambda k: x.get(f'{s}_{k}')
    try:
        if g == 'wyniki':
            t = f'{nazwa}: forma {f("pkt5"):.1f} pkt na mecz w 5 ostatnich'
            if f('opp5') == f('opp5'): t += f' (rywale średnio {f("opp5"):.1f} pkt na mecz)'
            return t
        if g == 'gole':
            return (f'{nazwa}: w 5 ostatnich meczach strzela {f("gf5"):.1f}, traci {f("ga5"):.1f} na mecz; min. 3 gole w {int(f("o25_5"))} z 5, '
                    f'obie strzelały w {int(f("bt5"))} z 5')
        if g == 'sezon':
            return f'{nazwa} w sezonie: {f("ppg"):.1f} pkt na mecz, {f("gpm"):.1f} gola na mecz, remisy {round(f("dr") * 100)}%'
        if g == 'stawka':
            return f'{nazwa}: {f("do_spadku") * max(f("m"), 1):+.0f} pkt nad strefą spadkową, {f("do_lidera") * max(f("m"), 1):.0f} pkt straty do lidera'
        if g == 'jakosc':
            return f'{nazwa}: {round(f("dominacja") * 100)}% sytuacji w swoich meczach (xG)'
        if g == 'odpoczynek':
            return f'{nazwa}: {int(f("odp"))} dni od ostatniego meczu'
    except Exception: return None
    return None


def wyjasnij(T, h, a, rynek, typ, prog=0.01):
    """Lista (zmiana szansy, opis): o ile każda grupa faktów zmienia szansę typu względem zwykłej drużyny (wg tego samego modelu,
    który liczy procent). Dodatnie = podnosi, ujemne = obniża."""
    try:
        if szanse(T, h, a, rynek) is None: return []
        if not _SR: _SR.update(json.load(open(os.path.join(KAT, 'model_ocena_srednie.json'))))
        x = cechy_meczu(T, h, a, rynek)
        baza = np.array([[x[c] for c in CECHY]], dtype=float)
        p0 = _p_typ(baza, typ); out = []
        for s, nazwa in (('h', h), ('a', a)):
            for g, kol in GRUPY.items():
                v = baza.copy(); zm = False
                for k in kol:
                    c = f'{s}_{k}'; i = CECHY.index(c)
                    if v[0, i] == v[0, i]: v[0, i] = _SR[c]; zm = True
                if not zm: continue
                d = p0 - _p_typ(v, typ)
                if abs(d) >= prog:
                    o = _opis_grupy(g, s, nazwa, x)
                    if o: out.append((round(float(d), 3), o))
        v = baza.copy()
        for c in ('h2h_n', 'h2h_w', 'h2h_d', 'h2h_l', 'h2h_g'): v[0, CECHY.index(c)] = np.nan
        d = p0 - _p_typ(v, typ)
        if abs(d) >= prog and x['h2h_n']:
            out.append((round(float(d), 3), f'mecze {h} – {a}: {x["h2h_w"]} wygrane {h}, {x["h2h_d"]} remisy, {x["h2h_l"]} wygrane {a}'
                                            + (f', średnio {x["h2h_g"]:.1f} gola' if x['h2h_g'] == x['h2h_g'] else '')))
        out.sort(key=lambda q: -abs(q[0]))
        return out[:6]
    except Exception:
        return []


def rozklad(T, h, a, rynek, typ, prog=0.015):
    """Wersja 113: z czego składa się procent typu – część z kursów (ten sam model, drużyny jak przeciętne), wpływ faktów
    o drużynach (pkt), najważniejsze fakty z ich wpływem i to, czego model NIE wlicza (braki, zmęczenie)."""
    try:
        if szanse(T, h, a, rynek) is None: return None
        if not _SR: _SR.update(json.load(open(os.path.join(KAT, 'model_ocena_srednie.json'))))
        x = cechy_meczu(T, h, a, rynek)
        v = np.array([[x[c] for c in CECHY]], dtype=float); w = v.copy()
        for i, c in enumerate(CECHY):
            if c not in ('r1', 'rX', 'r2', 'ro25'): w[0, i] = _SR[c]
        pf, pk = float(_p_typ(v, typ)), float(_p_typ(w, typ))
        nie = []
        for s, nazwa, k in (('h', h, 'braki_h'), ('a', a, 'braki_a')):
            wz = [q.get('nazwa') for q in ((T or {}).get(k) or []) if q.get('wazny')]
            if wz: nie.append(f'{nazwa} bez {len(wz)} ważn{"ego zawodnika" if len(wz) == 1 else "ych zawodników"} ({", ".join(wz[:3])})')
            o = (T or {}).get(f'odpoczynek_{s}') or {}
            if (o.get('meczow_w_14_dniach') or 0) >= 4: nie.append(f'{nazwa}: {o["meczow_w_14_dniach"]} mecze w 14 dni')
        return dict(p=round(pf, 3), p_kursy=round(pk, 3), fakty=[[d, t] for d, t in wyjasnij(T, h, a, rynek, typ, prog)], nie_wliczone=nie)
    except Exception:
        return None
