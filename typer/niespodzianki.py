"""Wersja 72 – NIESPODZIANKI: wysokie kursy (4–15) na zwycięzcę / remis, gdy polski bukmacher wycenia outsidera
o min. 15% wyżej niż uczciwy kurs Pinnacle (najostrzejszy rynek świata).

Skąd ta reguła (archiwum Typera 2.10–3.12.2026: 62 dni, 908 tys. kursów Fortuny i Superbetu z wynikami, dopasowane do Pinnacle):
  kurs 4–15, przewaga ≥15%: 298 typów, weszło 70 (23%), średni kurs ok. 7, zysk +42% na kursie porannym
  (90% przedział ufności ok. +15…+66%), obie połowy okresu na plusie (+26% i +49%).
  Do meczu bukmacherzy obcinają te kursy średnio o 14% – na kursie tuż przed meczem zysk spada do ok. +19%. Grać od razu.
Sprawdzone i odrzucone (10 sezonów × 20 lig, 73 tys. meczów, uczenie 2015–2022, test 2022–2026): forma, zmęczenie faworyta,
końcówka sezonu, ruch kursu, model uczony na niespodziankach – w teście nie dawały zysku (patrz centrum/METODOLOGIA).
Przy samych kursach Pinnacle outsiderzy 8–15 tracą ok. 25%; zysk bierze się wyłącznie z błędów wyceny polskich firm.
"""
import os, json, gzip, glob, datetime as dt
import pandas as pd

OUT = os.path.join(os.path.dirname(__file__), '..', 'docs', 'data')
KAT_K = os.path.join(OUT, 'archiwum', 'kursy')
PLIK = os.path.join(OUT, 'typy_niespodzianki.csv')
# wersja 89: 3,2–5 zamiast 4–15. Odkrywca (62 dni, 408 tys. kursów): 3,2–5 przy ≥15% – weszło 41%, zysk +69%, obie połowy okresu na plus
# (+63% / +78%), dolna granica +37%; 8–15 – weszło 13%, pierwsza połowa na minusie, dolna granica −32%; 5–8 – pierwsza połowa −9%.
KURS_MIN, KURS_MAX, PRZEWAGA_MIN, PRZEWAGA_MAX = 3.2, 5.0, 0.15, 1.0
# wersja 106: kurs 5–8 wraca, ale tylko gdy mały model poprawki szansy (typer/model_kalibracja.py) potwierdza przewagę.
# Test tygodniowy (43 dni): 5–8 ≥15% – 69 typów, weszło 32%; z potwierdzeniem modelu – 55 typów, weszło 40%, zysk +151%,
# obie połowy na plus, dolna granica 90% +83%. W 3,2–5 model niczego nie odrzucał – zostaje bez zmian.
KURS_MAX_MODEL = 8.0


def model_ok(x, kurs=None):
    """Kurs 3,2–5: zawsze. Kurs 5–8: tylko gdy poprawiona szansa × kurs ≥ 1 (model potwierdza przewagę)."""
    try:
        k = float(kurs if kurs is not None else x.get('kurs') or 0)
        if KURS_MIN <= k <= KURS_MAX: return True
        if not (KURS_MAX < k <= KURS_MAX_MODEL) or str(x.get('zaklad')) not in ('1', '2'): return False
        import model_kalibracja as MK
        pm = MK.szansa(k, float(x['szansa']), str(x['zaklad']))
        return bool(pm and pm * k >= 1 and k * float(x['szansa']) - 1 >= PRZEWAGA_MIN)
    except Exception as e:
        _blad(f'model_ok: {e}'); return False
DOPASOWANIE_MIN = 1.8           # suma podobieństwa nazw (gospodarz + gość), jak w teście
ZAKAZANE = ('esport', 'cyber', 'futsal', 'e-football', 'efootball', '2x4 min', 'ebasketball', 'volta', 'virtual')
STAN = dict(ofert=0, pinnacle=0, dopasowane=0, typy=0, bledy=[])


def _blad(t): STAN['bledy'].append(str(t)[:160])


def _czas(s):
    try: return dt.datetime.strptime(str(s)[:16], '%Y-%m-%d %H:%M')
    except Exception: return None


def _laczone(m):
    """Rynki łączone z pliku oferty: '1 & o2.5', 'X & u3.5', 'BTTS Tak', 'BTTS Nie', 'BTTS & o2.5' → kurs."""
    out = {}
    if isinstance(m.get('k'), dict):                                   # Fortuna – klucze już w naszym zapisie
        for k, v in m['k'].items():
            if (' & ' in k and k[0] in '12XB') or k in ('BTTS Tak', 'BTTS Nie'): out[k] = v
        return out
    import kursy_pl as K
    for nazwa, sel in m.get('r') or []:                                # Superbet
        try:
            if nazwa.startswith('Mecz & liczba goli ('):
                for txt, linia, c in sel:
                    t = str(txt); ou = 'o' if 'powyżej' in t else 'u' if 'poniżej' in t else None
                    if not ou: continue
                    kto = t.split(' & ')[0].strip()
                    st = 'X' if kto.lower() == 'remis' else '1' if K.podobne_w(kto, m['h']) >= 0.8 else '2' if K.podobne_w(kto, m['a']) >= 0.8 else None
                    if st: out[f'{st} & {ou}{float(linia):g}'] = c
            elif nazwa == 'Obie drużyny strzelą':
                for txt, _, c in sel: out['BTTS Tak' if txt == 'tak' else 'BTTS Nie'] = c
            elif nazwa == 'Obie drużyny strzelą gola & powyżej 2.5 gola':
                for txt, _, c in sel:
                    if txt == 'tak': out['BTTS & o2.5'] = c
        except Exception: continue
    return out


def _macierz(ml, tot):
    """Rozkład dokładnych wyników (Poisson z poprawką Dixona-Colesa) dopasowany do Pinnacle: 1, 2 i powyżej 2.5 gola."""
    import numpy as np
    from scipy.optimize import minimize
    from scipy.stats import poisson
    G = np.arange(11); I, J = np.meshgrid(G, G, indexing='ij')
    def mac(lh, la, rho=-0.06):
        M = np.outer(poisson.pmf(G, lh), poisson.pmf(G, la))
        M[0, 0] *= 1 - lh * la * rho; M[0, 1] *= 1 + lh * rho; M[1, 0] *= 1 + la * rho; M[1, 1] *= 1 - rho
        return M / M.sum()
    inv = {z: 1 / ml[x] for z, x in (('1', 'home'), ('X', 'draw'), ('2', 'away'))}; S = sum(inv.values())
    cel = [inv['1'] / S, inv['2'] / S]
    if tot: cel.append((1 / tot['over']) / (1 / tot['over'] + 1 / tot['under']))
    def f(x):
        M = mac(*np.exp(x)); p = [M[I > J].sum(), M[I < J].sum()] + ([M[(I + J) > 2.5].sum()] if len(cel) == 3 else [])
        return sum((a - b) ** 2 for a, b in zip(p, cel))
    r = minimize(f, np.log([1.4, 1.1]), method='Nelder-Mead', options=dict(xatol=1e-4, fatol=1e-9))
    return mac(*np.exp(r.x)), I, J


