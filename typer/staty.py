# -*- coding: utf-8 -*-
"""Wersja 132 – MODEL STATYSTYK MECZU: rzuty rożne, strzały, strzały celne, faule i żółte kartki każdej drużyny.
Uczy się na tych samych cechach co model przebiegu (styl gry, siła, tabela, zmęczenie, kursy z poprzednich meczów…) plus gole oczekiwane
przez rynek (kurs na TEN mecz – znany przed pierwszym gwizdkiem). Rozkład liczby zdarzeń: ujemny dwumianowy (rozrzut większy niż Poisson).
Nauka: nauka_przebieg.main → przebieg_dane/modele_staty.json.gz; na żywo: przebieg.dolicz. Sprawdzian na kursach: lab/uczenie/statystyki.py."""
import gzip, json, math, os
import numpy as np
import przebieg as P

CELE = {'rozne': 'wonCorners', 'strzaly': 'totalShots', 'celne': 'shotsOnTarget', 'faule': 'foulsCommitted', 'zolte': 'yellowCards'}
IDX = {c: P.CECHY.index(k) for c, k in CELE.items()}
NAZWY = P.KLUBY + ['kurs_gh', 'kurs_ga', 'kurs_roz', 'kurs_suma']
PAR = dict(objective='poisson', learning_rate=.025, num_leaves=15, min_child_samples=300, feature_fraction=.3, bagging_fraction=.7, bagging_freq=1, lambda_l2=20, verbose=-1, max_bin=127)
PLIK = os.path.join(P.DANE, 'modele_staty.json.gz')


def kolumny_kursu(k):
    """k = [log goli gospodarza, log goli gościa] z kursów na ten mecz albo None."""
    if not k: return [float('nan')] * 4
    return [k[0], k[1], k[0] - k[1], math.exp(k[0]) + math.exp(k[1])]


def macierz(X, K): return np.column_stack([np.asarray(X)[:, :len(P.KLUBY)], np.array([kolumny_kursu(k) for k in K], 'float32')]).astype('float32')


def wartosci(W, c):
    """(n, 2) liczby zdarzeń gospodarza i gościa; NaN, gdy brak statystyk."""
    i = IDX[c]; o = np.full((len(W), 2), np.nan)
    for j, b in enumerate(W):
        s = b.get('s')
        if not s or len(s) <= i or s[i][0] is None or s[i][1] is None: continue
        t = s[P.CECHY.index('totalShots')]
        if t[0] is None or t[0] + t[1] <= 0: continue
        o[j] = s[i]
    if c in ('rozne', 'faule'): o[np.nansum(o, 1) == 0] = np.nan          # brak danych zapisany jako zera
    return o


def _r(y, m):
    """Rozrzut ujemnego dwumianowego metodą momentów: var = m + m²/r."""
    d = np.mean(((y - m) ** 2 - m) / m ** 2); return float(min(max(1 / d, 2.), 400.)) if d > 0 else 400.


def ucz(W, X, tr, nas=2, watki=4, ile=750):
    """X = macierz(...) z kursami, tr = maska meczów do nauki. Zwraca {cel: dict(h, a – modele; rh, ra, rs – rozrzuty)}."""
    import lightgbm as lgb
    M = {}; lata = np.array([int(b['d'][:4]) + int(b['d'][5:7]) / 12 for b in W]); wg = .85 ** (lata.max() - lata)          # nowsze mecze ważą więcej
    for c in CELE:
        Y = wartosci(W, c); ok = tr & np.isfinite(Y).all(1); m = {}
        for s, n in enumerate('ha'): m[n] = [lgb.train(dict(PAR, seed=z, num_threads=watki), lgb.Dataset(X[ok], Y[ok, s], weight=wg[ok]), ile) for z in range(nas)]
        # rozrzut liczony na ostatniej 1/6 meczów modelem uczonym na wcześniejszych (nie na meczach, które już widział)
        I = np.where(ok)[0]; g = int(len(I) * 5 / 6); A, B = I[:g], I[g:]
        mu = np.column_stack([lgb.train(dict(PAR, seed=9, num_threads=watki), lgb.Dataset(X[A], Y[A, s], weight=wg[A]), ile).predict(X[B]) for s in (0, 1)])
        M[c] = dict(m, rh=_r(Y[B, 0], mu[:, 0]), ra=_r(Y[B, 1], mu[:, 1]), rs=_r(Y[B].sum(1), mu.sum(1)), n=int(ok.sum()))
    return M


