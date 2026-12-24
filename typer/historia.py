"""Wersja 128 – HISTORIA DRUŻYN przy „obie drużyny strzelą” (BTTS).
Model uczony na 479 tys. meczów z 818 lig (2005–2015, wyniki + kursy; lab/uczenie/bttsnn.py) mówi, czy dotychczasowe mecze obu drużyn
potwierdzają zakład ponad to, co widać w kursach 1X2: s > 0 = za, s < 0 = przeciw. Test na kursach Superbet/Fortuna 28.10–21.12.2026
(8291 meczów, lab/uczenie/btts26.py, regula.py): BTTS Tak 1,8–2,6 – s > 0,05 weszło 53%, s < −0,03 weszło 45%.
Zasada: BTTS Tak tylko z s > PROG_S i ≥ MIN_MECZY meczami obu drużyn; szansa = logit(nauka) + SILA·s.
Pamięć drużyn: historia_dane/stan.json.gz (oceny i średnie wszystkich drużyn z meczów przed 23.12.2026, nie same mecze), a nowsze wyniki
dokładane są przy każdym uruchomieniu z docs/data/archiwum/wyniki. Siła poprawki douczana codziennie z naszych rozliczonych meczów.
Obok (pole 'por' w archiwum meczów) zapisywany jest typ STAREJ metody – porównanie w docs/data/model_historia.json."""
import os, re, json, gzip, glob, math, time, datetime as dt
import numpy as np

TU = os.path.dirname(os.path.abspath(__file__)); DANE = os.path.join(TU, 'historia_dane'); ARCH = os.path.join(TU, '..', 'docs', 'data', 'archiwum')
PLIK = os.path.join(TU, '..', 'docs', 'data', 'model_historia.json')
OD = '2026-12-25'                        # od tego dnia zasada obowiązuje (typy z 24.12 bez zmian)
PROG_S, MIN_MECZY = 0.04, 6
SILA0, INFO0 = 0.6, 21.0                 # z testu; „ile waży” test przy douczaniu z nowych meczów
CIECIE = dt.datetime(2026, 12, 23)       # stan bazowy zawiera mecze sprzed tej chwili
ZLE = re.compile(r'(?i)\bU\d\d|kobiet|women|młodzież|youth|junior|primavera')
KN = ['elo', 'at', 'df', 'at2', 'df2', 'gs', 'ga', 'gsf', 'gaf', 'rm', 'rmf', 'bt', 'cs', 'fts', 'n', 'rest', 'mr', 'bres']
STAN = dict(ok=False, bledy=[], meczow_nowych=0, druzyn=0, dopasowane=0, z_historia=0)
KR = json.load(open(os.path.join(DANE, 'kraje.json'), encoding='utf-8'))
_lg = lambda p: math.log(min(max(p, .01), .99) / (1 - min(max(p, .01), .99)))
_s = lambda x: 1 / (1 + math.exp(-x))


def _nowa(): return [1500., 0, 0, 0, 0, 1.3, 1.3, 1.3, 1.3, 0., 0., .5, .3, .3, 0, None, 0., 0.]