def _p_laczony(M, I, J, ry):
    import re
    if ry == 'BTTS Tak': return float(M[(I > 0) & (J > 0)].sum())
    if ry == 'BTTS Nie': return float(1 - M[(I > 0) & (J > 0)].sum())
    m = re.match(r'^(1|X|2|BTTS) & ([ou])(\d+\.5)$', ry)
    if not m: return None
    w = {'1': I > J, 'X': I == J, '2': I < J, 'BTTS': (I > 0) & (J > 0)}[m.group(1)]
    L = float(m.group(3)); g = (I + J) > L if m.group(2) == 'o' else (I + J) < L
    return float(M[w & g].sum())


def trafiony(zaklad, hg, ag):
    """Czy zakład wszedł przy wyniku hg:ag (90 min; koszykówka – z dogrywką)."""
    import re
    m = re.match(r'^H([12]) ([+-][\d.]+)$', zaklad)
    if m: L = float(m.group(2)); return (hg + L > ag) if m.group(1) == '1' else (ag + L > hg)
    if zaklad in ('1', 'X', '2'): return (hg > ag) if zaklad == '1' else (hg < ag) if zaklad == '2' else (hg == ag)
    if zaklad == 'BTTS Tak': return hg > 0 and ag > 0
    if zaklad == 'BTTS Nie': return not (hg > 0 and ag > 0)
    m = re.match(r'^(1|X|2|BTTS) & ([ou])(\d+\.5)$', zaklad)
    if not m: return None
    w = {'1': hg > ag, 'X': hg == ag, '2': hg < ag, 'BTTS': hg > 0 and ag > 0}[m.group(1)]
    L = float(m.group(3)); return w and ((hg + ag) > L if m.group(2) == 'o' else (hg + ag) < L)


def _opis(z, h, a):
    if z in ('1', 'X', '2'): return {'1': f'wygra {h}', 'X': 'remis', '2': f'wygra {a}'}[z]
    if z == 'BTTS Tak': return 'obie drużyny strzelą'
    if z == 'BTTS Nie': return 'nie strzelą obie'
    s, g = z.split(' & ')
    kto = {'1': f'wygra {h}', 'X': 'remis', '2': f'wygra {a}', 'BTTS': 'obie strzelą'}[s]
    return f"{kto} i {'powyżej' if g[0] == 'o' else 'poniżej'} {g[1:].replace('.', ',')} gola"


# Rynki łączone (test 3.12, uczciwa cena z modelu dokładnych wyników dopasowanego do Pinnacle, kalibracja zgodna z wynikami):
#   „wynik & gole” kurs 4–8, przewaga ≥20%: 74 typy, weszło 28%, zysk +53% (obie połowy: +48% i +56%);
#   „obie strzelą” kurs 2,5–4, przewaga ≥20%: 49 typów, zysk +49% (+51% / +48%). Pozostałe przedziały – bez stałego zysku.
LACZONE = [(lambda z: ' & ' in z, 4.0, 8.0, 0.20), (lambda z: z in ('BTTS Tak', 'BTTS Nie'), 2.5, 4.0, 0.20)]


_MODEL = {}
def ocena_modelu(przew, kurs, p, buk, puchar, mlodziez, start_pl, strona):
    """Wersja 76: szansa (0–1), że przewaga utrzyma się do zamknięcia Pinnacle (model LightGBM, typer/model_niespodzianki.txt).
    Test na późniejszych dniach (uczenie na 55% pierwszych dni): AUC 0,73; kurs 4–15, przewaga ≥10% i ocena ≥0,6:
    137 typów, weszło 27%, zysk +50% (sama reguła ≥15%: 109 typów, +48%) – więcej typów przy tej samej jakości."""
    try:
        if 'b' not in _MODEL:
            import lightgbm as lgb
            _MODEL['b'] = lgb.Booster(model_file=os.path.join(os.path.dirname(__file__), 'model_niespodzianki.txt'))
        import numpy as np
        t = pd.Timestamp(start_pl)
        x = np.array([[przew, np.log(kurs), p, 1 if buk == 'superbet' else 0, int(puchar), int(mlodziez), t.hour, t.dayofweek,
                       {'1': 0, 'X': 1, '2': 2}[strona]]], dtype=float)
        return float(_MODEL['b'].predict(x)[0])
    except Exception as e:
        _blad(f'model: {e}'); return None


def oferta_pl(dzien=None):
    """Najnowsze kursy 1X2 Fortuny i Superbetu na dziś (pliki z serwera w archiwum/kursy). {(buk, h, a, start): {'1','X','2'}}."""
    dzien = dzien or pd.Timestamp.now(tz='Europe/Warsaw').strftime('%Y-%m-%d')
    out = {}
    for p in sorted(glob.glob(os.path.join(KAT_K, f'{dzien}_*.json.gz')), key=os.path.getmtime):
        if p.endswith('_zamk.json.gz'): continue
        try: d = json.load(gzip.open(p))
        except Exception as e: _blad(f'{os.path.basename(p)}: {e}'); continue
        buk = d.get('buk') or 'fortuna'
        for m in d.get('mecze') or []:
            if m.get('sp') != 'pilka': continue
            txt = f"{m.get('tur', '')} {m.get('h', '')} {m.get('a', '')}".lower()
            if any(z in txt for z in ZAKAZANE) or '(' in str(m.get('h', '')) and ')' in str(m.get('h', '')) and 'esport' in txt: continue
            k = None
            if isinstance(m.get('k'), dict): k = {z: m['k'].get(z) for z in ('1', 'X', '2')}
            elif m.get('r'):
                for nazwa, sel in m['r']:
                    if nazwa == 'Mecz': k = {s[0]: s[2] for s in sel if s[0] in ('1', 'X', '2')}; break
            if not k or not all(k.get(z) for z in ('1', 'X', '2')): continue
            out[(buk, m['h'], m['a'], m['t'])] = dict(k, tur=m.get('tur'), czas=m.get('czas'), laczone=_laczone(m),
                                                      eid=m.get('id') if buk == 'superbet' else None, czas_laczone=m.get('czas'))
    # STS, Betclic (i świeża Fortuna) z serwera – tylko mecze z listy Typera (kursy_vps.json), godziny listy są polskie
    try:
        kv = json.load(open(os.path.join(OUT, 'kursy_vps.json'))); lv = json.load(open(os.path.join(OUT, 'lista_vps.json')))
        lista = {m[1]: m for m in lv.get('mecze') or [] if m and m[0] == 'pilka'}
        for mid, bk in (kv.get('mecze') or {}).items():
            m = lista.get(mid)
            if not m: continue
            st = pd.Timestamp(m[4]).tz_localize('Europe/Warsaw').tz_convert('UTC').strftime('%Y-%m-%d %H:%M')
            for buk, v in (bk or {}).items():
                k = (v or {}).get('kursy') or {}
                if all(k.get(z) for z in ('1', 'X', '2')):
                    out[(buk, m[2], m[3], st)] = {'1': k['1'], 'X': k['X'], '2': k['2'], 'tur': '', 'czas': kv.get('czas')}
                    STAN['serwer'] = STAN.get('serwer', 0) + 1
    except Exception as e: _blad(f'kursy_vps: {e}')
    STAN['ofert'] = len(out)
    return out


