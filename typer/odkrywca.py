"""Wersja 81 – ODKRYWCA: automatyczne, ciągłe szukanie nowych źródeł zysku we WSZYSTKICH dyscyplinach i rynkach.

Codziennie (raz na dobę, przy liczeniu na GitHubie):
1. Dopasowuje rozliczone kursy polskich bukmacherów z poprzednich dni (archiwum/rozliczone*, wszystkie sporty i rynki)
   do porannej oferty Pinnacle (archiwum/pinnacle/<dzień>_rano) → archiwum/przewagi/<dzień>.csv.gz
   (kurs PL, uczciwa szansa Pinnacle, wynik). Najwyżej kilka dni na raz, żeby nie wydłużać liczenia.
2. Skanuje całe zebrane archiwum: każda kombinacja sport × rodzaj zakładu × przedział kursu × próg przewagi.
   Kandydat = co najmniej 80 typów, zysk dodatni w OBU połowach okresu i dolna granica 90% przedziału ufności > 0
   (bootstrap) – czyli to, co przetrwałoby test na danych, których nie użyto do wyboru.
3. Wynik: docs/data/odkrycia.json (wszystkie grupy + kandydaci). Nowy kandydat → Telegram i powiadomienie push.
Dane rosną każdego dnia, więc odkrywca sam znajduje to, czego dziś nie widać (np. nowe rynki, gdy przybędzie typów).
"""
import os, re, json, gzip, glob, time, datetime as dt
import numpy as np, pandas as pd

OUT = os.path.join(os.path.dirname(__file__), '..', 'docs', 'data')
ARCH = os.path.join(OUT, 'archiwum')
KAT_P = os.path.join(ARCH, 'przewagi')
PLIK = os.path.join(OUT, 'odkrycia.json')
DNI_NA_RAZ = 80
STAN = dict(dopasowane_dni=[], bledy=[])
PASMA = [(1.2, 1.6), (1.6, 2.2), (2.2, 3.2), (3.2, 5.0), (5.0, 8.0), (8.0, 15.0), (15.0, 40.0)]
PROGI = [0.05, 0.10, 0.15, 0.20, 0.30]


def _pin_pilka(r):
    """Uczciwe szanse Pinnacle (piłka) w kluczach rozliczeń."""
    o = {}
    ml = r.get('ml|0') or {}
    if all(ml.get(z) for z in ('home', 'draw', 'away')):
        inv = {z: 1 / ml[x] for z, x in (('1', 'home'), ('X', 'draw'), ('2', 'away'))}; S = sum(inv.values())
        for z in inv: o[z] = inv[z] / S
        o['1X'], o['X2'], o['12'] = o['1'] + o['X'], o['X'] + o['2'], o['1'] + o['2']
    for k, v in r.items():
        c = k.split('|')
        try:
            if c[0] == 'tot' and c[1] == '0' and 'over' in v and 'under' in v:
                s2 = 1 / v['over'] + 1 / v['under']; o[f'Over {c[2]}'] = 1 / v['over'] / s2; o[f'Under {c[2]}'] = 1 / v['under'] / s2
            elif c[0] == 'spr' and c[1] == '0' and 'home' in v and 'away' in v and c[2].endswith('.5'):
                L = float(c[2]); s2 = 1 / v['home'] + 1 / v['away']
                if L < 0: o[f'H {L:g}'] = 1 / v['home'] / s2
                if L > 0: o[f'A -{L:g}'] = 1 / v['away'] / s2
            elif c[0] == 'tt' and c[1] == '0' and 'over' in v and 'under' in v:
                s2 = 1 / v['over'] + 1 / v['under']; o[('H' if c[2] == 'home' else 'A') + ' o' + c[3]] = 1 / v['over'] / s2
        except Exception: continue
    return o


