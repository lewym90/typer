"""Wersja 108 – ANALIZA BOISKA: szanse 1/X/2 liczone WYŁĄCZNIE z tego, co dzieje się z drużynami – bez kursów.

Dane z teczki meczu (FotMob): forma z 5 ostatnich meczów (punkty, gole strzelone i stracone, mecze u siebie / na wyjeździe),
tabela (punkty na mecz, bilans bramek na mecz) i 5 ostatnich meczów między tymi drużynami (H2H).
Model (LightGBM, typer/model_boisko.txt) uczony na 11 sezonach 19 lig europejskich (football-data.co.uk, ok. 75 tys. meczów;
uczenie 2015–2022, test 2022–2026 na ok. 20 tys. meczów, których model nie widział):
  pewność ≥60%: weszło 69%; ≥65%: 73%; ≥70%: 77%.
Te same mecze wg samych kursów: ≥60% – 73%. Kursy już zawierają formę i H2H (gospodarz bez wygranej w ≥4 ostatnich H2H:
wygrał 30,9%, kursy zakładały 30,4%), dlatego typ w aplikacji = zgoda boiska i rynku, a przy typie powody z boiska.
"""
import os, re
import numpy as np

PLIK = os.path.join(os.path.dirname(__file__), 'model_boisko.txt')
CECHY = ['h_pkt5', 'h_gf5', 'h_ga5', 'h_pkt_dom', 'h_ppg', 'h_gd', 'a_pkt5', 'a_gf5', 'a_ga5', 'a_pkt_dom', 'a_ppg', 'a_gd',
         'h2h_n', 'h2h_w', 'h2h_d', 'h2h_l', 'h2h_g', 'h_m', 'a_m']
PLIK_GOLE = os.path.join(os.path.dirname(__file__), 'model_boisko_gole.txt')
_M = {}


def _gole(w):
    try: a, b = [int(x) for x in re.findall(r'\d+', str(w))[:2]]; return a, b
    except Exception: return None


def _forma(L, gosp):
    """Forma z listy FotMob: punkty, gole za/przeciw (wynik zapisany jako gospodarz – gość), punkty u siebie / na wyjeździe."""
    pk, gf, ga, dom = [], [], [], []
    for m in (L or [])[-5:]:
        p = {'W': 3, 'D': 1, 'L': 0}.get(str(m.get('w', '')).upper()[:1])
        if p is None: continue
        pk.append(p); g = _gole(m.get('wynik'))
        if g: gf.append(g[0] if m.get('dom') else g[1]); ga.append(g[1] if m.get('dom') else g[0])
        if bool(m.get('dom')) == gosp: dom.append(p)
    f = lambda x: float(np.mean(x)) if x else np.nan
    return f(pk), f(gf), f(ga), f(dom), len(pk)


def _tab(t):
    try:
        m = int(t['mecze']); g = _gole(t.get('bramki'))
        return (t['pkt'] / m if m else np.nan), ((g[0] - g[1]) / m if (m and g) else np.nan)
    except Exception: return np.nan, np.nan


def cechy(T, h, a):
    T = T or {}
    x = {}
    for s, L, gosp in (('h', T.get('forma_h'), True), ('a', T.get('forma_a'), False)):
        x[f'{s}_pkt5'], x[f'{s}_gf5'], x[f'{s}_ga5'], x[f'{s}_pkt_dom'], x[f'{s}_n'] = _forma(L, gosp)
    tb = T.get('tabela') or {}
    x['h_ppg'], x['h_gd'] = _tab(tb.get('h') or {})
    x['a_ppg'], x['a_gd'] = _tab(tb.get('a') or {})
    for s_ in ('h', 'a'):
        try: x[f'{s_}_m'] = float((tb.get(s_) or {})['mecze'])
        except Exception: x[f'{s_}_m'] = np.nan
    w = d = l = 0; gg = []
    ost = ((T.get('h2h') or {}).get('ostatnie') or [])[:5]
    for m in ost:
        g = _gole(m.get('wynik')); mecz = str(m.get('mecz', ''))
        if not g or ' – ' not in mecz: continue
        gosp_w_meczu = mecz.split(' – ', 1)[0].strip()
        nasz_dom = _podobne(gosp_w_meczu, h)
        gh, ga_ = (g if nasz_dom else (g[1], g[0]))
        w += gh > ga_; d += gh == ga_; l += gh < ga_; gg.append(g[0] + g[1])
    x.update(h2h_n=w + d + l, h2h_w=w, h2h_d=d, h2h_l=l, h2h_g=float(np.mean(gg)) if gg else np.nan)
    return x