def oferta_superbet_na_zywo(oferta):
    """Świeże kursy 1X2 z oferty Superbetu pobranej w tym uruchomieniu (kursy_pl.oferta_superbet) – nadpisują poranne pliki."""
    import kursy_pl as K
    out = {}
    for e in oferta or []:
        if str(e.get('sportId')) != '5': continue
        nazwa = str(e.get('matchName') or '')
        if '·' not in nazwa: continue
        h, a = [x.strip() for x in nazwa.split('·', 1)]
        txt = f"{nazwa} {e.get('tournamentName', '')}".lower()
        if any(z in txt for z in ZAKAZANE): continue
        t = K._czas_sb(e)
        if not t: continue
        k = {}
        for o in e.get('odds') or []:
            n = str(o.get('name') or o.get('code') or '').upper(); c = K._cena(o)
            if n in ('1', 'X', '2') and c: k.setdefault(n, c)
        if len(k) == 3:
            out[('superbet', h, a, t.strftime('%Y-%m-%d %H:%M'))] = dict(k, tur=e.get('tournamentName') or '', czas=dt.datetime.utcnow().strftime('%Y-%m-%d %H:%M'),
                                                                     eid=e.get('eventId'))
    STAN['superbet_na_zywo'] = len(out)
    return out


def zapisz_ruch_pinnacle(pin):
    """Wersja 78: kursy 1X2 Pinnacle przy każdym liczeniu (co ~30 min) → archiwum/pinnacle_ruch/<dzień>.json.gz.
    Materiał do metody „ruch Pinnacle w ciągu dnia” (polski kurs nie nadąża za ostrym rynkiem) – po kilku tygodniach test."""
    try:
        kat = os.path.join(OUT, 'archiwum', 'pinnacle_ruch'); os.makedirs(kat, exist_ok=True)
        teraz = pd.Timestamp.now(tz='UTC'); f = os.path.join(kat, teraz.strftime('%Y-%m-%d') + '.json.gz')
        try: d = json.load(gzip.open(f))
        except Exception: d = {}
        hm = teraz.strftime('%H:%M')
        for h, a, t, r in pin:
            ml = r.get('ml|0') or {}
            if not all(ml.get(z) for z in ('home', 'draw', 'away')): continue
            tt = pd.Timestamp(t)
            if tt.tzinfo is None: tt = tt.tz_localize('UTC')
            if not (teraz <= tt <= teraz + pd.Timedelta(hours=36)): continue
            kl = f"{h} – {a} @ {tt.strftime('%Y-%m-%d %H:%M')}"
            rek = [hm, ml['home'], ml['draw'], ml['away']]
            if not d.get(kl) or d[kl][-1][1:] != rek[1:]: d.setdefault(kl, []).append(rek)
        json.dump(d, gzip.open(f, 'wt'), separators=(',', ':'))
        STAN['ruch_pinnacle'] = len(d)
    except Exception as e: _blad(f'ruch pinnacle: {e}')


KURSY_FIRM = {}      # (mecz Pinnacle, wynik) → {bukmacher: przewaga} – do sprawdzenia, czy druga firma nie przeczy


