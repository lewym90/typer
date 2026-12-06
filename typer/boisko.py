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


def _gole_meczu(m):
    g = _gole(m.get('wynik'))
    if not g: return None
    return (g[0], g[1]) if m.get('dom') else (g[1], g[0])       # (nasze, ich)


def analiza(T, h, a):
    """Wersja 110: wszystkie spostrzeżenia z boiska jako (kierunki, zdanie). Kierunki: 'h'/'a' – za drużyną, 'x' – za remisem,
    'nx' – przeciw remisowi, 'over'/'under' – gole 2,5, 'o15' / 'u35' – gole 1,5 / 3,5, 'btts' / 'nobtts' – obie strzelą."""
    T = T or {}; out = []
    x = cechy(T, h, a)
    rem = {}
    for nazwa, s_, L in ((h, 'h', T.get('forma_h')), (a, 'a', T.get('forma_a'))):
        inny = 'a' if s_ == 'h' else 'h'
        L = [m for m in (L or [])[-5:] if m.get('w')]
        n = len(L)
        if n < 4: continue
        wy = sum(1 for m in L if str(m['w']).upper().startswith('W')); pr = sum(1 for m in L if str(m['w']).upper().startswith('L'))
        re_ = n - wy - pr; rem[s_] = re_
        if wy >= 4: out.append(({s_}, f'{nazwa}: {wy} wygrane w {n} ostatnich meczach'))
        elif pr >= 3: out.append(({inny}, f'{nazwa}: {pr} porażki w {n} ostatnich meczach'))
        elif wy == 0: out.append(({inny}, f'{nazwa}: bez wygranej w {n} ostatnich meczach'))
        if pr == 0 and wy < 4: out.append(({s_}, f'{nazwa}: bez porażki w {n} ostatnich meczach'))
        if re_ >= 3: out.append(({'x', inny}, f'{nazwa}: {re_} remisy w {n} ostatnich meczach'))
        # u siebie / na wyjeździe
        dm = [m for m in L if bool(m.get('dom')) == (s_ == 'h')]
        if len(dm) >= 3:
            w2 = sum(1 for m in dm if str(m['w']).upper().startswith('W')); l2 = sum(1 for m in dm if str(m['w']).upper().startswith('L'))
            gdzie = 'u siebie' if s_ == 'h' else 'na wyjeździe'
            if w2 == len(dm): out.append(({s_}, f'{nazwa} {gdzie}: {w2} wygrane w {len(dm)} ostatnich takich meczach'))
            elif w2 == 0 and l2 >= 2: out.append(({inny}, f'{nazwa} {gdzie}: bez wygranej w {len(dm)} ostatnich takich meczach'))
        G = [g for g in (_gole_meczu(m) for m in L) if g]
        if len(G) >= 4:
            o25 = sum(1 for g in G if sum(g) >= 3); o15 = sum(1 for g in G if sum(g) >= 2); u35 = sum(1 for g in G if sum(g) <= 3)
            bt = sum(1 for g in G if g[0] > 0 and g[1] > 0); zero = sum(1 for g in G if g[0] == 0); czyste = sum(1 for g in G if g[1] == 0)
            k = len(G)
            if o25 >= k - 1 and o25 >= 4: out.append(({'over', 'o15'}, f'{nazwa}: w {o25} z {k} ostatnich meczów padły min. 3 gole'))
            elif o25 <= 1: out.append(({'under', 'u35'}, f'{nazwa}: w {k - o25} z {k} ostatnich meczów padły maks. 2 gole'))
            if o15 == k and o25 < k - 1: out.append(({'o15'}, f'{nazwa}: w każdym z {k} ostatnich meczów padły min. 2 gole'))
            if u35 == k and o25 > 1: out.append(({'u35'}, f'{nazwa}: w każdym z {k} ostatnich meczów padły maks. 3 gole'))
            if bt >= k - 1 and bt >= 4: out.append(({'btts', 'over'}, f'{nazwa}: w {bt} z {k} ostatnich meczów strzelały obie drużyny'))
            if zero >= 3: out.append(({'nobtts', 'under', inny}, f'{nazwa}: bez gola w {zero} z {k} ostatnich meczów'))
            if czyste >= 3: out.append(({'nobtts', 'under', s_}, f'{nazwa}: bez straconego gola w {czyste} z {k} ostatnich meczów'))
    if rem.get('h') == 0 and rem.get('a') == 0: out.append(({'nx'}, 'obie drużyny bez remisu w 5 ostatnich meczach'))
    tb = T.get('tabela') or {}
    try:
        ph, pa, n = tb['h']['poz'], tb['a']['poz'], tb.get('druzyn')
        if abs(ph - pa) >= 5: out.append(({'h' if ph < pa else 'a'}, f'w tabeli: {h} {ph}. miejsce, {a} {pa}.' + (f' (na {n})' if n else '')))
    except Exception: pass
    for s_, nazwa in (('h', h), ('a', a)):        # sezon: remisy i gole na mecz z tabeli
        try:
            r = tb[s_]; w_, d_, l_ = [int(v) for v in str(r['bilans']).split('-')]; m_ = w_ + d_ + l_
            g = _gole(r.get('bramki'))
            if m_ >= 8 and d_ / m_ >= 0.4: out.append(({'x'}, f'{nazwa}: {d_} remisów w {m_} meczach sezonu'))
            if m_ >= 8 and d_ / m_ <= 0.12: out.append(({'nx'}, f'{nazwa}: tylko {d_} remis(y) w {m_} meczach sezonu'))
            if g and m_ >= 8:
                gpm = (g[0] + g[1]) / m_
                if gpm >= 3.2: out.append(({'over', 'o15'}, f'mecze {nazwa} w sezonie: średnio {gpm:.1f} gola'))
                elif gpm <= 2.0: out.append(({'under', 'u35'}, f'mecze {nazwa} w sezonie: średnio {gpm:.1f} gola'))
        except Exception: pass
    for s_, k_, nazwa, gdzie in (('h', 'h_dom', h, 'u siebie'), ('a', 'a_wyj', a, 'na wyjeździe')):     # tabela dom / wyjazd
        try:
            r = tb[k_]; w_, d_, l_ = [int(v) for v in str(r['bilans']).split('-')]; m_ = w_ + d_ + l_
            if m_ >= 4 and w_ / m_ >= 0.7: out.append(({s_}, f'{nazwa} {gdzie} w sezonie: {w_}-{d_}-{l_} (wygrane-remisy-porażki)'))
            elif m_ >= 4 and w_ / m_ <= 0.15: out.append(({'a' if s_ == 'h' else 'h'}, f'{nazwa} {gdzie} w sezonie: {w_}-{d_}-{l_} (wygrane-remisy-porażki)'))
        except Exception: pass
    try:                                           # xG z FotMob (oczekiwane gole), gdy liga je ma
        xh, xa = tb['xg_h'], tb['xg_a']
        if xh.get('xg') is not None and xa.get('xg') is not None and xh.get('mecze') and xa.get('mecze'):
            dh = (xh['xg'] - xh['xga']) / xh['mecze']; da = (xa['xg'] - xa['xga']) / xa['mecze']
            if dh - da >= 0.8: out.append(({'h'}, f'{h} stwarza wyraźnie więcej sytuacji niż {a} (xG na mecz {dh:+.1f} vs {da:+.1f})'))
            elif da - dh >= 0.8: out.append(({'a'}, f'{a} stwarza wyraźnie więcej sytuacji niż {h} (xG na mecz {da:+.1f} vs {dh:+.1f})'))
    except Exception: pass
    if x['h2h_n'] >= 3:
        nn = x['h2h_n']
        if x['h2h_w'] == 0: out.append(({'a'}, f'{h} nie wygrał z {a} w {nn} ostatnich meczach'))
        elif x['h2h_l'] == 0: out.append(({'h'}, f'{a} nie wygrał z {h} w {nn} ostatnich meczach'))
        elif x['h2h_w'] >= nn - 1: out.append(({'h'}, f'{h} wygrał {x["h2h_w"]} z {nn} ostatnich meczów z {a}'))
        elif x['h2h_l'] >= nn - 1: out.append(({'a'}, f'{a} wygrał {x["h2h_l"]} z {nn} ostatnich meczów z {h}'))
        if x['h2h_d'] >= 3: out.append(({'x'}, f'{x["h2h_d"]} remisy w {nn} ostatnich meczach tych drużyn'))
        elif x['h2h_d'] == 0 and nn >= 4: out.append(({'nx'}, f'żadnego remisu w {nn} ostatnich meczach tych drużyn'))
        if x['h2h_g'] == x['h2h_g'] and nn >= 4:
            if x['h2h_g'] >= 3.4: out.append(({'over', 'o15'}, f'w ich meczach średnio {x["h2h_g"]:.1f} gola'))
            elif x['h2h_g'] <= 1.6: out.append(({'under', 'u35'}, f'w ich meczach średnio tylko {x["h2h_g"]:.1f} gola'))
    for s_, nazwa, k_ in (('h', h, 'braki_h'), ('a', a, 'braki_a')):      # brak ważnych zawodników (⭐ w FotMob)
        w_ = [q.get('nazwa') for q in (T.get(k_) or []) if q.get('wazny')]
        if len(w_) >= 2: out.append(({'a' if s_ == 'h' else 'h'}, f'{nazwa} bez {len(w_)} ważnych zawodników ({", ".join(w_[:3])})'))
    for s_, nazwa in (('h', h), ('a', a)):        # zmęczenie
        o = T.get(f'odpoczynek_{s_}') or {}
        if (o.get('meczow_w_14_dniach') or 0) >= 4 and (o.get('dni_od_ostatniego') or 9) <= 3:
            out.append(({'a' if s_ == 'h' else 'h'}, f'{nazwa}: {o["meczow_w_14_dniach"]} mecze w 14 dni, ostatni {o["dni_od_ostatniego"]} dni temu'))
    pg = szansa_gole(T, h, a)
    if pg is not None and pg >= 0.6: out.append(({'over', 'o15'}, f'forma i mecze tych drużyn: powyżej 2,5 gola w ok. {round(pg * 100)}% podobnych meczów'))
    elif pg is not None and pg <= 0.42: out.append(({'under', 'u35'}, f'forma i mecze tych drużyn: poniżej 2,5 gola w ok. {round((1 - pg) * 100)}% podobnych meczów'))
    return out


