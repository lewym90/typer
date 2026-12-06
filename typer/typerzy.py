"""Wersja 96 – ROZLICZENIE TYPERÓW Z INTERNETU (typy z archiwum Radaru: docs/data/archiwum/radar_typy/<dzień>.csv.gz).

1. Wyniki meczów: listy dnia z FotMob (przez przeglądarkę, analityk._fm_strona) → docs/data/archiwum/wyniki_fotmob/<dzień>.json.gz
   (raz na dzień, po jego zakończeniu).
2. Dopasowanie typu do meczu: ten sam dzień (±1 przy braku godziny), obie drużyny podobne (≥0,6).
3. Uczciwość: liczy się tylko typ zapisany PRZED meczem (migawka przed godziną startu; bez godziny – migawka z dnia meczu lub
   wcześniej); ten sam typ tego samego typera liczony raz (najwcześniejsza migawka).
4. Wynik: trafność i zysk po kursie podanym przy typie (1 zł na typ). Dla serwisów i typerów: n, weszło, zysk, dolna granica 90%.
   Test trwałości: ranking typerów z pierwszej połowy okresu → jak ci najlepsi wypadli w drugiej połowie (to mówi, czy „dobry
   typer” to umiejętność, czy szczęście).
Wynik: docs/data/typerzy.json.
"""
import os, re, sys, json, gzip, glob, unicodedata, datetime as dt
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
OUT = os.path.join(os.path.dirname(__file__), '..', 'docs', 'data')
WYN = os.path.join(OUT, 'archiwum', 'wyniki_fotmob')


def _norm(s):
    t = unicodedata.normalize('NFKD', str(s or '').lower().replace('ł', 'l')).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9 ]', ' ', t)


STOP = {'fc', 'cf', 'sc', 'ac', 'fk', 'sk', 'cd', 'ud', 'club', 'de', 'the', 'city', 'united', 'utd', 'real', 'sporting', 'afc', 'ca',
        'cs', 'if', 'bk', 'kv', 'sv', 'vfb', 'vfl', 'tsg', 'rc', 'as', 'us', 'ss', 'ks', 'gks', 'mks', 'and', 'women', 'w', 'u19', 'u21', 'u23'}


def _tokeny(s): return {w for w in _norm(s).split() if len(w) >= 3 and w not in STOP}


def wyniki_dnia(d):
    """[(h, a, czas UTC, 'g1:g2')] zakończonych meczów dnia d (YYYY-MM-DD, wg FotMob – UTC)."""
    os.makedirs(WYN, exist_ok=True); f = os.path.join(WYN, f'{d}.json.gz')
    if os.path.exists(f): return json.load(gzip.open(f))
    if d >= dt.date.today().isoformat(): return []
    import analityk as A
    o = A._fm_strona(f"https://www.fotmob.com/?date={d.replace('-', '')}", {'l': '/api/data/matches?'}, {'l'})
    out = []
    for lg in ((o.get('l') or {}).get('leagues') or []):
        for m in lg.get('matches') or []:
            st = m.get('status') or {}
            if st.get('finished') and not st.get('cancelled') and st.get('scoreStr'):
                g = re.findall(r'\d+', st['scoreStr'])
                if len(g) >= 2: out.append([(m.get('home') or {}).get('name'), (m.get('away') or {}).get('name'), st.get('utcTime'), f'{g[0]}:{g[1]}', lg.get('name')])
    if out:
        with gzip.open(f, 'wt', encoding='utf-8') as fh: json.dump(out, fh, ensure_ascii=False)
    return out