def licz(teraz=None, oferta_sb=None):
    """Lista niespodzianek na dziś (od teraz do końca doby) – dopasowanie do bieżącej oferty Pinnacle.
    Test 3.12: im świeższy kurs Pinnacle, tym lepiej (kurs PL rano vs zamknięcie Pinnacle: 4–15, ≥20% → +56% na 312 typach)."""
    import pinnacle, kursy_pl as K
    teraz = teraz or pd.Timestamp.now(tz='UTC').tz_localize(None).to_pydatetime()     # godziny w plikach ofert są w UTC
    pl = oferta_pl(pd.Timestamp.now(tz='Europe/Warsaw').strftime('%Y-%m-%d'))
    if oferta_sb:                                   # świeży Superbet zastępuje poranny odczyt tego samego meczu
        nowe = oferta_superbet_na_zywo(oferta_sb)
        stare_sb = {(k[3], k[1].lower(), k[2].lower()): k for k in pl if k[0] == 'superbet'}
        for k, v in nowe.items():
            st = stare_sb.get((k[3], k[1].lower(), k[2].lower()))
            if st:
                stary = pl.pop(st, None) or {}
                if stary.get('laczone'): v = dict(v, laczone=stary['laczone'], czas_laczone=stary.get('czas_laczone'))
            pl[k] = v
    pin = pinnacle.oferta('pilka'); STAN['pinnacle'] = len(pin)
    zapisz_ruch_pinnacle(pin)
    # kubełki po godzinie startu (wszystko w UTC)
    wawa = lambda t: pd.Timestamp(t).tz_convert('UTC').tz_localize(None).to_pydatetime() if pd.Timestamp(t).tzinfo else t
    kub = {}
    for h, a, t, r in pin:
        ml = r.get('ml|0') or {}
        if not all(ml.get(z) for z in ('home', 'draw', 'away')): continue
        tw = wawa(t); kub.setdefault(tw.strftime('%Y-%m-%d %H'), []).append((h, a, tw, dict(ml, _tot=r.get('tot|0|2.5'))))
    typy = []
    for (buk, h, a, start), k in pl.items():
        t = _czas(start)
        if not t or t < teraz + dt.timedelta(minutes=10): continue
        if t > teraz + dt.timedelta(hours=30): continue      # wersja 106b: tylko mecze na najbliższą dobę – test był na kursach z dnia meczu (wpadło Saint Pryve – Orleans za 13 dni)
        naj = None
        for dh in (-3, -2, -1, 0, 1):
            for ph, pa, pt, ml in kub.get((t + dt.timedelta(hours=dh)).strftime('%Y-%m-%d %H'), []):
                rozn = (t - pt).total_seconds() / 60
                if not (-30 <= rozn <= 170): continue
                s1 = K.podobne_w(h, ph)
                if s1 < 0.55: continue
                s = s1 + K.podobne_w(a, pa)
                if s >= DOPASOWANIE_MIN and (naj is None or s > naj[0]): naj = (s, ph, pa, ml)
        if not naj: continue
        STAN['dopasowane'] += 1
        ml = naj[3]; inv = {z: 1 / ml[x] for z, x in (('1', 'home'), ('X', 'draw'), ('2', 'away'))}; S = sum(inv.values())
        pkey = (naj[1], naj[2], start[:13])
        for z in ('1', 'X', '2'):
            try: KURSY_FIRM.setdefault((pkey, z), {})[buk] = float(k[z]) * (inv[z] / S) - 1
            except Exception: pass
        lacz = k.get('laczone') or {}
        if lacz:
            try:
                tot = ml.get('_tot') if (ml.get('_tot') or {}).get('over') and (ml.get('_tot') or {}).get('under') else None
                if tot:                                     # bez linii goli Pinnacle nie liczymy rynków łączonych
                    M, I, J = _macierz(ml, tot); STAN['laczone_sprawdzone'] = STAN.get('laczone_sprawdzone', 0) + 1
                    for z, c in lacz.items():
                        reg = next((r for r in LACZONE if r[0](z)), None)
                        if not reg: continue
                        p = _p_laczony(M, I, J, z); kurs = float(c)
                        if not p: continue
                        przew = kurs * p - 1
                        if reg[1] <= kurs <= reg[2] and reg[3] <= przew < 1.5:
                            typy.append(dict(mecz=f'{h} – {a}', gospodarz=h, gosc=a, start_utc=start,
                                             start=pd.Timestamp(start).tz_localize('UTC').tz_convert('Europe/Warsaw').strftime('%Y-%m-%d %H:%M'),
                                             rozgrywki=str(k.get('tur') or ''), zaklad=z, opis=_opis(z, h, a), buk=buk, kurs=kurs,
                                             szansa=round(p, 4), kurs_uczciwy=round(1 / p, 2), przewaga=round(przew, 3),
                                             pinnacle=f'{naj[1]} – {naj[2]}', dopasowanie=round(naj[0], 2), kurs_odczyt=k.get('czas_laczone') or k.get('czas'), rynek='łączony', eid=k.get('eid')))
            except Exception as e: _blad(f'łączone {h}: {e}')
        tur = str(k.get('tur') or ''); start_pl = pd.Timestamp(start).tz_localize('UTC').tz_convert('Europe/Warsaw').strftime('%Y-%m-%d %H:%M')
        import re as _re
        puchar = bool(_re.search(r'puchar|cup|coppa|pokal|copa|coupe|taça|beker', tur + ' ' + h, _re.I))
        mlodz = bool(_re.search(r'U\d\d|II\b|\(K\)|Women|Kobiety| B$', f'{h} {a} {tur}'))
        for z in ('1', 'X', '2'):
            p = inv[z] / S; kurs = float(k[z]); przew = kurs * p - 1
            ocena = ocena_modelu(przew, kurs, p, buk, puchar, mlodz, start_pl, z) if KURS_MIN <= kurs <= KURS_MAX and 0.10 <= przew < PRZEWAGA_MAX else None
            w_pasie = (KURS_MIN <= kurs <= KURS_MAX and (przew >= PRZEWAGA_MIN or (przew >= 0.10 and (ocena or 0) >= 0.6))) or \
                      (KURS_MAX < kurs <= KURS_MAX_MODEL and przew >= PRZEWAGA_MIN and model_ok(dict(zaklad=z, szansa=p), kurs))
            if w_pasie and przew < PRZEWAGA_MAX:
                typy.append(dict(mecz=f'{h} – {a}', gospodarz=h, gosc=a, start_utc=start,
                                 start=pd.Timestamp(start).tz_localize('UTC').tz_convert('Europe/Warsaw').strftime('%Y-%m-%d %H:%M'), rozgrywki=str(k.get('tur') or ''),
                                 zaklad=z, opis={'1': f'wygra {h}', 'X': 'remis', '2': f'wygra {a}'}[z], buk=buk,
                                 kurs=kurs, szansa=round(p, 4), kurs_uczciwy=round(1 / p, 2), przewaga=round(przew, 3),
                                 pinnacle=f'{naj[1]} – {naj[2]}', dopasowanie=round(naj[0], 2), kurs_odczyt=k.get('czas'),
                                 ocena=round(ocena, 3) if ocena is not None else None, eid=k.get('eid'), _pkey=pkey))
    # wersja 82: druga polska firma „przeczy” – ma ten sam wynik wyceniony blisko Pinnacle lub niżej (przewaga < 5%).
    # Test na późniejszych dniach (uczenie na wcześniejszych): typy z „sprzeciwem” 1,3–5: 26 typów, weszło 19%, −41%;
    # 4–15: 23 typy, 13%, −30%. Bez nich: 1,3–5 +48% (było +34%), 4–15 +30% (było +21%) – wyższa trafność, więc je odrzucamy.
    # wersja 85: bez remisów i bez meczów młodzieżowych / kobiecych / rezerw – w archiwum przegrywały (remis −25%, młodzież −14%);
    # po ich odrzuceniu: uczenie +34% (było +18%), test +53% (było +41%), trafność wyższa o 2–3 pkt w obu okresach.
    import re as _re
    # wersja 104: rezerwy „… B” sprawdzane przy każdej drużynie osobno (wcześniej ' B$' łapało tylko koniec całego napisu – przeszło „Eupen B”)
    typy = [x for x in typy if x['zaklad'] != 'X' and
            not _re.search(r'U\d\d|II\b|\(K\)|Women|Kobiety|Reserves|Rezerwy', f"{x['gospodarz']} {x['gosc']} {x.get('rozgrywki', '')}") and
            not any(_re.search(r'\s(B|II|2)$', str(n).strip()) for n in (x['gospodarz'], x['gosc']))]
    przed = len(typy)
    typy = [x for x in typy if x['zaklad'] not in ('1', 'X', '2') or
            not any(b2 != x['buk'] and b2 in ('fortuna', 'superbet') and e2 < 0.05 for b2, e2 in KURSY_FIRM.get((x.get('_pkey'), x['zaklad']), {}).items())]
    STAN['sprzeciw_drugiej_firmy'] = przed - len(typy)
    for x in typy: x.pop('_pkey', None)
    # wersja 104: łączone wracają, ale tylko z Superbetu (każdy sprawdzany na żywo w ofercie meczu – błąd Gagry był z pliku Fortuny)
    typy = [x for x in typy if x.get('rynek') != 'łączony' or x['buk'] == 'superbet']
    # jeden typ na mecz (najwyższa przewaga), najlepszy bukmacher
    najl = {}
    for x in sorted(typy, key=lambda x: -x['przewaga']):
        kl = (x['start'], round(x['szansa'], 2), x['zaklad'])
        if kl not in najl and not any(v['start'] == x['start'] and K.podobne_w(x['gospodarz'], v['gospodarz']) >= 0.8 for v in najl.values()):
            najl[kl] = x
    wynik = sorted(najl.values(), key=lambda x: x['start'])
    wynik = sprawdz_na_zywo(wynik)
    try: wynik = ceny_z_serwera(wynik)
    except Exception as e: _blad(f'ceny z serwera: {e}')
    for x in wynik:                       # godzina odczytu kursu po polsku (pliki i odczyty są w UTC)
        try: x['odczyt_pl'] = pd.Timestamp(str(x.get('kurs_odczyt'))[:16]).tz_localize('UTC').tz_convert('Europe/Warsaw').strftime('%H:%M')
        except Exception: x['odczyt_pl'] = None
    STAN['typy'] = len(wynik)
    return wynik


def _klucz_vps(x):
    import hashlib
    return 'n_' + hashlib.md5(f"{x['gospodarz']}|{x['gosc']}|{str(x['start'])[:16]}".encode()).hexdigest()[:12]