def _podobne(a, b):
    a, b = a.lower(), b.lower()
    return a in b or b in a or a.split()[:1] == b.split()[:1]


def szanse(T, h, a):
    """{'1','X','2'} z samej analizy boiska albo None (za mało danych: forma < 4 meczów)."""
    try:
        x = cechy(T, h, a)
        if x['h_n'] < 4 or x['a_n'] < 4: return None
        if 'b' not in _M:
            import lightgbm as lgb
            _M['b'] = lgb.Booster(model_file=PLIK)
        p = _M['b'].predict(np.array([[x[c] for c in CECHY]], dtype=float))[0]
        return {'1': float(p[0]), 'X': float(p[1]), '2': float(p[2])}
    except Exception:
        return None


def szansa_gole(T, h, a):
    """Szansa „powyżej 2,5 gola” z samej analizy boiska (wersja 109; test 2022–2026: gdy model mówi ≥60% – weszło 66%,
    gdy <45% – weszło 44%) albo None."""
    try:
        x = cechy(T, h, a)
        if x['h_n'] < 4 or x['a_n'] < 4: return None
        if 'g' not in _M:
            import lightgbm as lgb
            _M['g'] = lgb.Booster(model_file=PLIK_GOLE)
        return float(_M['g'].predict(np.array([[x[c] for c in CECHY]], dtype=float))[0])
    except Exception:
        return None