def _pin_inne(sp, r, rynek):
    """Szansa Pinnacle dla rynku innej dyscypliny (nazwy rynków z rozliczone_inne)."""
    def two(ml):
        if not ml or 'home' not in ml or 'away' not in ml: return None
        inv = {k: 1 / ml[k] for k in ('home', 'draw', 'away') if ml.get(k)}; S = sum(inv.values())
        return {k: v / S for k, v in inv.items()}
    if sp == 'tenis' and rynek in ('A', 'B'):
        p = two(r.get('ml|0')); return p and p['home' if rynek == 'A' else 'away']
    if sp in ('hokej', 'pilka_reczna') and rynek.startswith('Wynik meczu|'):
        p = two(r.get('ml|6') if sp == 'hokej' else r.get('ml|0'))
        if not p or 'draw' not in p: return None
        return p[{'1': 'home', '0': 'draw', '2': 'away'}.get(rynek.split('|')[1], 'x')] if rynek.split('|')[1] in '102' else None
    if sp == 'siatkowka' and rynek.startswith('Zwycięzca meczu|'):
        p = two(r.get('ml|0')); return p and p['home' if rynek.endswith('|1') else 'away']
    if sp == 'koszykowka':
        s = rynek.split('|', 1)[-1].strip()
        m = re.match(r'^([12]) \(([+-]?[\d.]+)\)$', s)
        if m and 'handicap' in rynek:
            L = float(m.group(2)); kl = f"spr|0|{L if m.group(1) == '1' else -L:g}"
            v = r.get(kl)
            if v and 'home' in v and 'away' in v:
                s2 = 1 / v['home'] + 1 / v['away']; return (1 / v['home'] if m.group(1) == '1' else 1 / v['away']) / s2
        m = re.match(r'^([+-]) ([\d.]+)$', s) or re.match(r'^(Więcej|Mniej) niż ([\d.]+)$', s)
        if m and 'liczba punktów' in rynek and 'Mecz:' in rynek and rynek.count('liczba') == 1:
            v = r.get(f"tot|0|{float(m.group(2)):g}")
            if v and 'over' in v and 'under' in v:
                s2 = 1 / v['over'] + 1 / v['under']; over = m.group(1) in ('+', 'Więcej')
                return (1 / v['over'] if over else 1 / v['under']) / s2
    return None


def _pin_dzien(dzien):
    """Pinnacle z poranka danego dnia (+ poprzedniego, dla meczów po północy) → {sport: {godzina UTC: [(h, a, t, r)]}}."""
    import pinnacle  # noqa – tylko dla zgodności nazw sportów
    kub = {}
    for d in {dzien, (pd.Timestamp(dzien) - pd.Timedelta(days=1)).strftime('%Y-%m-%d')}:
        p = os.path.join(ARCH, 'pinnacle', f'{d}_rano.json.gz')
        if not os.path.exists(p): continue
        try: mm = json.load(gzip.open(p))['mecze']
        except Exception: continue
        for v in mm.values():
            try: t = dt.datetime.strptime(v['t'], '%Y-%m-%d %H:%M')
            except Exception: continue
            kub.setdefault(v['sp'], {}).setdefault(t.strftime('%Y-%m-%d %H'), []).append((v['h'], v['a'], t, v['r']))
    return kub


def _dopasuj(kub_sp, h, a, start):
    import kursy_pl as K
    try: t = dt.datetime.strptime(str(start)[:16], '%Y-%m-%d %H:%M')
    except Exception: return None
    naj = None
    for dh in range(-3, 2):
        for ph, pa, pt, r in kub_sp.get((t - dt.timedelta(hours=dh)).strftime('%Y-%m-%d %H'), []):
            if not (-30 <= (t - pt).total_seconds() / 60 <= 170): continue
            s1 = K.podobne_w(h, ph)
            if s1 < 0.55: continue
            s = s1 + K.podobne_w(a, pa)
            if s >= 1.8 and (naj is None or s > naj[0]): naj = (s, r, False)
            if K.podobne_w(h, pa) >= 0.8 and K.podobne_w(a, ph) >= 0.8 and naj is None: pass      # odwrócona kolejność – pomijamy (rzadkie)
    return naj