class Pamiec:
    """Ten sam rachunek co cechy() w lab/uczenie/swiat.py (z P=None)."""
    def __init__(s): s.T, s.L = {}, {}

    def _para(s, kraj, liga, h, a):
        return s.T.get(f'{kraj}|{h}') or _nowa(), s.T.get(f'{kraj}|{a}') or _nowa(), s.L.get(re.sub(r'[\d/]+', '', liga)) or [2.6, .5, .27, .44, .3, 0, 0.]

    @staticmethod
    def _oczek(H, A, l):
        m = math.log(l[0] / 2); c = lambda x: math.exp(min(max(x, -2), 1.6))
        return c(m + l[4] / 2 + H[1] - A[2]), c(m - l[4] / 2 + A[1] - H[2])

    def cechy(s, t, kraj, liga, h, a):
        H, A, l = s._para(kraj, liga, h, a); lh, la = s._oczek(H, A, l); o = {}
        for p, q in (('H_', H), ('A_', A)):
            for i, k in enumerate(KN): o[p + k] = q[i]
            o[p + 'rest'] = 60 if q[15] is None else min((t - q[15]).total_seconds() / 86400, 60)
        o.update(lh=lh, la=la, pbt=(1 - math.exp(-lh)) * (1 - math.exp(-la)), de=H[0] - A[0], Lg=l[0], Lbt=l[1], Lx=l[2], Lh=l[3], Ln=l[5], L6=l[6], nmin=min(H[14], A[14]))
        return o

    def dodaj(s, t, kraj, liga, h, a, gh, ga):
        H, A, l = s._para(kraj, liga, h, a); lh, la = s._oczek(H, A, l)
        s.T[f'{kraj}|{h}'], s.T[f'{kraj}|{a}'], s.L[re.sub(r'[\d/]+', '', liga)] = H, A, l
        r = 1. if gh > ga else .5 if gh == ga else 0.; e = 1 / (1 + 10 ** (-(H[0] - A[0] + 60) / 400))
        x = 22 * (1 + .5 * math.log1p(abs(gh - ga))) * (r - e); H[0] += x; A[0] -= x
        g1, g2 = min(max(gh - lh, -3), 3), min(max(ga - la, -3), 3)
        for q, z, w in ((H, g1, g2), (A, g2, g1)):
            v = max(.035, .15 / (1 + q[14] / 3)); q[1] += v * z * .6; q[2] -= v * w * .6
        b = float(gh > 0 and ga > 0)
        for q, f, g, z in ((H, gh, ga, r - e), (A, ga, gh, e - r)):
            for c, vv, al in ((5, f, .08), (6, g, .08), (7, f, .25), (8, g, .25), (9, z, .07), (10, z, .22), (11, b, .09), (12, float(g == 0), .09), (13, float(f == 0), .09), (17, b - l[1], .09)):
                q[c] += al * (vv - q[c])
            q[14] += 1; q[15] = t
        al = .01 if l[5] > 100 else 1 / (l[5] + 12)
        for c, vv in ((0, gh + ga), (1, b), (2, float(gh == ga)), (3, float(gh > ga)), (4, min(max(gh - ga, -3), 3) * .6)): l[c] += al * (vv - l[c])
        l[5] += 1

    def zapisz(s, plik):
        T = {k: [x.isoformat() if i == 15 and x else round(float(x), 4) if x is not None else None for i, x in enumerate(v)] for k, v in s.T.items()}
        with gzip.open(plik, 'wt', encoding='utf-8') as f: json.dump(dict(T=T, L={k: [round(float(x), 5) for x in v] for k, v in s.L.items()}), f, ensure_ascii=False)

    def wczytaj(s, plik):
        with gzip.open(plik, 'rt', encoding='utf-8') as f: d = json.load(f)
        s.T, s.L = d['T'], d['L']
        for v in s.T.values(): v[15] = dt.datetime.fromisoformat(v[15]) if v[15] else None
        return s


def liga_kraj(z):
    kr, _, li = z.partition(':'); kr = KR.get(kr, kr.lower())
    return kr, kr + ': ' + re.split(r' - (?!grupa|group)', li.strip(), flags=re.I)[0].lower().replace('grupa', 'group').replace(' ', '-')


def czas(t): return dt.datetime.strptime(t[:16], '%Y-%m-%dT%H:%M') + dt.timedelta(hours=1)


def pamiec():
    """Stan bazowy + wszystkie wyniki zebrane przez aplikację od 23.12.2026."""
    P = Pamiec().wczytaj(os.path.join(DANE, 'stan.json.gz')); N = {}
    for f in sorted(glob.glob(os.path.join(ARCH, 'wyniki', '*.json.gz'))):
        if os.path.basename(f)[:10] < '2026-12-22': continue
        try:
            with gzip.open(f, 'rt', encoding='utf-8') as g: W = json.load(g).get('wyniki') or []
        except Exception as e: STAN['bledy'].append(f'{os.path.basename(f)}: {e}'[:120]); continue
        for r in W:
            if r.get('sp') != 'pilka' or r.get('zr') != 'flash' or not r.get('koniec') or r.get('gh') is None or not r.get('t') or not r.get('h') or not r.get('a') or ZLE.search(r['liga']): continue
            t = czas(r['t'])
            if t >= CIECIE: N[r['id']] = (t, r)
    for t, r in sorted(N.values(), key=lambda x: x[0]):
        g = r.get('reg') or [r['gh'], r['ga']]; kr, li = liga_kraj(r['liga'])
        P.dodaj(t, kr, li, r['h'], r['a'], g[0], g[1])
    STAN['meczow_nowych'] = len(N); STAN['druzyn'] = len(P.T); return P