def trafiony(k, wynik):
    try: g1, g2 = [int(x) for x in str(wynik).split(':')[:2]]
    except Exception: return None
    s = g1 + g2
    return {'1': g1 > g2, 'X': g1 == g2, '2': g2 > g1, '1X': g1 >= g2, 'X2': g2 >= g1, '12': g1 != g2, 'Over 1.5': s > 1, 'Under 1.5': s < 2,
            'Over 2.5': s > 2, 'Under 2.5': s < 3, 'Over 3.5': s > 3, 'Under 3.5': s < 4, 'BTTS Tak': g1 > 0 and g2 > 0,
            'BTTS Nie': g1 == 0 or g2 == 0}.get(k)


# wersja 99: handicapy azjatyckie i linie goli .25/.75/całkowite (głównie Blogabet) – rozliczenie z połówkami i zwrotem stawki
_RE_LINIE = [
    (re.compile(r'Full Event (Home|Away) ([+-]?\d+(?:\.\d+)?) \(AH\)', re.I), 'ah_strona'),
    (re.compile(r'^(.+?) ([+-]\d+(?:\.\d+)?) AH \(FT\)', re.I), 'ah_druzyna'),
    (re.compile(r'^(.+?) \(Draw No Bet\)', re.I), 'dnb'),
    (re.compile(r'(?:Full Event )?(Over|Under) (\d+(?:\.\d+)?) (?:O/U \(FT\)|\(O/U\)|\(Goals Over Under\))', re.I), 'ou'),
]


def linia(typ_raw, h, a):
    """Typ liniowy z opisu Blogabet → klucz 'AH1 +0.25' / 'AH2 -0.5' / 'OU Over 3.25' albo None."""
    t = str(typ_raw or '')
    for rx, rodz in _RE_LINIE:
        m = rx.search(t)
        if not m: continue
        if rodz == 'ah_strona': return f"AH{'1' if m.group(1).lower() == 'home' else '2'} {float(m.group(2)):+g}"
        if rodz in ('ah_druzyna', 'dnb'):
            ph, pa = _podobne(m.group(1), h), _podobne(m.group(1), a)
            if max(ph, pa) < 0.6 or ph == pa: return None
            return f"AH{'1' if ph > pa else '2'} {(float(m.group(2)) if rodz == 'ah_druzyna' else 0.0):+g}"
        if rodz == 'ou': return f"OU {m.group(1).capitalize()} {float(m.group(2)):g}"
    return None


def zysk_linii(k, wynik, kurs):
    """Zysk na 1 zł typu liniowego (ćwiartki: pół stawki na linię niższą, pół na wyższą; remis na linii = zwrot)."""
    try:
        g1, g2 = [int(x) for x in str(wynik).split(':')[:2]]; kurs = float(kurs)
        rodz, a, b = (str(k).split(' ') + ['', ''])[:3]
    except Exception: return None
    if rodz.startswith('AH'):
        L = float(a); roz = (g1 - g2) if rodz == 'AH1' else (g2 - g1)
    elif rodz == 'OU':
        L = -float(b) if a == 'Over' else float(b); roz = (g1 + g2) if a == 'Over' else -(g1 + g2)
    else: return None
    if L * 4 != int(L * 4): return None
    czesci = [L - 0.25, L + 0.25] if (L * 4) % 2 else [L]
    z = [(kurs - 1) if roz + c > 0 else (0.0 if roz + c == 0 else -1.0) for c in czesci]
    return sum(z) / len(z)


def _podobne(a, b):
    ta, tb = _tokeny(a), _tokeny(b)
    if not ta or not tb: return 0.0
    if ta & tb: return 1.0 if (ta <= tb or tb <= ta) else 0.8
    import difflib
    return max(difflib.SequenceMatcher(None, x, y).ratio() for x in ta for y in tb) * 0.9