def ceny_z_serwera(typy):
    """Wersja 104: kursy Fortuny, STS i Betclic z serwera (kursy_vps.json, klucz n_<md5> – lista z kursy_pl.nasze_mecze).
    Przy każdym typie: ceny_pl {firma: kurs}, min_kurs („graj od” = uczciwy × 1,10) i świeży kurs Fortuny (≤ 45 min) –
    typ Fortuny poniżej progu wypada (wcześniej Fortuny nie dało się sprawdzić przed publikacją)."""
    try:
        kv = json.load(open(os.path.join(OUT, 'kursy_vps.json')))
        swiezy = (pd.Timestamp.now(tz='UTC') - pd.Timestamp(kv.get('czas', '').replace(' UTC', '')).tz_localize('UTC')) <= pd.Timedelta(minutes=45)
        M = kv.get('mecze') or {}
    except Exception: M, swiezy = {}, False
    out = []
    for x in typy:
        x = dict(x, min_kurs=round(x['kurs_uczciwy'] * 1.10, 2))
        e = M.get(_klucz_vps(x)) or {}
        ceny = {b: (v.get('kursy') or {}).get(x['zaklad']) for b, v in e.items() if isinstance(v, dict)}
        ceny = {b: float(k) for b, k in ceny.items() if isinstance(k, (int, float)) and k > 1.01}
        if ceny: x['ceny_pl'] = ceny
        if x['buk'] == 'fortuna' and swiezy and ceny.get('fortuna'):
            przew = ceny['fortuna'] * x['szansa'] - 1
            if przew < _prog(x): STAN['fortuna_odrzucone_serwer'] = STAN.get('fortuna_odrzucone_serwer', 0) + 1; continue
            x.update(kurs=ceny['fortuna'], przewaga=round(przew, 3), kurs_odczyt=kv['czas'][:16], sprawdzony=True)
        out.append(x)
    return out


def sprawdz_na_zywo(typy):
    """Wersja 77: każdy typ Superbetu sprawdzany na żywo w ofercie meczu tuż przed publikacją (kurs + przewaga liczone od nowa).
    Typ bez aktualnego kursu albo z przewagą poniżej progu wypada. Fortuny nie da się sprawdzić z GitHuba – zostaje z godziną odczytu."""
    import kursy_pl as K
    ses, out = None, []
    for x in typy:
        if x.get('buk') != 'superbet':
            out.append(x); continue
        try:
            ses = ses or K._sesja()
            odds = K.rynki_meczu(ses, x.get('eid')) if x.get('eid') else []
        except Exception as e: _blad(f"na żywo {x['mecz']}: {e}"); odds = []
        akt = _kurs_superbet(x, odds)
        if not akt:
            STAN['odrzucone_na_zywo'] = STAN.get('odrzucone_na_zywo', 0) + 1; continue
        przew = akt * x['szansa'] - 1
        prog = _prog(x)
        if przew < prog:
            STAN['odrzucone_na_zywo'] = STAN.get('odrzucone_na_zywo', 0) + 1; continue
        out.append(dict(x, kurs=float(akt), przewaga=round(przew, 3), kurs_odczyt=dt.datetime.utcnow().strftime('%Y-%m-%d %H:%M'), sprawdzony=True))
    return out


def _prog(x):
    """Minimalna przewaga dla typu (jak przy wyborze)."""
    if str(x.get('rynek')) == 'kosz_handicap': return KOSZ_PRZEWAGA
    if str(x.get('rynek')) == 'łączony': return 0.20
    try: oc = float(x.get('ocena') or 0)
    except Exception: oc = 0
    return 0.10 if oc >= 0.6 else PRZEWAGA_MIN


def _kurs_superbet(x, odds):
    """Aktualny kurs zakładu x w liście rynków meczu Superbetu (rynki_meczu)."""
    import kursy_pl as K
    akt = None
    if True:
        for o in odds:
            c = K._cena(o); rn = str(o.get('marketName') or ''); nz = str(o.get('name') or '').strip()
            if not c: continue
            z = x['zaklad']
            if z.startswith('H') and rn == 'Handicap (z dogrywką)':
                kto = x['gospodarz'] if z[1] == '1' else x['gosc']; lin = float(z.split(' ')[1])
                if nz in (f'{kto} ({lin:g})', f'{kto} ({lin:+g})'): akt = c
            if z in ('1', 'X', '2') and rn == 'Mecz' and nz.upper() == z: akt = c
            elif z in ('BTTS Tak', 'BTTS Nie') and rn == 'Obie drużyny strzelą' and nz.lower() == ('tak' if z == 'BTTS Tak' else 'nie'): akt = c
            elif z == 'BTTS & o2.5' and rn == 'Obie drużyny strzelą gola & powyżej 2.5 gola' and nz.lower() == 'tak': akt = c
            elif ' & ' in z and z[0] in '12X' and rn == f"Mecz & liczba goli ({z.split(' & ')[1][1:]})":
                kto, ou = nz.split(' & ')[0].strip(), ('powyżej' if z.split(' & ')[1][0] == 'o' else 'poniżej')
                st = 'X' if kto.lower() == 'remis' else '1' if K.podobne_w(kto, x['gospodarz']) >= 0.8 else '2' if K.podobne_w(kto, x['gosc']) >= 0.8 else None
                if st == z[0] and ou in nz: akt = c
            if akt: break
    return akt


def dzisiejsze_wczesniejsze(aktualne):
    """Wersja 79: typy z dziennika na dziś, których mecz jeszcze się nie zaczął, a nie ma ich już na liście aktualnych
    (bukmacher obniżył kurs). Nie znikają bez słowa – pokazujemy aktualny kurs i czy nadal warto (kurs ≥ „graj od”)."""
    import kursy_pl as K
    try: d = pd.read_csv(PLIK, dtype=str)
    except Exception: return []
    teraz = pd.Timestamp.now(tz='Europe/Warsaw').tz_localize(None)
    akt_kl = {(x['mecz'], x['zaklad']) for x in aktualne}
    pl = None; ses = None; out = []
    for _, r in d.iterrows():
        try: st = pd.Timestamp(r['start'])
        except Exception: continue
        if st <= teraz or st > teraz + pd.Timedelta(hours=30) or (r['mecz'], r['zaklad']) in akt_kl: continue
        x = {k: (None if pd.isna(v) else v) for k, v in r.items()}
        for c in ('kurs', 'szansa', 'kurs_uczciwy', 'przewaga'): x[c] = float(x[c]) if x.get(c) else None
        if not x['szansa']: continue
        teraz_k = None
        if x.get('buk') == 'superbet' and x.get('eid'):
            try:
                ses = ses or K._sesja(); teraz_k = _kurs_superbet(x, K.rynki_meczu(ses, str(x['eid']).split('.')[0]))
            except Exception: teraz_k = None
        else:
            if pl is None: pl = oferta_pl()
            for (b, h, a, s_utc), k in pl.items():
                if b == x.get('buk') and h == x.get('gospodarz') and a == x.get('gosc') and s_utc == x.get('start_utc'):
                    teraz_k = k.get(x['zaklad']) or (k.get('laczone') or {}).get(x['zaklad'])
                    # wersja 91: „aktualny” kurs tylko ze świeżego odczytu (≤ 45 min) – inaczej nie mówimy „nadal warto”
                    try:
                        if pd.Timestamp.now(tz='UTC').tz_localize(None) - pd.Timestamp(str(k.get('czas'))[:16]) > pd.Timedelta(minutes=45): teraz_k = None
                    except Exception: teraz_k = None
                    break
        graj_od = round((1 + _prog(x)) / x['szansa'], 2)
        x.update(kurs_zapisany=x['kurs'], kurs_teraz=float(teraz_k) if teraz_k else None, graj_od=graj_od,
                 nadal_warto=bool(teraz_k and float(teraz_k) >= graj_od))
        out.append(x)
    return sorted(out, key=lambda x: x['start'])