def dopasuj_dzien(dzien):
    kub = _pin_dzien(dzien)
    if not kub: return 0
    rows = []
    for plik, sporty in (('rozliczone', None), ('rozliczone_inne', None)):
        p = os.path.join(ARCH, plik, f'{dzien}.csv.gz')
        if not os.path.exists(p): continue
        d = pd.read_csv(p)
        d = d[d.trafiony.notna() & d.kurs_rano.notna()]
        if 'sp' not in d: d['sp'] = 'pilka'
        if 'buk' not in d: d['buk'] = 'fortuna'
        for (sp, mecz, start), g in d.groupby(['sp', 'mecz', 'start']):
            if ' – ' not in str(mecz) or sp not in kub: continue
            h, a = str(mecz).split(' – ', 1)
            naj = _dopasuj(kub[sp], h, a, start)
            if not naj: continue
            r = naj[1]
            o = _pin_pilka(r) if sp == 'pilka' else None
            for x in g.itertuples():
                pp = o.get(x.rynek) if o is not None else _pin_inne(sp, r, x.rynek)
                if not pp or not (0.01 < pp < 0.99): continue
                kat = x.kategoria if isinstance(x.kategoria, str) else ('1X2' if sp != 'pilka' else '?')
                rows.append((dzien, sp, x.buk, x.liga, x.mecz, x.rynek, kat, float(x.kurs_rano), round(float(pp), 4), int(x.trafiony)))
    if True:                       # także pusty plik – dzień bez danych Pinnacle nie będzie sprawdzany co dzień od nowa
        os.makedirs(KAT_P, exist_ok=True)
        pd.DataFrame(rows, columns=['data', 'sp', 'buk', 'liga', 'mecz', 'rynek', 'kategoria', 'kurs', 'pp', 'traf']).to_csv(os.path.join(KAT_P, f'{dzien}.csv.gz'), index=False)
    return len(rows)