def dopasuj(typy):
    """Kolumny wynik, liga_fm dla typów (po dniu meczu)."""
    typy = typy.copy(); typy['wynik'] = None; typy['liga_fm'] = None
    for d, grp in typy.groupby('dzien_meczu'):
        kand = []
        for dd in {d, (pd.Timestamp(d) - pd.Timedelta(days=1)).strftime('%Y-%m-%d'), (pd.Timestamp(d) + pd.Timedelta(days=1)).strftime('%Y-%m-%d')}:
            for h, a, t, w, lg in wyniki_dnia(dd):
                try: tw = pd.Timestamp(t).tz_convert('Europe/Warsaw').strftime('%Y-%m-%d')
                except Exception: continue
                if tw == d: kand.append((h, a, w, lg, _tokeny(h), _tokeny(a)))
        idx = {}
        for i, k in enumerate(kand):
            for tok in k[4] | k[5]: idx.setdefault(tok, set()).add(i)
        for i, r in grp.iterrows():
            th, ta = _tokeny(r.h), _tokeny(r.a)
            c = set().union(*[idx.get(x, set()) for x in th | ta]) if th | ta else set()
            best = None
            for j in c:
                h, a, w, lg = kand[j][:4]
                s = min(_podobne(r.h, h), _podobne(r.a, a))
                if s >= 0.6 and (best is None or s > best[0]): best = (s, w, lg)
            if best: typy.at[i, 'wynik'] = best[1]; typy.at[i, 'liga_fm'] = best[2]
    return typy


def wczytaj_typy():
    pl = sorted(glob.glob(os.path.join(OUT, 'archiwum', 'radar_typy', '*.csv.gz')) + glob.glob(os.path.join(OUT, 'archiwum', 'radar_typy_blogabet', '*.csv.gz')))
    if not pl: return pd.DataFrame()
    d = pd.concat([pd.read_csv(f, dtype=str) for f in pl], ignore_index=True)
    d = d[d.h.notna() & d.a.notna()]
    if 'typ_raw' in d:
        # wersja 99: połowy, kartki, rożne i zakłady łączone („Over 2.5 & Yes”) to NIE typy na cały mecz – czytnik Blogabet
        # brał je za Over/BTTS; odrzucamy
        zle = d.typ_raw.fillna('').str.contains(r'Half|1st|2nd|Corner|Card|Booking|&| and |Betboost|Minute|Player', case=False, regex=True)
        d.loc[zle & (d.zrodlo == 'blogabet'), 'typ'] = None
        d = d[~(zle & (d.zrodlo == 'blogabet'))]
        bez = d.typ.isna() & d.typ_raw.notna()
        d.loc[bez, 'typ'] = [linia(t, h, a) for t, h, a in zip(d.typ_raw[bez], d.h[bez], d.a[bez])]
    d = d[d.typ.notna()]
    d = d[d.sport.isna() | (d.sport == 'pilka')]
    d['kurs'] = pd.to_numeric(d.kurs, errors='coerce'); d['proc'] = pd.to_numeric(d.proc, errors='coerce')
    d['ile_typerow'] = pd.to_numeric(d.ile_typerow, errors='coerce')
    d['migawka_t'] = pd.to_datetime(d.dzien + ' ' + d.migawka.str.zfill(4).str[:2] + ':' + d.migawka.str.zfill(4).str[2:], errors='coerce')
    d['start_t'] = pd.to_datetime(d.start, format='ISO8601', errors='coerce')
    ma_godz = d.start.fillna('').str.len() > 10
    d['dzien_meczu'] = d.start_t.dt.strftime('%Y-%m-%d').fillna(d.dzien)
    przed = np.where(ma_godz, d.migawka_t < d.start_t, d.dzien <= d.dzien_meczu)
    d = d[przed]
    d['typer'] = d.typer.fillna('(serwis)')
    d = d.sort_values('migawka_t').drop_duplicates(['zrodlo', 'typer', 'h', 'a', 'typ', 'dzien_meczu'])
    return d


def _st(z):
    z = np.asarray(z, float)
    if len(z) == 0: return dict(n=0)
    rng = np.random.default_rng(7); b = [rng.choice(z, len(z)).mean() for _ in range(1000)] if len(z) >= 10 else [np.nan]
    return dict(n=int(len(z)), roi=round(float(z.mean()), 4), dol=round(float(np.nanpercentile(b, 5)), 4))