class Model:
    def __init__(s):
        import lightgbm as lgb
        with gzip.open(os.path.join(DANE, 'model.json.gz'), 'rt', encoding='utf-8') as f: d = json.load(f)
        s.g = {n: (c, lgb.Booster(model_str=m)) for n, c, m in d['gbm']}; s.siec = [{k: np.array(v) for k, v in x.items()} for x in d['siec']]; s.mu, s.sd, s.kol = np.array(d['mu']), np.array(d['sd']), d['kol']

    def sygnal(s, c, p1, px, p2):
        """Ile historia dokłada do kursów 1X2 (w skali logit); dodatnie = częściej obie strzelą."""
        X = dict(c, pH=math.log(p1), pX=math.log(px), pA=math.log(p2)); X.update(sbt=X['H_bt'] + X['A_bt'], sbr=X['H_bres'] + X['A_bres'], x1=X['H_gs'] + X['A_ga'], x2=X['A_gs'] + X['H_ga'], m=min(X['lh'], X['la']), sf=X['H_fts'] + X['A_cs'], sf2=X['A_fts'] + X['H_cs'])
        g = {n: float(m.predict(np.array([[X[k] for k in k_]], float), raw_score=True)[0]) for n, (k_, m) in s.g.items()}
        z = np.clip((np.array([X[k] for k in s.kol], float) - s.mu) / s.sd, -4, 4); f = lambda x: x / (1 + np.exp(-x)); o = []
        for w in s.siec: h = f(w['0.weight'] @ z + w['0.bias']); h = f(w['3.weight'] @ h + w['3.bias']); o.append(float((w['6.weight'] @ h + w['6.bias'])[0]))
        return float(np.mean([g['g12'], g['g5'], g['g31'], g['los'], np.mean(o)])) - g['baza']


def popraw(k, t, r, sila=None):
    """Szansa zakładu po uwzględnieniu historii; None = zakładu nie dajemy. Bez trybu historii – bez zmian."""
    if not r.get('hist_tryb') or not k.startswith('BTTS'): return t
    h = r.get('hist') or {}; s = h.get('s'); z = h.get('sila', SILA0) if sila is None else sila
    if k == 'BTTS Tak': return None if s is None or h.get('n', 0) < MIN_MECZY or s <= PROG_S else _s(_lg(t) + z * s)
    return t if s is None or h.get('n', 0) < MIN_MECZY else _s(_lg(t) - z * s)


def _trafiony(k, w):
    import mecze_dnia as MD
    return MD.trafiony(k, w)


def ucz_i_porownaj(trafiony=None, dni=400):
    """Siła poprawki z rozliczonych meczów + stara metoda kontra nowa (8 najlepszych zakładów dziennie, zamrożonych przy pierwszym liczeniu dnia)."""
    trafiony = trafiony or _trafiony; a = b = 0.; n = 0; P = {'stara': [], 'nowa': [], 'przebieg': []}; pas = {}
    for f in sorted(glob.glob(os.path.join(ARCH, 'mecze', '*.json.gz')))[-dni:]:
        d = os.path.basename(f)[:10]
        if d < OD: continue
        try: R = json.load(gzip.open(f))
        except Exception: continue
        for q in P:
            K = sorted([(r['por'][q], r) for r in R.values() if (r.get('por') or {}).get(q)], key=lambda x: -x[0]['e'])[:8]
            for y, r in K:
                tr = trafiony(y['typ'], r.get('wynik')) if r.get('koniec') else None
                if tr is not None: P[q].append((int(tr), y['kurs'], y['typ']))
        for r in R.values():
            h = r.get('hist') or {}
            if not r.get('koniec') or h.get('s') is None or not h.get('t') or h.get('n', 0) < MIN_MECZY: continue
            tr = trafiony('BTTS Tak', r.get('wynik'))
            if tr is None: continue
            a += (int(tr) - h['t']) * h['s']; b += h['t'] * (1 - h['t']) * h['s'] ** 2; n += 1
            q = 'potwierdza' if h['s'] > PROG_S else 'przeczy' if h['s'] < -.03 else 'obojetnie'; v = pas.setdefault(q, [0, 0, 0.]); v[0] += 1; v[1] += int(tr); v[2] += h['t']
    sila = min(max((a + SILA0 * INFO0) / (b + INFO0), 0), 1.2)
    st = lambda x: dict(typow=len(x), weszlo=sum(y[0] for y in x), kurs=round(float(np.mean([y[1] for y in x])), 2) if x else None, zwrot=round(float(np.mean([y[0] * y[1] for y in x])), 3) if x else None)
    return dict(sila=round(sila, 3), meczow=n, od=OD, porownanie={k: st(v) for k, v in P.items()}, historia={k: dict(n=v[0], weszlo=v[1], oczekiwane=round(v[2], 1)) for k, v in pas.items()})