def licz(M, X):
    """{cel: (n, 2) średnie}"""
    return {c: np.column_stack([np.mean([z.predict(X) for z in m[n]], 0) for n in 'ha']) for c, m in M.items()}


def ponad(mu, r, linia):
    """Szansa na więcej niż linia (linia …,5)."""
    k = int(math.floor(linia)); p = r / (r + mu); t = p ** r; s = t
    for i in range(1, k + 1): t *= (r + i - 1) / i * (1 - p); s += t
    return float(min(max(1 - s, 0.), 1.))


def szansa(M, mu, c, kto, linia):
    """kto: 's' razem, 'h' gospodarz, 'a' gość. mu = para średnich dla meczu."""
    m = mu[0] + mu[1] if kto == 's' else mu[0] if kto == 'h' else mu[1]
    return ponad(float(m), M[c]['r' + kto], linia)


# ---------------------------------------------------------------- mieszanka z bukmacherem i wybór zakładu
R0 = {'rozne': (45, 14, 12), 'strzaly': (60, 25, 22), 'celne': (60, 18, 16), 'faule': (110, 40, 40), 'zolte': (60, 30, 30)}      # rozrzut do odczytania średniej z kursów (razem, gospodarz, gość)
_lg = lambda p: math.log(min(max(p, .003), .997) / (1 - min(max(p, .003), .997)))


def srednia_rynku(c, kto, linie, m0):
    """Ilu zdarzeń spodziewa się bukmacher: średnia, przy której szanse wszystkich linii najlepiej pasują do jego kursów bez marży.
    linie = [(linia, kurs powyżej, kurs poniżej)], m0 = średnia modelu (punkt startu)."""
    L = [(l, (1 / o) / (1 / o + 1 / u)) for l, o, u in linie if o > 1.02 and u > 1.02]
    if not L: return None
    r = R0[c]['sha'.index(kto)]; f = lambda x: sum(q * (1 - q) * (_lg(ponad(math.exp(x), r, l)) - _lg(q)) ** 2 for l, q in L); a, b = math.log(max(m0, .3)) - .9, math.log(max(m0, .3)) + .9; g = (5 ** .5 - 1) / 2
    for _ in range(36):                                                  # złoty podział
        x, y = b - g * (b - a), a + g * (b - a)
        if f(x) < f(y): b = y
        else: a = x
    return math.exp((a + b) / 2)


def zaklady(c, kto, mod, linie, MIX):
    """Wszystkie zakłady z tego rynku: [(linia, 'powyżej'|'poniżej', kurs, szansa)]. MIX[c + '_' + kto] = [waga modelu, przesunięcie, rozrzut]."""
    x = MIX.get(f'{c}_{kto}'); mk = srednia_rynku(c, kto, linie, mod) if x else None
    if not mk: return []
    mu = math.exp(x[1] + x[0] * math.log(mod) + (1 - x[0]) * math.log(mk)); o = []
    for l, po, pu in linie: p = ponad(mu, x[2], l); o += [(l, 'powyżej', po, p), (l, 'poniżej', pu, 1 - p)]
    return o


def zapisz(M, plik=PLIK):
    with gzip.open(plik, 'wt') as f: json.dump({c: {k: ([z.model_to_string() for z in v] if k in 'ha' else v) for k, v in m.items()} for c, m in M.items()}, f)


def wczytaj(plik=PLIK):
    import lightgbm as lgb
    with gzip.open(plik, 'rt') as f: return {c: {k: ([lgb.Booster(model_str=z) for z in v] if k in ('h', 'a') else v) for k, v in m.items()} for c, m in json.load(f).items()}