KIER = {'1': ({'h'}, {'a', 'x'}), '2': ({'a'}, {'h', 'x'}), 'X': ({'x'}, {'nx'}), '1X': ({'h', 'x'}, {'a', 'nx'}), 'X2': ({'a', 'x'}, {'h', 'nx'}),
        '12': ({'nx'}, {'x'}), 'Over 2.5': ({'over'}, {'under'}), 'Under 2.5': ({'under'}, {'over'}), 'Over 1.5': ({'o15', 'over'}, {'under'}),
        'Under 3.5': ({'u35', 'under'}, {'over'}), 'BTTS Tak': ({'btts'}, {'nobtts'}), 'BTTS Nie': ({'nobtts'}, {'btts'})}


def za_przeciw(T, h, a, typ):
    """Zdania ZA i PRZECIW typowi (każde zdanie najwyżej raz)."""
    za_k, pr_k = KIER.get(typ, (set(), set()))
    A_ = analiza(T, h, a)
    za = list(dict.fromkeys(z for k, z in A_ if k & za_k))
    pr = list(dict.fromkeys(z for k, z in A_ if k & pr_k and z not in za))
    if typ in ('1X', 'X2'):        # przy „lub remis” remisy rywala nie są przeciw
        pass
    return za, pr


def powody(T, h, a, typ=None):
    if typ is None: return list(dict.fromkeys(z for k, z in analiza(T, h, a)))[:6]
    return za_przeciw(T, h, a, typ)[0][:4]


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