def dolicz(rek, dni, dzis, dopasuj, nauka, model, szansa_nauka, trafiony, blad=print):
    """Dopisuje do meczów (jeszcze nierozpoczętych) sygnał historii i po cichu typ starej i nowej metody."""
    import pandas as pd, flash as FL
    dni = [d for d in dni if d >= OD]
    if not dni: return
    P, M = pamiec(), Model()
    try: W_ = ucz_i_porownaj(trafiony)
    except Exception as e: blad(f'historia – porównanie: {type(e).__name__} {e}'); W_ = dict(sila=SILA0)
    teraz = pd.Timestamp.now(tz='UTC')
    for d in dni:
        F = []
        for proba in range(3):
            F = [(w['h'], w['a'], pd.Timestamp(w['t'].replace('Z', '+00:00')), w) for w in FL.dzien(d, sporty=dict(mapa={'1': 'pilka'})) if w.get('t') and w.get('h') and w.get('a') and not ZLE.search(w['liga'])]
            if len(F) >= 10 or len(rek[d]) < 5: break
            time.sleep(4)
        else: blad(f'historia: brak listy meczów {d}')       # zostaje sygnał z poprzedniego liczenia; mecz bez sygnału nie dostaje „obie strzelą”
        for r in rek[d].values():
            t = pd.Timestamp(r['t'])
            if r.get('start') or r.get('koniec') or t <= teraz: continue
            r['hist_tryb'] = 1; m = model(r)
            if len(F) >= 10: r.pop('hist', None)
            w = dopasuj(dict(h=r['h'], a=r['a'], t=t), F, tol_min=45)
            if w and m.get('1') and m.get('2') and m['1'] + m['2'] < .99:
                STAN['dopasowane'] += 1; kr, li = liga_kraj(w['liga']); c = P.cechy(czas(w['t']), kr, li, w['h'], w['a'])
                if c['nmin'] >= MIN_MECZY:
                    STAN['z_historia'] += 1; h = r['hist'] = dict(s=round(M.sygnal(c, m['1'], 1 - m['1'] - m['2'], m['2']), 4), n=int(c['nmin']), sila=W_['sila'])
                    ku = max([x.get('BTTS Tak') or 0 for x in (r.get('ceny') or {}).values()] or [0])
                    if ku and m.get('BTTS Tak'): h['t'] = round(szansa_nauka('BTTS Tak', m['BTTS Tak'], ku), 4)
            if d == dzis:
                po = r.setdefault('por', {})
                for q, rr in (('stara', dict(r, model=m, hist_tryb=0)), ('nowa', dict(r, model=m))):
                    if q not in po:
                        y = nauka(rr)
                        if y: po[q] = dict(typ=y['typ'], kurs=y['kurs'], p=round(y['p'], 4), e=round(y['e'], 4), buk=y['buk'])
    STAN['ok'] = True
    with open(PLIK, 'w', encoding='utf-8') as f: json.dump(dict(W_, stan=STAN), f, ensure_ascii=False, indent=1)