# ---------------------------------------------------------------- 🏀 koszykówka – handicap (wersja 78)
# Test 3.12 (archiwum 62 dni, 3698 meczów dopasowanych do Pinnacle, ta sama linia handicapu, z dogrywką):
#   przewaga ≥12%: 69 typów, weszło 55%, zysk +22% (obie połowy okresu: +24% i +20%); ≥8%: 118 typów, +10%.
#   Sumy punktów – bez zysku. Mało danych → osobna sekcja, własny dziennik (rynek='kosz_handicap').
KOSZ_PRZEWAGA = 0.12


def _kosz_handicapy(m):
    """{('1'|'2', linia_dla_tej_strony): kurs} z pliku oferty (Fortuna albo Superbet)."""
    import re, kursy_pl as K
    out = {}
    for nazwa, sel in m.get('r') or []:
        if nazwa == 'Mecz: handicap punktowy (z dogrywką)':                       # Fortuna: '1 (-11.5)'
            for x in sel:
                mm = re.match(r'^([12]) \(([+-]?[\d.]+)\)$', str(x[0]).strip())
                if mm: out[(mm.group(1), float(mm.group(2)))] = float(x[-1])
        elif nazwa == 'Handicap (z dogrywką)':                                    # Superbet: 'Goyang Orions (-5.5)'
            for x in sel:
                mm = re.match(r'^(.*) \(([+-]?[\d.]+)\)$', str(x[0]).strip())
                if not mm: continue
                kto = mm.group(1).strip()
                st = '1' if K.podobne_w(kto, m['h']) >= 0.8 else '2' if K.podobne_w(kto, m['a']) >= 0.8 else None
                if st: out[(st, float(mm.group(2)))] = float(x[-1])
    return out


def licz_kosz(teraz=None):
    import pinnacle, kursy_pl as K
    teraz = teraz or pd.Timestamp.now(tz='UTC').tz_localize(None).to_pydatetime()
    dzien = pd.Timestamp.now(tz='Europe/Warsaw').strftime('%Y-%m-%d')
    pl = {}
    for p in sorted(glob.glob(os.path.join(KAT_K, f'{dzien}_*.json.gz')), key=os.path.getmtime):
        if p.endswith('_zamk.json.gz'): continue
        try: d = json.load(gzip.open(p))
        except Exception: continue
        buk = d.get('buk') or 'fortuna'
        for m in d.get('mecze') or []:
            if m.get('sp') != 'koszykowka': continue
            hc = _kosz_handicapy(m)
            if hc: pl[(buk, m['h'], m['a'], m['t'])] = dict(hc=hc, eid=m.get('id') if buk == 'superbet' else None, czas=m.get('czas'), tur=m.get('tur'))
    pin = pinnacle.oferta('koszykowka')
    wawa = lambda t: pd.Timestamp(t).tz_convert('UTC').tz_localize(None).to_pydatetime() if pd.Timestamp(t).tzinfo else t
    kub = {}
    for h, a, t, r in pin:
        tw = wawa(t); kub.setdefault(tw.strftime('%Y-%m-%d %H'), []).append((h, a, tw, r))
    typy = []
    for (buk, h, a, start), v in pl.items():
        t = _czas(start)
        if not t or t < teraz + dt.timedelta(minutes=10): continue
        naj = None
        for dh in (-3, -2, -1, 0, 1):
            for ph, pa, pt, r in kub.get((t + dt.timedelta(hours=dh)).strftime('%Y-%m-%d %H'), []):
                if not (-30 <= (t - pt).total_seconds() / 60 <= 170): continue
                s1 = K.podobne_w(h, ph)
                if s1 < 0.55: continue
                sc = s1 + K.podobne_w(a, pa)
                if sc >= DOPASOWANIE_MIN and (naj is None or sc > naj[0]): naj = (sc, r)
        if not naj: continue
        for kk, rv in naj[1].items():
            c = kk.split('|')
            if c[0] != 'spr' or c[1] != '0' or 'home' not in rv or 'away' not in rv: continue
            L = float(c[2]); s2 = 1 / rv['home'] + 1 / rv['away']
            for st, lin, p in (('1', L, 1 / rv['home'] / s2), ('2', -L, 1 / rv['away'] / s2)):
                kurs = v['hc'].get((st, lin))
                if not kurs: continue
                przew = kurs * p - 1
                if KOSZ_PRZEWAGA <= przew < 0.5:
                    kto = h if st == '1' else a
                    typy.append(dict(mecz=f'{h} – {a}', gospodarz=h, gosc=a, start_utc=start,
                                     start=pd.Timestamp(start).tz_localize('UTC').tz_convert('Europe/Warsaw').strftime('%Y-%m-%d %H:%M'),
                                     rozgrywki=str(v.get('tur') or ''), zaklad=f'H{st} {lin:+g}', opis=f'{kto} ({lin:+g}) – handicap z dogrywką',
                                     buk=buk, kurs=kurs, szansa=round(p, 4), kurs_uczciwy=round(1 / p, 2), przewaga=round(przew, 3),
                                     rynek='kosz_handicap', kurs_odczyt=v.get('czas'), eid=v.get('eid')))
    najl = {}
    for x in sorted(typy, key=lambda x: -x['przewaga']):
        najl.setdefault((x['start'], x['gospodarz'][:8]), x)
    wynik = sorted(najl.values(), key=lambda x: x['start'])
    # Superbet – sprawdzenie kursu na żywo
    out, ses = [], None
    for x in wynik:
        if x['buk'] == 'superbet' and x.get('eid'):
            try:
                ses = ses or K._sesja(); odds = K.rynki_meczu(ses, x['eid'])
            except Exception: odds = []
            akt = None
            for o in odds:
                if str(o.get('marketName')) != 'Handicap (z dogrywką)': continue
                kto = x['gospodarz'] if x['zaklad'][1] == '1' else x['gosc']
                lin = float(x['zaklad'].split(' ')[1])
                if str(o.get('name', '')).strip() in (f'{kto} ({lin:g})', f'{kto} ({lin:+g})'): akt = K._cena(o)
            if not akt or akt * x['szansa'] - 1 < KOSZ_PRZEWAGA: STAN['kosz_odrzucone'] = STAN.get('kosz_odrzucone', 0) + 1; continue
            x = dict(x, kurs=float(akt), przewaga=round(akt * x['szansa'] - 1, 3), kurs_odczyt=dt.datetime.utcnow().strftime('%Y-%m-%d %H:%M'), sprawdzony=True)
        try: x['odczyt_pl'] = pd.Timestamp(str(x.get('kurs_odczyt'))[:16]).tz_localize('UTC').tz_convert('Europe/Warsaw').strftime('%H:%M')
        except Exception: x['odczyt_pl'] = None
        out.append(x)
    STAN['kosz'] = len(out)
    return out