def skanuj():
    pliki = sorted(glob.glob(os.path.join(KAT_P, '*.csv.gz')))
    if not pliki: return dict(grup=0, kandydaci=[])
    d = pd.concat([pd.read_csv(p) for p in pliki], ignore_index=True)
    d = d[(d.kurs > 1.01) & d.pp.between(0.01, 0.99)]
    d['edge'] = d.kurs * d.pp - 1
    d = d[d.edge < 1.0]
    dni = sorted(d.data.unique()); pol = dni[len(dni) // 2] if dni else None
    d['okres'] = np.where(d.data < pol, 'A', 'B'); d['mid'] = d.data + '|' + d.mecz
    rng = np.random.default_rng(1)
    grupy, kand = [], []
    for (sp, kat), g0 in d.groupby(['sp', 'kategoria']):
        for lo, hi in PASMA:
            g1 = g0[(g0.kurs >= lo) & (g0.kurs < hi)]
            for e in PROGI:
                g = g1[g1.edge >= e].sort_values('edge').drop_duplicates('mid', keep='last')
                if len(g) < 30: continue
                r = (g.traf * g.kurs - 1).values
                a, b = g[g.okres == 'A'], g[g.okres == 'B']
                ra = float((a.traf * a.kurs - 1).mean()) if len(a) else None; rb = float((b.traf * b.kurs - 1).mean()) if len(b) else None
                bs = [r[rng.integers(0, len(r), len(r))].mean() for _ in range(300)]
                x = dict(sport=sp, rynek=kat, kurs=f'{lo:g}–{hi:g}', przewaga=f'≥{int(e * 100)}%', n=int(len(g)), weszlo=round(float(g.traf.mean()), 3),
                         szansa=round(float(g.pp.mean()), 3), roi=round(float(r.mean()), 3), roi_A=ra and round(ra, 3), roi_B=rb and round(rb, 3),
                         dol_90=round(float(np.percentile(bs, 5)), 3), dziennie=round(len(g) / max(len(dni), 1), 1))
                grupy.append(x)
                if len(g) >= 80 and ra and rb and ra > 0 and rb > 0 and x['dol_90'] > 0: kand.append(x)
    # z kandydatów: dla każdej pary sport × rynek × pasmo zostaw najlepszy próg
    naj = {}
    for x in sorted(kand, key=lambda x: -x['dol_90']):
        naj.setdefault((x['sport'], x['rynek'], x['kurs']), x)
    return dict(dni=len(dni), od=dni[0] if dni else None, do=dni[-1] if dni else None, rekordow=int(len(d)),
                grup=len(grupy), kandydaci=sorted(naj.values(), key=lambda x: -x['dol_90']),
                wszystkie=sorted(grupy, key=lambda x: -x['dol_90'])[:300])


def main():
    t0 = time.time()
    try: stary = json.load(open(PLIK))
    except Exception: stary = {}
    dzis = pd.Timestamp.now(tz='Europe/Warsaw').strftime('%Y-%m-%d')
    if stary.get('dzien') == dzis and not os.environ.get('ODKRYWCA_TERAZ'): print('Odkrywca: dziś już był'); return
    gotowe = {os.path.basename(p)[:10] for p in glob.glob(os.path.join(KAT_P, '*.csv.gz'))}
    dni = sorted({os.path.basename(p)[:10] for p in glob.glob(os.path.join(ARCH, 'rozliczone', '*.csv.gz'))} - gotowe, reverse=True)
    for dz in dni[:DNI_NA_RAZ]:
        if time.time() - t0 > 420: break
        try: n = dopasuj_dzien(dz); STAN['dopasowane_dni'].append((dz, n))
        except Exception as e: STAN['bledy'].append(f'{dz}: {type(e).__name__}: {e}'[:160])
    try: wyn = skanuj()
    except Exception as e: STAN['bledy'].append(f'skan: {e}'[:160]); wyn = dict(kandydaci=[])
    wyn.update(dzien=dzis, czas=pd.Timestamp.now(tz='Europe/Warsaw').strftime('%Y-%m-%d %H:%M'), stan=STAN, zostalo_dni=max(len(dni) - DNI_NA_RAZ, 0))
    json.dump(wyn, open(PLIK, 'w'), ensure_ascii=False, indent=1)
    stare = {(x['sport'], x['rynek'], x['kurs']) for x in stary.get('kandydaci') or []}
    nowe = [x for x in wyn.get('kandydaci') or [] if (x['sport'], x['rynek'], x['kurs']) not in stare]
    if False and nowe and stary.get('dzien'):      # wersja 107: bez powiadomień (właściciel nie chce typów z samej wyceny)
        try:
            import powiadomienia as tg
            L = ['🔬 <b>Odkrywca</b> – nowe źródło zysku przeszło test (obie połowy okresu na plusie):']
            for x in nowe[:5]:
                L.append(f"• {x['sport']} · {x['rynek']} · kurs {x['kurs']} · przewaga {x['przewaga']}: {x['n']} typów, zysk {x['roi']:+.0%} (min. {x['dol_90']:+.0%})")
            tg.wyslij('\n'.join(L))
            tg.dodaj_push('🔬 Odkrywca: nowa metoda', f"{nowe[0]['sport']} · {nowe[0]['rynek']} · kurs {nowe[0]['kurs']}: zysk {nowe[0]['roi']:+.0%} na {nowe[0]['n']} typach", './', tag='odkrywca')
        except Exception as e: STAN['bledy'].append(f'powiadomienie: {e}')
    print('Odkrywca:', json.dumps(dict(dni=STAN['dopasowane_dni'], kandydaci=len(wyn.get('kandydaci') or []), bledy=STAN['bledy'][:3]), ensure_ascii=False))


if __name__ == '__main__':
    import sys; sys.path.insert(0, os.path.dirname(__file__))
    main()