def blogabet_ranking(d, r):
    """Wersja 99: typerzy Blogabet wg ich WŁASNEJ długiej historii (yield i liczba typów z profilu Blogabet, weryfikacja) –
    i jak ich typy wypadają u nas (rozliczone). Test: czy wysoki yield z długiej historii przewiduje dalsze wyniki."""
    b = d[d.zrodlo == 'blogabet'].copy()
    if b.empty: return {}
    rb = r[r.zrodlo == 'blogabet'].copy()
    for x in (b, rb):
        x['y'] = pd.to_numeric(x.typer_yield, errors='coerce'); x['n_hist'] = pd.to_numeric(x.ile_w_rynku, errors='coerce')
        x['wer'] = x.zweryfikowany.astype(str).str.lower().eq('true')
    grupy = {}
    for nazwa, war in (('wszyscy', lambda x: x.y.notna()), ('historia_500+', lambda x: x.n_hist >= 500),
                       ('historia_500+_yield_5%+', lambda x: (x.n_hist >= 500) & (x.y >= 0.05)),
                       ('historia_1000+_yield_3%+_zweryfikowani', lambda x: (x.n_hist >= 1000) & (x.y >= 0.03) & x.wer),
                       ('yield_ponizej_0', lambda x: x.y < 0)):
        g = rb[war(rb) & rb.zysk.notna()]
        grupy[nazwa] = dict(typow=int(war(b).sum()), **_st(g.zysk), weszlo=round(float(g.traf.mean()), 3) if len(g) else None)
    lin = rb[rb.typ.astype(str).str[:2].isin(['AH', 'OU']) & rb.zysk.notna()]
    rank = (b.sort_values('migawka_t').groupby('typer').agg(yield_hist=('y', 'last'), typow_hist=('n_hist', 'last'), zweryf=('wer', 'last'),
                                                            typow_u_nas=('typ', 'size')).reset_index())
    rz = rb[rb.zysk.notna()].groupby('typer').zysk.agg(['count', 'sum']).rename(columns={'count': 'rozl', 'sum': 'zysk_suma'})
    rank = rank.join(rz, on='typer')
    rank = rank[(rank.typow_hist >= 500)].sort_values('yield_hist', ascending=False).head(30)
    return dict(grupy=grupy, linie_azjatyckie=dict(**_st(lin.zysk), weszlo=round(float(lin.traf.mean()), 3) if len(lin) else None),
                ranking=json.loads(rank.to_json(orient='records', force_ascii=False)))