def zapisz(typy):
    """Dziennik (pierwszy kurs typu zostaje – tak jak przy Value). Zwraca nowe typy (do powiadomienia)."""
    try: d = pd.read_csv(PLIK, dtype=str)
    except FileNotFoundError: d = pd.DataFrame()
    stare = set(zip(d.get('mecz', []), d.get('start', []), d.get('zaklad', []))) if len(d) else set()
    teraz = pd.Timestamp.now(tz='Europe/Warsaw').strftime('%Y-%m-%d %H:%M')
    nowe = [dict(x, data_zapisu=teraz) for x in typy if (x['mecz'], x['start'], x['zaklad']) not in stare]
    if nowe:
        pd.concat([d, pd.DataFrame(nowe)], ignore_index=True).to_csv(PLIK, index=False)
    return nowe


def _wynik_inne(mecz, start):
    """Wynik koszykówki z archiwum rozliczeń innych sportów (rozliczone_inne/<dzień>.csv.gz, z dogrywką)."""
    for dz in {start.strftime('%Y-%m-%d'), (start - pd.Timedelta(hours=6)).strftime('%Y-%m-%d'), (start + pd.Timedelta(hours=6)).strftime('%Y-%m-%d')}:
        f = os.path.join(OUT, 'archiwum', 'rozliczone_inne', f'{dz}.csv.gz')
        if not os.path.exists(f): continue
        try:
            d = pd.read_csv(f, usecols=['mecz', 'wynik'])
            w = d[d.mecz == mecz].wynik.dropna()
            if len(w):
                a, b = str(w.iloc[0]).split(':')[:2]; return int(a), int(b)
        except Exception: continue
    return None


def rozlicz():
    """Wyniki z darmowych źródeł programu (FotMob / Flashscore – archiwum.wynik_meczu)."""
    try: d = pd.read_csv(PLIK, dtype=str)
    except FileNotFoundError: return None
    if not len(d): return None
    import archiwum
    teraz = pd.Timestamp.now(tz='Europe/Warsaw').tz_localize(None)
    for c in ('wynik', 'trafiony', 'zysk'):
        if c not in d: d[c] = None
    zm = 0
    for i, r in d.iterrows():
        if isinstance(r.get('wynik'), str) and r['wynik']: continue
        st = pd.Timestamp(r['start'])
        if st > teraz - pd.Timedelta(hours=2.5) or st < teraz - pd.Timedelta(days=6): continue
        if str(r.get('rynek')) == 'kosz_handicap':
            w = _wynik_inne(r['mecz'], st)
        else:
            try: w = archiwum.wynik_meczu(r['gospodarz'], r['gosc'], st)
            except Exception as e: _blad(f"wynik {r['mecz']}: {e}"); w = None
        if not w or None in w[:2]: continue
        hg, ag = int(w[0]), int(w[1]); traf = trafiony(r['zaklad'], hg, ag)
        if traf is None: continue
        # wersja 104: tekst (pandas 3 – kolumny z dtype=str nie przyjmują liczb; wcześniej rozliczenie padało i typy wisiały jako „czeka”)
        d.loc[i, 'wynik'] = f'{hg}:{ag}'; d.loc[i, 'trafiony'] = str(int(traf))
        d.loc[i, 'zysk'] = str(round(float(r['kurs']) - 1, 3) if traf else -1.0); zm += 1
    if zm: d.to_csv(PLIK, index=False)
    return d


def podsumowanie():
    try: d = pd.read_csv(PLIK)
    except FileNotFoundError: return dict(n=0)
    r = d[d.trafiony.notna()] if 'trafiony' in d else d.iloc[:0]
    if not len(r): return dict(n=0, czeka=len(d))
    return dict(n=int(len(r)), weszlo=int(r.trafiony.sum()), roi=round(float(r.zysk.mean()), 4),
                wynik_10zl=round(float(r.zysk.sum()) * 10, 2), sredni_kurs=round(float(r.kurs.mean()), 2), czeka=int(d.trafiony.isna().sum()))


def uzasadnij(typy):
    """Wersja 104: do dziennika – dlaczego typ: przewaga i uczciwy kurs, ceny innych firm, a z analizy meczu (Mecze dnia):
    jedno zdanie Analityka, jego szansa dla tej strony, braki w kadrze i odpoczynek."""
    try: md = json.load(open(os.path.join(OUT, 'mecze_dnia.json'))).get('mecze') or []
    except Exception: md = []
    import kursy_pl as K
    out = []
    for x in typy:
        u = [f"kurs {x['kurs']:.2f} vs uczciwy {x['kurs_uczciwy']:.2f} (+{round(x['przewaga'] * 100)}%)"]
        if float(x.get('kurs') or 0) > KURS_MAX and str(x.get('zaklad')) in ('1', '2'):
            try:
                import model_kalibracja as MK
                pm = MK.szansa(float(x['kurs']), float(x['szansa']), str(x['zaklad']))
                if pm: u.append(f"model po poprawce: szansa {round(pm * 100)}% (rynek {round(float(x['szansa']) * 100)}%), wciąż powyżej ceny")
            except Exception: pass
        if x.get('ceny_pl'): u.append('inne firmy: ' + ', '.join(f'{b} {k:.2f}' for b, k in sorted(x['ceny_pl'].items(), key=lambda q: -q[1])))
        m = next((m for m in md if f"{m.get('data')} {m.get('godz')}" == str(x['start'])[:16] and K.podobne_w(m['h'], x['gospodarz']) >= 0.7 and K.podobne_w(m['a'], x['gosc']) >= 0.7), None)
        if m:
            if m.get('skrot'): u.append('analiza: ' + m['skrot'])
            sa = m.get('szanse_ai') or {}
            if x['zaklad'] in ('1', '2') and sa.get(x['zaklad']) is not None: u.append(f"Analityk daje tej stronie {round(float(sa[x['zaklad']]) * 100)}%")
            T = m.get('teczka') or {}
            br = [f"{n}: {len(T.get(k) or [])} braków" for n, k in ((m['h'], 'braki_h'), (m['a'], 'braki_a')) if T.get(k)]
            if br: u.append(', '.join(br))
        out.append(dict(x, uzasadnienie=' | '.join(u)))
    return out