def powody(T, h, a, typ=None):
    """Krótkie zdania o tym, co się dzieje z drużynami – tylko te, które przemawiają ZA danym typem."""
    T = T or {}; out = []          # (kierunek, zdanie): 'h' / 'a' = za tą drużyną, 'over' / 'under' = za golami
    x = cechy(T, h, a)
    for nazwa, s_, L in ((h, 'h', T.get('forma_h')), (a, 'a', T.get('forma_a'))):
        inny = 'a' if s_ == 'h' else 'h'
        L = [m for m in (L or [])[-5:] if m.get('w')]
        if len(L) >= 4:
            wy = sum(1 for m in L if str(m['w']).upper().startswith('W')); pr = sum(1 for m in L if str(m['w']).upper().startswith('L'))
            if wy >= 4: out.append((s_, f'{nazwa}: {wy} wygrane w {len(L)} ostatnich meczach'))
            elif pr >= 3: out.append((inny, f'{nazwa}: {pr} porażki w {len(L)} ostatnich meczach'))
            elif wy == 0: out.append((inny, f'{nazwa}: bez wygranej w {len(L)} ostatnich meczach'))
    tb = T.get('tabela') or {}
    try:
        ph, pa, n = tb['h']['poz'], tb['a']['poz'], tb.get('druzyn')
        if abs(ph - pa) >= 5: out.append(('h' if ph < pa else 'a', f'w tabeli: {h} {ph}. miejsce, {a} {pa}.' + (f' (na {n})' if n else '')))
    except Exception: pass
    if x['h2h_n'] >= 3:
        if x['h2h_w'] == 0: out.append(('a', f'{h} nie wygrał z {a} w {x["h2h_n"]} ostatnich meczach'))
        elif x['h2h_l'] == 0: out.append(('h', f'{a} nie wygrał z {h} w {x["h2h_n"]} ostatnich meczach'))
        elif x['h2h_w'] >= x['h2h_n'] - 1: out.append(('h', f'{h} wygrał {x["h2h_w"]} z {x["h2h_n"]} ostatnich meczów z {a}'))
        elif x['h2h_l'] >= x['h2h_n'] - 1: out.append(('a', f'{a} wygrał {x["h2h_l"]} z {x["h2h_n"]} ostatnich meczów z {h}'))
        if x['h2h_g'] == x['h2h_g'] and x['h2h_n'] >= 4:
            if x['h2h_g'] >= 3.4: out.append(('over', f'w ich meczach średnio {x["h2h_g"]:.1f} gola'))
            elif x['h2h_g'] <= 1.6: out.append(('under', f'w ich meczach średnio tylko {x["h2h_g"]:.1f} gola'))
    for s_, nazwa in (('h', h), ('a', a)):
        if x[f'{s_}_n'] >= 4 and x[f'{s_}_ga5'] == x[f'{s_}_ga5']:
            if x[f'{s_}_ga5'] >= 2.2: out.append(('over', f'{nazwa} traci średnio {x[f"{s_}_ga5"]:.1f} gola na mecz'))
            elif x[f'{s_}_ga5'] <= 0.6: out.append(('under', f'{nazwa} prawie nie traci goli ({x[f"{s_}_ga5"]:.1f} na mecz)'))
    for s_, nazwa, k_ in (('h', h, 'braki_h'), ('a', a, 'braki_a')):      # wersja 109: brak ważnych zawodników (⭐ w FotMob)
        w_ = [q.get('nazwa') for q in (T.get(k_) or []) if q.get('wazny')]
        if len(w_) >= 2: out.append(('a' if s_ == 'h' else 'h', f'{nazwa} bez {len(w_)} ważnych zawodników ({", ".join(w_[:3])})'))
    if min(x['h_n'], x['a_n']) >= 4 and all(v == v for v in (x['h_gf5'], x['h_ga5'], x['a_gf5'], x['a_ga5'])):
        gh = x['h_gf5'] + x['h_ga5']; ga_ = x['a_gf5'] + x['a_ga5']
        if gh <= 2.0 and ga_ <= 2.0: out.append(('under', f'mało goli w ostatnich meczach obu drużyn ({h} {gh:.1f}, {a} {ga_:.1f} na mecz)'))
        elif gh >= 3.2 and ga_ >= 3.2: out.append(('over', f'dużo goli w ostatnich meczach obu drużyn ({h} {gh:.1f}, {a} {ga_:.1f} na mecz)'))
    pg = szansa_gole(T, h, a)
    if pg is not None and pg >= 0.6: out.append(('over', f'forma i mecze tych drużyn: powyżej 2,5 gola w ok. {round(pg * 100)}% podobnych meczów'))
    elif pg is not None and pg <= 0.42: out.append(('under', f'forma i mecze tych drużyn: poniżej 2,5 gola w ok. {round((1 - pg) * 100)}% podobnych meczów'))
    kier = {'1': 'h', '1X': 'h', '2': 'a', 'X2': 'a', 'Over 2.5': 'over', 'Over 1.5': 'over', 'BTTS Tak': 'over',
            'Under 2.5': 'under', 'Under 3.5': 'under', 'BTTS Nie': 'under'}.get(typ)
    return [z for k, z in out if typ is None or k == kier][:3]


def przeczy_golom(T, h, a, typ):
    """Sygnały z boiska przeciw typowi na gole: model goli (forma, tabela, H2H) albo średnia goli z H2H."""
    pg = szansa_gole(T, h, a)
    if pg is not None:
        if typ in ('Over 2.5', 'BTTS Tak') and pg < 0.45: return True
        if typ in ('Under 2.5', 'BTTS Nie') and pg > 0.55: return True
    x = cechy(T, h, a)
    if x['h2h_n'] < 4 or x['h2h_g'] != x['h2h_g']: return False
    if typ in ('Under 2.5', 'BTTS Nie') and x['h2h_g'] >= 3.4: return True
    if typ in ('Over 2.5', 'BTTS Tak') and x['h2h_g'] <= 1.6: return True
    return False


def potwierdza(T, h, a, typ):
    """Czy analiza boiska jest po tej samej stronie co typ. None = brak danych (wtedy nie blokujemy typu)."""
    p = szanse(T, h, a)
    if not p: return None
    s = {'1': p['1'], 'X': p['X'], '2': p['2'], '1X': p['1'] + p['X'], 'X2': p['2'] + p['X'], '12': p['1'] + p['2']}
    if typ in ('1', '2'): return p[typ] == max(p.values())
    if typ == '1X': return p['1'] >= p['2']
    if typ == 'X2': return p['2'] >= p['1']
    if typ == 'X': return p['X'] >= 0.30
    return None          # gole / obie strzelą – model boiska liczy tylko wynik meczu