def main():
    d = wczytaj_typy()
    if d.empty: print('Brak typów z Radaru'); return
    d = dopasuj(d)
    d['traf'] = [trafiony(k, w) if w else None for k, w in zip(d.typ, d.wynik)]
    d['z_lin'] = [zysk_linii(k, w, c) if (w and str(k)[:2] in ('AH', 'OU') and c == c) else None for k, w, c in zip(d.typ, d.wynik, d.kurs)]
    lin = d.z_lin.notna(); d.loc[lin, 'traf'] = d.z_lin[lin] > 0
    r = d[d.traf.notna()].copy(); r['traf'] = r.traf.astype(bool)
    r['zysk'] = np.where(r.kurs.notna(), np.where(r.traf, r.kurs - 1, -1.0), np.nan)
    r.loc[r.z_lin.notna(), 'zysk'] = r.z_lin[r.z_lin.notna()].astype(float)
    zr = {}
    for s, g in r.groupby('zrodlo'):
        gk = g[g.zysk.notna()]
        zr[s] = dict(typow=int(len(d[d.zrodlo == s])), rozliczonych=int(len(g)), weszlo=round(float(g.traf.mean()), 3),
                     sredni_kurs=round(float(gk.kurs.mean()), 2) if len(gk) else None, **_st(gk.zysk))
    # typerzy (min. 20 rozliczonych z kursem)
    ty = []
    for (s, t), g in r[r.zysk.notna() & (r.typer != '(serwis)')].groupby(['zrodlo', 'typer']):
        if len(g) < 20: continue
        ty.append(dict(zrodlo=s, typer=t, weszlo=round(float(g.traf.mean()), 3), sredni_kurs=round(float(g.kurs.mean()), 2), **_st(g.zysk)))
    ty.sort(key=lambda x: -x['roi'])
    # trwałość: ranking z 1. połowy → wynik w 2. połowie
    pol = r.dzien_meczu.min() + ' … ' + r.dzien_meczu.max()
    srodek = sorted(r.dzien_meczu.unique())[len(r.dzien_meczu.unique()) // 2]
    a1, a2 = r[(r.dzien_meczu < srodek) & r.zysk.notna()], r[(r.dzien_meczu >= srodek) & r.zysk.notna()]
    g1 = a1[a1.typer != '(serwis)'].groupby(['zrodlo', 'typer']).zysk.agg(['count', 'mean'])
    g1 = g1[g1['count'] >= 15]
    top = set(g1[g1['mean'] > 0.10].index); slabi = set(g1[g1['mean'] < -0.10].index)
    k2 = list(zip(a2.zrodlo, a2.typer))
    trw = dict(srodek=srodek, top_w_1_polowie=len(top), slabi_w_1_polowie=len(slabi),
               top_w_2_polowie=_st(a2.zysk[[k in top for k in k2]]), slabi_w_2_polowie=_st(a2.zysk[[k in slabi for k in k2]]),
               reszta_w_2_polowie=_st(a2.zysk[[k not in top and k not in slabi for k in k2]]))
    # konsensus: OLBG wg odsetka typerów; zgodność wielu serwisów na ten sam typ meczu
    kons = {}
    o = r[(r.zrodlo == 'olbg') & r.zysk.notna() & r.proc.notna()]
    for a_, b_ in ((0, .6), (.6, .75), (.75, .9), (.9, 1.01)):
        kons[f'olbg_{int(a_ * 100)}-{int(min(b_, 1) * 100)}%'] = _st(o.zysk[(o.proc >= a_) & (o.proc < b_)])
    r['mecz'] = r.dzien_meczu + '|' + r.h.map(lambda x: ' '.join(sorted(_tokeny(x)))) + '|' + r.a.map(lambda x: ' '.join(sorted(_tokeny(x))))
    zg = r.groupby(['mecz', 'typ']).zrodlo.nunique().rename('ile_serwisow')
    r = r.join(zg, on=['mecz', 'typ'])
    for k in (1, 2, 3, 4):
        x = r[(r.ile_serwisow >= k) & r.zysk.notna()].drop_duplicates(['mecz', 'typ'])
        kons[f'serwisow_zgodnych_{k}+'] = _st(x.zysk)
    blog = blogabet_ranking(d, r)
    out = dict(czas=pd.Timestamp.now(tz='Europe/Warsaw').strftime('%Y-%m-%d %H:%M'), okres=pol, typow=int(len(d)),
               dopasowanych=int(d.wynik.notna().sum()), rozliczonych=int(len(r)), serwisy=zr, typerzy_top=ty[:40], typerzy_dol=ty[-15:],
               typerow_ocenionych=len(ty), trwalosc=trw, konsensus=kons, blogabet=blog)
    with open(os.path.join(OUT, 'typerzy.json'), 'w', encoding='utf-8') as f: json.dump(out, f, ensure_ascii=False, indent=1, default=str)
    print(json.dumps({k: out[k] for k in ('okres', 'typow', 'dopasowanych', 'rozliczonych', 'typerow_ocenionych')}, ensure_ascii=False))
    return out


if __name__ == '__main__':
    main()