def main(wyslij=False, oferta_sb=None):
    # wersja 107: decyzja właściciela – typy „bukmacher źle wycenił” (Niespodzianki) NIE są pokazywane ani wysyłane;
    # liczone dalej tylko w tle, do dziennika (sprawdzanie, czy kiedykolwiek się opłacają). Bez zakładów łączonych.
    """Liczenie + dziennik + rozliczenie + powiadomienie o nowych typach; wynik do docs/data/niespodzianki.json."""
    try: typy = licz(oferta_sb=oferta_sb)
    except Exception as e: _blad(f'licz: {type(e).__name__}: {e}'); typy = []
    # wersja 89b: twarda bramka – w Niespodziankach, kuponie i „Wcześniej dziś” TYLKO kursy 3,2–5 (bez koszykówki po ~2,0,
    # bez łączonych „obie strzelą” od 2,5 i bez łączonych powyżej 5)
    # wersja 91: tylko zwycięzca meczu (1 lub 2). Łączone („wygra i powyżej 1,5” itp.) wycięte: kurs z oferty nie zgadzał się
    # z tym, co bukmacher daje w kreatorze (Gagra: 4,60 w ofercie z 8:16, w Fortunie 3,03, w Superbecie 3,00).
    def _laczony_ok(x):
        reg = next((r for r in LACZONE if r[0](str(x.get('zaklad')))), None)
        return False and bool(reg and x.get('rynek') == 'łączony' and x.get('buk') == 'superbet' and x.get('sprawdzony') and reg[1] <= float(x.get('kurs') or 0) <= reg[2])
    typy = [x for x in typy if (str(x.get('zaklad')) in ('1', '2') and model_ok(x)) or _laczony_ok(x)]
    try: typy = uzasadnij(typy)
    except Exception as e: _blad(f'uzasadnienie: {e}')
    def _swiezy(x, minut=60):                # wersja 91: kurs pokazujemy tylko ze świeżego odczytu
        try: return pd.Timestamp.now(tz='UTC').tz_localize(None) - pd.Timestamp(str(x.get('kurs_odczyt'))[:16]) <= pd.Timedelta(minutes=minut)
        except Exception: return False
    typy = [x for x in typy if _swiezy(x)]
    kosz = []
    nowe = zapisz(typy + kosz) if (typy or kosz) else []
    try: wczes = [x for x in dzisiejsze_wczesniejsze(typy) if str(x.get('zaklad')) in ('1', '2') and model_ok(x, float(x.get('kurs_zapisany') or x.get('kurs') or 0))]
    except Exception as e: _blad(f'wcześniejsze: {e}'); wczes = []
    try: rozlicz()
    except Exception as e: _blad(f'rozlicz: {e}')
    hist = []
    try:
        d = pd.read_csv(PLIK)
        if 'trafiony' in d:
            h = d[d.trafiony.notna()].sort_values('start', ascending=False).head(40)
            hist = json.loads(h[[c for c in ['mecz', 'start', 'opis', 'kurs', 'buk', 'wynik', 'trafiony', 'uzasadnienie'] if c in h]].to_json(orient='records', force_ascii=False))
    except Exception: pass
    # Kupon podwójny: 2 niespodzianki z największą przewagą (różne mecze). Test archiwum: 1301 par z tego samego dnia,
    # weszło 86 (6,6%), średni kurs ok. 52, zysk +132% (kupon „top 2 dnia”: 39 dni, weszły 2 – kursy 44 i 24, zysk +74%).
    # Wersja 83: dwa kupony – „większa szansa” (2 typy z najwyższą szansą Pinnacle; test na późniejszych dniach: średni kurs ~24)
    # i „większy kurs” (2 typy z największą przewagą; średni kurs ~50). Oba złożone tylko z typów 1X2 po wszystkich filtrach.
    def _kupon(klucz):
        k1 = [x for x in typy if x['zaklad'] in ('1', 'X', '2')]
        # oba mecze muszą być u TEGO SAMEGO bukmachera (jeden kupon); wybieramy najlepszą parę wg klucza
        pary = []
        for b in {x['buk'] for x in k1}:
            kb = sorted([x for x in k1 if x['buk'] == b], key=klucz)[:2]
            if len(kb) == 2: pary.append(kb)
        if not pary: return None
        t2 = min(pary, key=lambda kb: (klucz(kb[0]) + klucz(kb[1])))
        kurs = round(t2[0]['kurs'] * t2[1]['kurs'], 2); p = t2[0]['szansa'] * t2[1]['szansa']
        return dict(typy=t2, kurs=kurs, szansa=round(p, 4), kurs_uczciwy=round(1 / p, 1))
    kupon = _kupon(lambda x: -x['przewaga'])
    kupon_szansa = _kupon(lambda x: -x['szansa'])
    try:                                   # wersja 84: powiadomienie, gdy pojawi się nowy kupon dnia
        kd = kupon_szansa
        sygn = '|'.join(f"{x['mecz']}:{x['zaklad']}" for x in kd['typy']) if kd else None
        stary = (json.load(open(os.path.join(OUT, 'niespodzianki.json'))).get('kupon_szansa') or {}) if os.path.exists(os.path.join(OUT, 'niespodzianki.json')) else {}
        stara_sygn = '|'.join(f"{x['mecz']}:{x['zaklad']}" for x in stary.get('typy') or []) or None
        if wyslij and kd and sygn != stara_sygn:
            import powiadomienia as tg
            opis = ' + '.join(f"{x['mecz']} – {x['opis']} @{x['kurs']:.2f}" for x in kd['typy'])
            tg.wyslij(f"🎯 <b>KUPON DNIA</b> @ {kd['kurs']:.2f} ({kd['typy'][0]['buk']}): " + tg.esc(opis))
            tg.dodaj_push(f"🎯 Kupon dnia @ {kd['kurs']:.2f}", opis, './#niesp', tag='kupon')
    except Exception as e: _blad(f'kupon powiadomienie: {e}')
    json.dump(dict(czas=pd.Timestamp.now(tz='Europe/Warsaw').strftime('%Y-%m-%d %H:%M'), typy=typy, koszykowka=kosz, wczesniejsze=wczes, historia=hist, kupon=kupon, kupon_szansa=kupon_szansa,
                   dziennik=podsumowanie(), stan=STAN, zasada=dict(kurs_min=KURS_MIN, kurs_max=KURS_MAX, kurs_max_model=KURS_MAX_MODEL, przewaga_min=PRZEWAGA_MIN)),
              open(os.path.join(OUT, 'niespodzianki.json'), 'w'), ensure_ascii=False, indent=1)
    if wyslij and nowe:
        try:
            import powiadomienia as tg
            if tg.alert_dozwolony('niespodzianki'):
                L = ['💥 <b>Niespodzianki</b> – polski kurs min. 15% wyżej niż uczciwy (graj od razu, do meczu kursy zwykle spadają):']
                for x in nowe[:8]:
                    L.append(f"• {x['start'][11:16]} {tg.esc(x['mecz'])}: <b>{tg.esc(x['opis'])}</b> @ {x['kurs']:.2f} ({tg.esc(x['buk'])}), "
                             f"szansa {round(x['szansa'] * 100)}%, uczciwy {x['kurs_uczciwy']:.2f}")
                if kupon and any(x in nowe for x in kupon['typy']):
                    L.append(f"🎯 <b>Kupon podwójny</b> @ {kupon['kurs']:.2f}: " + ' + '.join(tg.esc(f"{x['mecz']} – {x['opis']}") for x in kupon['typy']))
                tg.wyslij('\n'.join(L))
            for x in nowe[:5]:                        # wersja 80: push z serwera na telefon
                tg.dodaj_push(f"💥 Niespodzianka {x['kurs']:.2f} ({x['buk']})", f"{x['start'][11:16]} {x['mecz']}: {x['opis']}", './#niesp', tag='niesp')
        except Exception as e: _blad(f'telegram: {e}')
    return typy


if __name__ == '__main__':
    import sys; sys.path.insert(0, os.path.dirname(__file__))
    t = main(wyslij=False); print(len(t), STAN)
    for x in t[:15]: print(x['start'], x['mecz'], x['opis'], x['kurs'], x['buk'], x['szansa'], x['przewaga'], x['pinnacle'])
