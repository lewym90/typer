"""Wersja 94 – MECZE DNIA: każdy dzisiejszy (i jutrzejszy) mecz piłkarski z kursami Pinnacle przeanalizowany „w całości”.

Po co: właściciel chce wejść, kliknąć np. „Polska – Ekstraklasa” i zobaczyć typy ze szczegółami WSZYSTKICH meczów,
a nie kilka podsuniętych typów i analizę „kto ma niższy kurs, ten wygra”.

Jak (osobny workflow .github/workflows/mecze.yml, co ~40 min, przyrostowo – każdy przebieg dokłada kolejne mecze):
 1. Lista meczów dnia z FotMob (kraj, liga, godzina) + kursy Pinnacle (uczciwe szanse rynku bez marży) + Superbet 1X2 (kurs PL).
 2. TECZKA każdego meczu z FotMob (przez przeglądarkę – FotMob podpisuje zapytania): forma (5 ostatnich), tabela, braki
    kadrowe z datą powrotu, H2H, sędzia, statystyki-ciekawostki, wiadomości o meczu, skład (przewidywany/potwierdzony).
 3. ANALITYK (jedno zapytanie do darmowego Gemini na mecz, najpierw modele „lite” – mocniejsze zostają dla Analityka 3-krokowego):
    patrzy na mecz w całości, ZANIM zobaczy kursy ocenia szanse, potem porównuje z rynkiem; zwraca typ, pewność, powody i ryzyka.
    Ma zakaz „faworyt wygra, bo ma niższy kurs” – musi wskazać konkret z teczki.
 4. Rozliczenie: wyniki z listy FotMob → trafność typów i wynik po uczciwym kursie rynku (−5%) – pokazywane w aplikacji.
Pliki: docs/data/mecze_dnia.json (aplikacja), docs/data/archiwum/mecze/<dzień>.json.gz (pełne rekordy + rozliczenie).
"""
import os, re, sys, json, gzip, time, datetime as dt
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import analityk as A
import ai_raport as AI

OUT = os.path.join(os.path.dirname(__file__), '..', 'docs', 'data')
ARCH = os.path.join(OUT, 'archiwum', 'mecze')
T0 = time.time()
LIMIT_S = float(os.environ.get('MECZE_LIMIT_S') or 22 * 60)        # cały przebieg
LIMIT_TECZKI_S = float(os.environ.get('MECZE_TECZKI_S') or 9 * 60)
AI.CZAS_AI_GITHUB = 16 * 60
KRAJE_NAJPIERW = ['POL', 'INT', 'ENG', 'ESP', 'ITA', 'GER', 'FRA', 'NED', 'POR', 'TUR', 'BEL', 'SCO']
NAZWY_KRAJOW = {'POL': 'Polska', 'INT': 'Puchary i reprezentacje', 'ENG': 'Anglia', 'ESP': 'Hiszpania', 'ITA': 'Włochy', 'GER': 'Niemcy',
                'FRA': 'Francja', 'NED': 'Holandia', 'POR': 'Portugalia', 'TUR': 'Turcja', 'BEL': 'Belgia', 'SCO': 'Szkocja', 'AUT': 'Austria',
                'SUI': 'Szwajcaria', 'DEN': 'Dania', 'SWE': 'Szwecja', 'NOR': 'Norwegia', 'CZE': 'Czechy', 'SVK': 'Słowacja', 'GRE': 'Grecja',
                'CRO': 'Chorwacja', 'SRB': 'Serbia', 'ROU': 'Rumunia', 'HUN': 'Węgry', 'UKR': 'Ukraina', 'RUS': 'Rosja', 'CYP': 'Cypr',
                'ISR': 'Izrael', 'BUL': 'Bułgaria', 'SVN': 'Słowenia', 'IRL': 'Irlandia', 'WAL': 'Walia', 'NIR': 'Irlandia Płn.',
                'FIN': 'Finlandia', 'ISL': 'Islandia', 'USA': 'USA', 'MEX': 'Meksyk', 'BRA': 'Brazylia', 'ARG': 'Argentyna', 'CHI': 'Chile',
                'COL': 'Kolumbia', 'URU': 'Urugwaj', 'PAR': 'Paragwaj', 'PER': 'Peru', 'ECU': 'Ekwador', 'JPN': 'Japonia', 'KOR': 'Korea Płd.',
                'CHN': 'Chiny', 'AUS': 'Australia', 'KSA': 'Arabia Saudyjska', 'UAE': 'ZEA', 'QAT': 'Katar', 'EGY': 'Egipt', 'MAR': 'Maroko',
                'RSA': 'RPA', 'IND': 'Indie', 'IDN': 'Indonezja', 'THA': 'Tajlandia', 'VIE': 'Wietnam', 'MAS': 'Malezja', 'IRN': 'Iran',
                'ALG': 'Algieria', 'TUN': 'Tunezja', 'NGA': 'Nigeria', 'GHA': 'Ghana', 'CRC': 'Kostaryka', 'HON': 'Honduras', 'GUA': 'Gwatemala',
                'SLV': 'Salwador', 'BOL': 'Boliwia', 'VEN': 'Wenezuela', 'CAN': 'Kanada', 'NZL': 'Nowa Zelandia', 'UZB': 'Uzbekistan', 'KAZ': 'Kazachstan',
                'GEO': 'Gruzja', 'ARM': 'Armenia', 'AZE': 'Azerbejdżan', 'BLR': 'Białoruś', 'LTU': 'Litwa', 'LVA': 'Łotwa', 'EST': 'Estonia', 'BIH': 'Bośnia',
                'MKD': 'Macedonia Płn.', 'MNE': 'Czarnogóra', 'ALB': 'Albania', 'KOS': 'Kosowo', 'MLT': 'Malta', 'LUX': 'Luksemburg', 'FRO': 'Wyspy Owcze',
                'JOR': 'Jordania', 'KUW': 'Kuwejt', 'BHR': 'Bahrajn', 'OMA': 'Oman', 'IRQ': 'Irak', 'SGP': 'Singapur', 'HKG': 'Hongkong', 'PHI': 'Filipiny',
                'MDA': 'Mołdawia', 'ISL': 'Islandia', 'CMR': 'Kamerun', 'SEN': 'Senegal', 'CIV': 'Wybrzeże Kości Słoniowej', 'KEN': 'Kenia', 'ZAM': 'Zambia'}
TYPY = {'1': 'wygra gospodarz', 'X': 'remis', '2': 'wygra gość', '1X': 'gospodarz lub remis', 'X2': 'gość lub remis', '12': 'bez remisu',
        'Over 2.5': 'powyżej 2,5 gola', 'Under 2.5': 'poniżej 2,5 gola', 'Over 1.5': 'powyżej 1,5 gola', 'Under 3.5': 'poniżej 3,5 gola',
        'BTTS Tak': 'obie strzelą – tak', 'BTTS Nie': 'obie strzelą – nie', 'Over 3.5': 'powyżej 3,5 gola', 'Under 1.5': 'poniżej 1,5 gola',
        'H o0.5': 'gospodarz strzeli gola', 'H o1.5': 'gospodarz strzeli min. 2 gole', 'A o0.5': 'gość strzeli gola', 'A o1.5': 'gość strzeli min. 2 gole'}
TYPY_NET = []
try:
    _vps = json.load(open(os.path.join(OUT, 'kursy_vps.json'))); KURSY_VPS = _vps.get('mecze') or {}
    try: KURSY_VPS_T = pd.Timestamp(str(_vps.get('czas'))[:16], tz='UTC').timestamp()      # czas pełnego odczytu (Fortuna, STS)
    except Exception: KURSY_VPS_T = 0
except Exception: KURSY_VPS = {}; KURSY_VPS_T = 0
KURS_WIEK_MAX = 35        # wersja 124: do typu liczy się tylko kurs odczytany najwyżej tyle minut temu (20.12: Kupon dnia 5,70 z kursów Superbetu
                          # z 7:00, o 8:34 było 4,91 – kursy „Liczba goli”/„Podwójna szansa” szły z pliku czytanego 2× dziennie)
SB_NA_ZYWO_MAX = 180      # najwyżej tyle meczów z pełnym, świeżym odczytem Superbetu w jednym liczeniu
WYNIKI_LIG = {}
STAN = dict(meczow=0, z_pinnacle=0, nowych_teczek=0, nowych_analiz=0, bledy=[])


def _blad(t):
    if len(STAN['bledy']) < 20: STAN['bledy'].append(str(t)[:200])


def _zostalo(): return LIMIT_S - (time.time() - T0)


def _warszawa(): return pd.Timestamp.now(tz='Europe/Warsaw')


# ------------------------------------------------------------------ dane bazowe
def lista_fotmob(ymd):
    o = A._fm_strona(f'https://www.fotmob.com/?date={ymd}', {'l': '/api/data/matches?'}, {'l'})
    out = []
    for lg in ((o.get('l') or {}).get('leagues') or []):
        for m in lg.get('matches') or []:
            st = m.get('status') or {}
            try: t = pd.Timestamp(st.get('utcTime'))
            except Exception: continue
            out.append(dict(mid=str(m['id']), kraj=lg.get('ccode') or '', liga=lg.get('name') or '', liga_id=lg.get('primaryId') or lg.get('id'),
                            ranga=lg.get('internalRank') or 999, h=(m.get('home') or {}).get('name'), a=(m.get('away') or {}).get('name'),
                            h_id=(m.get('home') or {}).get('id'), a_id=(m.get('away') or {}).get('id'), t=t,
                            koniec=bool(st.get('finished')), anul=bool(st.get('cancelled')), start=bool(st.get('started')),
                            wynik=st.get('scoreStr') if st.get('finished') else None, powod=(st.get('reason') or {}).get('short')))
    return out


# wersja 120: FotMob od 16.12.2026 odrzuca wszystkie zapytania o dane (zabezpieczenie przeciw automatom – nie obchodzimy go).
# Lista meczów, statusy i wyniki z otwartego serwisu wyników ESPN (zwykłe zapytanie, bez klucza). Bez teczek i analiz AI –
# szansa typu = kursy rynku (dane 5–14.12, 1502 mecze: ocena drużyn i tak nie była lepsza od samych kursów).
ZRODLO = 'espn'
_ESPN = {}


BEZ_DOGRYWKI = r'Coupe de France|Carabao|EFL Cup|League Cup|EFL Trophy|Community Shield|Trophée des Champions|Supercopa|Supercoppa'   # po remisie od razu karne


def _espn_dzien(ymd):
    if ymd in _ESPN: return _ESPN[ymd]
    out = []
    try:
        import requests
        j = requests.get(f'https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard?dates={ymd}&limit=1000', timeout=40,
                         headers={'User-Agent': 'Mozilla/5.0'}).json()
        for e in j.get('events') or []:
            try:
                c = (e.get('competitions') or [{}])[0]
                dr = {x.get('homeAway'): x for x in c.get('competitors') or []}
                st = (e.get('status') or {}).get('type') or {}; nz = str(st.get('name') or '')
                h, a_ = dr['home']['team'].get('displayName'), dr['away']['team'].get('displayName')
                t = pd.Timestamp(e.get('date'))
                t = t.tz_convert('UTC') if t.tzinfo else t.tz_localize('UTC')
                if not h or not a_: continue
                h, a_ = h.strip(), a_.strip(); liga_ = str(c.get('altGameNote') or '')
                if re.search(r"Women|Femen|Vrouwen|Reina|Frauen|Féminine|Friendly|U-?\d\d|Youth|Reserve|\(W\)", f'{liga_} {h} {a_}', re.I): continue   # bez kobiet, młodzieży, sparingów
                koniec = bool(st.get('completed')) and st.get('state') == 'post'
                dogr = koniec and ('PEN' in nz or 'AET' in nz or 'EXTRA' in nz)
                wynik = None
                if koniec:
                    wynik = f"{dr['home'].get('score')} - {dr['away'].get('score')}"
                    if dogr:      # wersja 122: karne bez dogrywki (np. Puchar Francji) = wynik po 90 min; inaczej remis po 90 min i gole „najwyżej tyle”
                        bez_dogrywki = 'PEN' in nz and re.search(BEZ_DOGRYWKI, liga_, re.I)
                        wynik = f'{wynik} (karne)' if bez_dogrywki else f'remis po 90 min (dogrywka), końcowo {wynik}'
                out.append(dict(mid='e' + str(e.get('id')), kraj='', liga=str(c.get('altGameNote') or '').split(',')[0], liga_id=(e.get('season') or {}).get('slug'), lid=(str(e.get('uid') or '').split('~l:') + [''])[1].split('~')[0],
                                ranga=999, h=h, a=a_, h_id=(dr['home'].get('team') or {}).get('id'), a_id=(dr['away'].get('team') or {}).get('id'), t=t, stad=[str(((c.get('venue') or {}).get('address') or {}).get(k) or '') for k in ('city', 'country')],
                                koniec=koniec, anul=any(x in nz for x in ('POSTPONED', 'CANCEL', 'ABANDON', 'SUSPENDED')),
                                start=st.get('state') in ('in', 'post') and not any(x in nz for x in ('POSTPONED', 'CANCEL')), wynik=wynik, powod=st.get('shortDetail')))
            except Exception: continue
    except Exception as ex: _blad(f'ESPN {ymd}: {type(ex).__name__}: {str(ex)[:80]}')
    _ESPN[ymd] = out
    return out


def lista_espn(d):
    """Mecze, których start wg czasu polskiego wypada w dniu d (RRRR-MM-DD); ESPN dzieli dni wg czasu USA → czytamy też sąsiednie."""
    out = {}
    for x in (-1, 0, 1):
        for m in _espn_dzien((pd.Timestamp(d) + pd.Timedelta(days=x)).strftime('%Y%m%d')):
            if m['t'].tz_convert('Europe/Warsaw').strftime('%Y-%m-%d') == d: out[m['mid']] = m
    return list(out.values())


def _bez_marzy(k):
    try:
        p = {s: 1 / float(v) for s, v in k.items() if v}
        z = sum(p.values()); return {s: v / z for s, v in p.items()} if len(p) == len(k) and z > 0 else None
    except Exception: return None


import przewaga as PR
import archiwum as _AR
import skaner as SKA, lowca as LO


def pinnacle_mecze():
    import pinnacle
    out = []
    for h, a, t, r in pinnacle.oferta('pilka'):
        ml = _bez_marzy({k: (r.get('ml|0') or {}).get(k) for k in ('home', 'draw', 'away')})
        if not ml: continue
        rn = {'1': ml['home'], 'X': ml['draw'], '2': ml['away']}
        for l in ('1.5', '2.5', '3.5'):
            tt = _bez_marzy({k: (r.get(f'tot|0|{l}') or {}).get(k) for k in ('over', 'under')})
            if tt: rn[f'Over {l}'] = tt['over']; rn[f'Under {l}'] = tt['under']
        try:
            tl = {}
            for kl, v in r.items():
                c = kl.split('|')
                if c[0] == 'tot' and len(c) == 3 and c[1] == '0' and v.get('over') and v.get('under'): tl[float(c[2])] = (v['over'], v['under'])
            pm = PR.bez_marzy_moc([r['ml|0'][k] for k in ('home', 'draw', 'away')])          # wersja 127
            for kl, v in PR.rozklad({'1': pm[0], 'X': pm[1], '2': pm[2]}, tl).items(): rn['M:' + kl] = v
        except Exception as e: _blad(f'rozkład: {e}')
        try:          # wersja 132: rozkład wszystkich wyników (do wyceny każdego zakładu z oferty)
            for i_, x_ in enumerate(SKA.dopasuj(r) or []): rn[f'S:{i_}'] = x_
        except Exception as e: _blad(f'siatka: {e}')
        out.append((h, a, pd.Timestamp(t), rn))
    return out


def superbet_1x2():
    try:
        import kursy_pl as K, niespodzianki as N
        ev = K.oferta_superbet(K._sesja())
        return [(k[1], k[2], pd.Timestamp(k[3]).tz_localize('UTC'), dict({z: v[z] for z in ('1', 'X', '2')}, _eid=v.get('eid'), _h=k[1], _a=k[2])) for k, v in N.oferta_superbet_na_zywo(ev).items()]
    except Exception as e: _blad(f'Superbet: {e}'); return []


OFERTY_SB = {}
OFERTY = {}          # mid → {bukmacher: (zakłady na gole i wynik, statystyki)} z tego liczenia


def superbet_mecz(ses, eid, h=None, a=None):
    """Wersja 124: świeże kursy jednego meczu z Superbetu (wszystkie nasze rynki: mecz, podwójna szansa, gole, obie strzelą)."""
    import kursy_pl as K
    r = {}; odds_ = K.rynki_meczu(ses, eid) or []
    if h and a: OFERTY_SB[str(eid)] = LO.oferta_superbetu(odds_, h, a)          # wersja 132: cała oferta (gole, wynik, statystyki)
    for o in odds_:
        try: c = round(float(o.get('price') or 0), 2)
        except Exception: continue
        mn = str(o.get('marketName') or '')
        if c <= 1 or ';' in mn: continue
        r.setdefault(mn, []).append([str(o.get('name') or ''), str(o.get('specialBetValue') or ''), c])
    k = _sb_r([[n, v] for n, v in r.items()])
    if h and a: k = dict({x: v for x, v in _AR.sb_klucze(list(r.items()), h, a).items() if x in KLUCZE_PL}, **k)       # wersja 126: gole drużyn
    return {x: v for x, v in k.items() if x in KLUCZE_PL and isinstance(v, (int, float)) and v > 1.01}


KLUCZE_PL = ('1', 'X', '2', '1X', 'X2', '12', 'Over 1.5', 'Under 1.5', 'Over 2.5', 'Under 2.5', 'Over 3.5', 'Under 3.5', 'BTTS Tak', 'BTTS Nie', 'H o0.5', 'H o1.5', 'A o0.5', 'A o1.5')


def _sb_r(r):
    """Rynki Superbetu z pliku serwera (nazwy polskie) → nasze klucze."""
    out = {}
    for nazwa, kursy in r or []:
        n = str(nazwa).strip().lower()
        for opis, linia, k in kursy:
            o = str(opis).strip().lower()
            if n == 'mecz' and o in ('1', 'x', '2'): out[o.upper()] = k
            elif n == 'podwójna szansa' and o.upper() in ('1X', 'X2', '12'): out[o.upper()] = k
            elif n == 'liczba goli' and linia in ('1.5', '2.5', '3.5'):
                if o.startswith('powyżej'): out[f'Over {linia}'] = k
                elif o.startswith('poniżej'): out[f'Under {linia}'] = k
            elif n == 'obie drużyny strzelą' and o in ('tak', 'nie'): out['BTTS Tak' if o == 'tak' else 'BTTS Nie'] = k
    return out


def kursy_z_plikow():
    """Wersja 97: najnowsze kursy Fortuny i Superbetu z plików serwera (archiwum/kursy/<dzień>_*.json.gz, godziny UTC)
    → {buk: [(h, a, t, {klucz: kurs})]}. Do porównania cen – zawsze najwyższy kurs z polskich firm."""
    import glob as _g
    dz = _warszawa().strftime('%Y-%m-%d'); out = {}
    pliki = sorted(_g.glob(os.path.join(OUT, 'archiwum', 'kursy', f'{dz}_*.json.gz')), key=os.path.getmtime)
    for f in pliki:
        try: d = json.load(gzip.open(f))
        except Exception: continue
        buk = d.get('buk') or ('superbet' if 'superbet' in f else 'fortuna')
        naj = out.setdefault(buk, {})
        for m in d.get('mecze') or []:
            if m.get('sp') != 'pilka': continue
            if 'superbet' in str(buk) and any(str(n_).lower().startswith(('liczba fauli', 'liczba strzałów', 'liczba celnych')) for n_, _ in m.get('r') or [] if ';' not in str(n_)): LO_MECZE_ST.add((m['h'], m['a']))
            k = m.get('k') if isinstance(m.get('k'), dict) else dict({x: v for x, v in _AR.sb_klucze(m.get('r'), m['h'], m['a']).items() if x in KLUCZE_PL}, **_sb_r(m.get('r')))
            k = {x: v for x, v in (k or {}).items() if x in KLUCZE_PL and isinstance(v, (int, float)) and v > 1.01}
            if not k: continue
            try: tt = pd.Timestamp(m['t']).tz_localize('UTC')
            except Exception: continue
            try: k['_t'] = pd.Timestamp(str(m.get('czas') or d.get('czas'))[:16], tz='UTC').timestamp()     # kiedy odczytano kurs
            except Exception: k['_t'] = 0
            naj[(m['h'], m['a'], m['t'])] = (m['h'], m['a'], tt, k)       # nowszy plik nadpisuje starszy
    return {b: list(v.values()) for b, v in out.items()}


LO_MECZE_ST = set()          # (gospodarz, gość) – mecze z kursami na faule/strzały w ostatnich plikach Superbetu


def typy_z_internetu():
    """Wersja 97: dzisiejsze i jutrzejsze typy z internetu (Radar na serwerze + Blogabet) → [(h, a, dzień, wiersz)]."""
    import glob as _g
    teraz = _warszawa(); dni = {teraz.strftime('%Y-%m-%d'), (teraz - pd.Timedelta(days=1)).strftime('%Y-%m-%d')}
    out = []
    for kat in ('radar_typy', 'radar_typy_blogabet'):
        for d in dni:
            f = os.path.join(OUT, 'archiwum', kat, f'{d}.csv.gz')
            if not os.path.exists(f): continue
            try: x = pd.read_csv(f, dtype=str)
            except Exception: continue
            x = x[x.typ.notna() & x.h.notna() & x.a.notna() & (x.sport.isna() | (x.sport == 'pilka'))]
            for r in x.to_dict('records'): out.append(r)
    return out


def _typerzy_meczu(m, typy):
    """Typy z internetu dla meczu m: per typ – serwisy i najlepsi typerzy (Blogabet: wynik i liczba typów z ich historii)."""
    try: import typerzy as TZ
    except Exception: return None
    dz = pd.Timestamp(m['t']).tz_convert('Europe/Warsaw').strftime('%Y-%m-%d')
    th, ta = TZ._tokeny(m['h']), TZ._tokeny(m['a'])
    per = {}
    for r in typy:
        st = str(r.get('start') or '')[:10]
        if st and st != dz: continue
        if not (TZ._tokeny(r['h']) & th or TZ._podobne(r['h'], m['h']) >= 0.8) or not (TZ._tokeny(r['a']) & ta or TZ._podobne(r['a'], m['a']) >= 0.8): continue
        if min(TZ._podobne(r['h'], m['h']), TZ._podobne(r['a'], m['a'])) < 0.6: continue
        k = r['typ']; e = per.setdefault(k, dict(serwisy=set(), typerzy=[]))
        e['serwisy'].add(r['zrodlo'])
        if isinstance(r.get('typer'), str) and r['typer'] not in ('nan', '(serwis)', 'None'):
            y, n = r.get('typer_yield'), r.get('ile_w_rynku') if r['zrodlo'] == 'blogabet' else None
            e['typerzy'].append(f"{r['typer']} ({r['zrodlo']}" + (f", historia {float(y):+.0%} na {int(float(n))} typach" if y not in (None, 'nan') and n not in (None, 'nan') else '') + ')')
    if not per: return None
    return {k: dict(serwisy=sorted(v['serwisy']), ile_serwisow=len(v['serwisy']), typerzy=v['typerzy'][:6]) for k, v in per.items()}


def _dopasuj(m, lista, tol_min=20):
    best = None
    for h, a, t, r in lista:
        if abs((t - m['t']).total_seconds()) > tol_min * 60: continue
        s = min(A._podobne(m['h'], h), A._podobne(m['a'], a))
        if s >= 0.6 and (best is None or s > best[0]): best = (s, r)
    return best[1] if best else None


# ------------------------------------------------------------------ teczka
def _forma(tf, i):
    try:
        out = []
        for g in (tf or [])[i]:
            tt = g.get('tooltipText') or {}
            nasz_dom = (g.get('home') or {}).get('isOurTeam')
            out.append(dict(w=g.get('resultString'), wynik=g.get('score'), rywal=(tt.get('awayTeam') if nasz_dom else tt.get('homeTeam')),
                            dom=bool(nasz_dom), data=str((g.get('date') or {}).get('utcTime') or '')[:10]))
        return out
    except Exception: return []


def _tabela(tab, h_id, a_id):
    """Tabela FotMob: ogólna + (wersja 110) tabela u siebie dla gospodarza, na wyjeździe dla gościa i xG (gdy liga je ma)."""
    try:
        tb = ((tab or {}).get('data') or {}).get('table') or {}
        STAN['tabela_klucze'] = sorted(set(STAN.get('tabela_klucze', [])) | set(tb.keys()))
        wsz = tb.get('all') or []
        def poz(rows, tid):
            for r in rows or []:
                if str(r.get('id')) == str(tid):
                    return dict(poz=r.get('idx'), pkt=r.get('pts'), mecze=r.get('played'), bramki=r.get('scoresStr'),
                                bilans=f"{r.get('wins')}-{r.get('draws')}-{r.get('losses')}")
        def xg(tid):
            for r in tb.get('xg') or []:
                if str(r.get('id')) == str(tid):
                    v = lambda *k: next((r.get(x) for x in k if isinstance(r.get(x), (int, float))), None)
                    return dict(xg=v('xg'), xga=v('xgConceded', 'xga'), xpkt=v('xPoints', 'xpts'), mecze=v('played'), pkt=r.get('pts'))
        if not wsz: return None
        out = dict(h=poz(wsz, h_id), a=poz(wsz, a_id), druzyn=len(wsz))
        if tb.get('home'): out['h_dom'] = poz(tb['home'], h_id)
        if tb.get('away'): out['a_wyj'] = poz(tb['away'], a_id)
        if tb.get('xg'): out['xg_h'], out['xg_a'] = xg(h_id), xg(a_id)
        # wersja 112: cała tabela (siła rywali w formie) i linie: lider, pierwsze miejsce spadkowe (3 spadają)
        out['wszystkie'] = {str(r.get('name') or r.get('shortName')): [r.get('pts'), r.get('played')] for r in wsz if r.get('played')}
        pk = sorted([float(r.get('pts') or 0) for r in wsz], reverse=True)
        out['linie'] = dict(lider=pk[0], spadek=pk[len(pk) - 3] if len(pk) >= 6 else None)
        return out
    except Exception: return None


def teczka(m):
    """Szczegóły meczu z FotMob → zwięzła teczka (to widzi właściciel i Analityk)."""
    o = A._fm_strona(f"https://www.fotmob.com/match/{m['mid']}", {'d': 'matchDetails', 'n': 'matchNews', 't': '/api/data/table?'}, {'d'},
                     czekaj=14, dodatkowo=2.5)
    d = o.get('d')
    if not d: return None
    c = d.get('content') or {}; mf = c.get('matchFacts') or {}; lu = c.get('lineup') or {}
    t = {}
    t['forma_h'] = _forma(mf.get('teamForm'), 0); t['forma_a'] = _forma(mf.get('teamForm'), 1)
    # wersja 98: zmęczenie – dni od ostatniego meczu i liczba meczów w ostatnich 14 dniach (z dat formy)
    try:
        dzien_m = pd.Timestamp(m['t']).tz_convert('Europe/Warsaw').tz_localize(None).normalize()
        for s, f in (('h', t['forma_h']), ('a', t['forma_a'])):
            dd = sorted(pd.Timestamp(g['data']) for g in f if g.get('data'))
            if dd:
                t[f'odpoczynek_{s}'] = dict(dni_od_ostatniego=int((dzien_m - dd[-1]).days),
                                            meczow_w_14_dniach=sum(1 for x in dd if (dzien_m - x).days <= 14))
    except Exception: pass
    t['tabela'] = _tabela(o.get('t'), m['h_id'], m['a_id'])
    for s, k in (('homeTeam', 'braki_h'), ('awayTeam', 'braki_a')):
        b = A.braki_druzyny(lu.get(s)) or {}
        tl = lu.get(s) or {}
        wszyscy = []
        for p in (tl.get('unavailable') or []):
            u = p.get('unavailability') or {}
            wszyscy.append(dict(nazwa=p.get('name'), powod={'injury': 'kontuzja', 'suspension': 'kara'}.get(u.get('type'), u.get('type') or ''),
                                powrot=u.get('expectedReturn') or '', wazny=p.get('name') in [x.get('nazwa') for x in b.get('wazni') or []]))
        t[k] = wszyscy[:10]
    t['sklad'] = lu.get('lineupType')
    h2h = c.get('h2h') or {}
    t['h2h'] = dict(bilans=h2h.get('summary'),
                    ostatnie=[dict(data=str((x.get('time') or {}).get('utcTime') or '')[:10], mecz=f"{(x.get('home') or {}).get('name')} – {(x.get('away') or {}).get('name')}",
                                   wynik=(x.get('status') or {}).get('scoreStr')) for x in (h2h.get('matches') or []) if (x.get('status') or {}).get('finished')][:5])
    ib = mf.get('infoBox') or {}
    t['sedzia'] = (ib.get('Referee') or {}).get('text')
    try:
        st = {s.get('type'): s.get('value') for s in (ib.get('Referee') or {}).get('stats') or []}
        if st.get('yellowCards'): t['sedzia'] += f" (żółte {st['yellowCards']}/mecz)"
    except Exception: pass
    t['stadion'] = (ib.get('Stadium') or {}).get('name')
    t['ciekawostki'] = [x.get('text') for x in (mf.get('insights') or []) if x.get('text')][:8]
    tyt = []
    def zb(x):
        if isinstance(x, dict):
            if isinstance(x.get('title'), str): tyt.append(x['title'])
            for v in x.values(): zb(v)
        elif isinstance(x, list):
            for v in x: zb(v)
    zb(o.get('n')); t['wiadomosci'] = list(dict.fromkeys(tyt))[:8]
    t['czas'] = _warszawa().strftime('%Y-%m-%d %H:%M'); t['w'] = 112
    return t


# ------------------------------------------------------------------ Analityk (jedno zapytanie)
ZASADY = """Jesteś doświadczonym analitykiem piłkarskim. Patrzysz na mecz W CAŁOŚCI: forma i jej jakość (z kim grali), sytuacja
w tabeli i stawka (walka o tytuł, puchary, utrzymanie, nic do grania), braki kadrowe i ich waga, zmęczenie i terminarz, mecze
bezpośrednie, gospodarz/gość, sędzia, wiadomości. Zasady:
- NIE zakładaj, że faworyt wygra. Argument „ma lepszy skład/niższy kurs” bez konkretu z teczki jest zakazany.
- Każdy powód musi wskazywać konkretny fakt z teczki (liczba, nazwisko, wynik, miejsce w tabeli). Nie zmyślaj faktów spoza teczki.
- Jeśli teczka jest uboga, napisz to i daj pewność „niska”.
- Zwróć uwagę na zmęczenie („odpoczynek_h/a”: dni od ostatniego meczu, mecze w 14 dniach) i rotację przed ważnymi meczami.
- Najpierw oceń szanse SAM (szanse_wlasne), dopiero potem spójrz na szanse rynku i wybierz typ.
- „typy_z_internetu” (jeśli są) to tylko tło: typerzy z internetu jako całość przegrywają z bukmacherem; liczy się najwyżej zgoda
  wielu niezależnych serwisów albo typer z długą dodatnią historią. Nie kopiuj ich – oceń, czy ich argument ma oparcie w teczce.
- „twoje_wyniki_w_tej_lidze” – Twoje wcześniejsze typy w tej lidze i ostatnie pomyłki: wyciągnij z nich wnioski (czego nie doceniłeś).
- Typ wybierz z listy dozwolonych. Szukaj tam, gdzie Twoja ocena całości różni się od rynku – ale nie na siłę: jeśli rynek
  dobrze wycenia mecz, wybierz najbardziej prawdopodobny sensowny typ i daj pewność „niska” lub „średnia”.
Odpowiedz WYŁĄCZNIE JSON-em:
{"szanse_wlasne":{"1":0.0,"X":0.0,"2":0.0},"powyzej_2_5":0.0,"obie_strzela":0.0,
 "typ":"<klucz z listy>","szansa_typu":0.0,"pewnosc":"niska|średnia|wysoka",
 "w_skrocie":"<1 zdanie: o co chodzi w tym meczu>",
 "powody":["<3-5 konkretnych powodów z teczki>"],"ryzyka":["<1-3 co może pójść inaczej>"],
 "wynik":"<najbardziej prawdopodobny wynik np. 1:1>"}"""


def _pytaj_lekko(tekst):
    """Darmowy Gemini, najpierw modele lite/flash (duże darmowe limity) – mocniejsze zostają dla Analityka 3-krokowego."""
    stare = AI.dostepne_modele
    try:
        AI.dostepne_modele = lambda: sorted(stare(), key=lambda n: (0 if 'lite' in n else 1 if 'flash' in n else 2, AI._ranga_modelu(n)))
        return AI._pytaj(tekst, temperatura=0.3, maks=3000, jako_json=True, timeout=90)
    finally: AI.dostepne_modele = stare


def analiza(m, liga_wyn=None):
    tk = dict(m.get('teczka') or {})
    if m.get('typerzy'): tk['typy_z_internetu'] = m['typerzy']
    if liga_wyn and liga_wyn.get('n'):
        tk['twoje_wyniki_w_tej_lidze'] = dict(typow=liga_wyn['n'], weszlo=liga_wyn['weszlo'], ostatnie_bledy=liga_wyn['bledy'])
    rn = m.get('rynek') or {}
    lista = {k: TYPY[k] for k in TYPY if k in rn or k in ('1X', 'X2', '12', 'BTTS Tak', 'BTTS Nie')}
    tekst = (ZASADY + f"\n\nMECZ: {m['h']} (gospodarz) – {m['a']} (gość), {NAZWY_KRAJOW.get(m['kraj'], m['kraj'])} – {m['liga']}, "
             f"{m['t'].tz_convert('Europe/Warsaw').strftime('%d.%m %H:%M')}\nTECZKA (FotMob):\n{json.dumps(tk, ensure_ascii=False)[:9000]}\n\n"
             f"SZANSE RYNKU (Pinnacle bez marży – zobacz dopiero po własnej ocenie): {json.dumps({k: round(v, 3) for k, v in rn.items()})}\n"
             f"DOZWOLONE TYPY: {json.dumps(lista, ensure_ascii=False)}")
    txt, model = _pytaj_lekko(tekst)
    if not txt: return None
    try: j = AI._wyciagnij_json(txt)
    except Exception: j = None
    if not isinstance(j, dict) or j.get('typ') not in TYPY: return None
    j['model'] = model; j['czas'] = _warszawa().strftime('%Y-%m-%d %H:%M')
    return j


# ------------------------------------------------------------------ szanse rynku dla typów łączonych
def rynek_typu(rn, k):
    if not rn: return None
    if k in rn: return rn[k]
    if str(k).startswith('SK|'): return SKA.szansa([rn[f'S:{i}'] for i in range(3)], k) if rn.get('S:0') is not None else None      # wersja 132
    if 'M:' + k in rn: return rn['M:' + k]          # wersja 126: szansa z rozkładu wyników (obie strzelą, gole drużyny)
    if k == '1X' and '1' in rn: return rn['1'] + rn['X']
    if k == 'X2' and '2' in rn: return rn['2'] + rn['X']
    if k == '12' and '1' in rn: return rn['1'] + rn['2']
    return None


def trafiony(k, wynik):
    if str(k).startswith('ST|'): return None               # statystyki rozlicza _traf (potrzebna relacja z meczu)
    if str(k).startswith('SK|'):                            # wersja 132: każdy zakład z oferty; po dogrywce tylko, gdy każdy możliwy remis po 90 min daje to samo
        try:
            if str(wynik).startswith('remis po 90'):
                g1, g2 = [int(x) for x in re.findall(r'\d+', str(wynik).split('końcowo')[1])[:2]]; w = {SKA.trafiony(k, d, d) for d in range(min(g1, g2) + 1)}; return w.pop() if len(w) == 1 else None
            g1, g2 = [int(x) for x in re.findall(r'\d+', str(wynik))[:2]]; return SKA.trafiony(k, g1, g2)
        except Exception: return None
    if str(wynik).startswith('remis po 90'):       # wersja 120: dogrywka/karne – w regulaminowym czasie remis, liczba goli nieznana
        w = {'1': False, '2': False, 'X': True, '1X': True, 'X2': True, '12': False}.get(k)
        if w is not None: return w
        try:      # wersja 122: goli po 90 min było najwyżej tyle, co po dogrywce – część zakładów na gole da się rozliczyć na pewno
            g1, g2 = [int(x) for x in re.findall(r'\d+', str(wynik).split('końcowo')[1])[:2]]; s = g1 + g2
            if k.startswith('Under'): return True if s < float(k.split()[1]) else None
            if k.startswith('Over'): return False if s < float(k.split()[1]) else None
            if k in ('BTTS Tak', 'BTTS Nie') and (g1 == 0 or g2 == 0): return k == 'BTTS Nie'
        except Exception: pass
        return None
    try: g1, g2 = [int(x) for x in re.findall(r'\d+', str(wynik))[:2]]
    except Exception: return None
    s = g1 + g2
    return {'1': g1 > g2, 'X': g1 == g2, '2': g2 > g1, '1X': g1 >= g2, 'X2': g2 >= g1, '12': g1 != g2, 'Over 2.5': s > 2, 'Under 2.5': s < 3,
            'Over 1.5': s > 1, 'Under 3.5': s < 4, 'Over 3.5': s > 3, 'Under 1.5': s < 2, 'H o0.5': g1 > 0, 'H o1.5': g1 > 1, 'A o0.5': g2 > 0, 'A o1.5': g2 > 1, 'BTTS Tak': g1 > 0 and g2 > 0, 'BTTS Nie': g1 == 0 or g2 == 0}.get(k)


def _traf(y, r):
    """Wersja 132: rozliczenie opublikowanego typu (także statystyki – z relacji ESPN, pobieranej raz po meczu)."""
    if not str(y['typ']).startswith('ST|'): return trafiony(y['typ'], r.get('wynik'))
    if r.get('st_wynik') is None:
        x = LO.wynik_statystyk(r['mid'])
        if x is not None: r['st_wynik'] = x; y['st_wynik'] = x
    return LO.trafiony_st(y['typ'], r.get('st_wynik'))


# ------------------------------------------------------------------ pliki
def _plik(d): return os.path.join(ARCH, f'{d}.json.gz')


def wczytaj(d):
    try: return json.load(gzip.open(_plik(d)))
    except Exception: return {}


def zapisz(d, rek):
    os.makedirs(ARCH, exist_ok=True)
    with gzip.open(_plik(d), 'wt', encoding='utf-8') as f: json.dump(rek, f, ensure_ascii=False, default=str)


def _priorytet(m):
    k = m['kraj']
    return (KRAJE_NAJPIERW.index(k) if k in KRAJE_NAJPIERW else 50, m['ranga'] if isinstance(m['ranga'], int) else 999, m['t'])


def _model(r): return {k[2:]: v for k, v in (r.get('rynek') or {}).items() if k.startswith('M:')}


def dolacz_oferte(rek, dni, pin, sb, pliki, do_sb=None):
    """Wersja 125: mecze z CAŁEJ oferty Superbetu i Fortuny (także niższe ligi, których nie ma na liście ESPN – 19–22.12 były tam
    22 z 24 meczów z zawyżonym kursem). Zapisujemy tylko te, w których polska firma płaci za dużo. Klucz „s…”. Wyniki z Flashscore."""
    PR.odswiez()
    teraz_u = pd.Timestamp.now(tz='UTC'); teraz_s = time.time()
    znane = [(r['h'], r['a'], pd.Timestamp(r['t']), r) for d in dni for r in rek[d].values() if not str(r['mid']).startswith('s')]
    zrodla = [('superbet', h, a, t, k) for h, a, t, k in sb]
    for buk, L in pliki.items():
        if buk == 'superbet': continue
        zrodla += [(buk, h, a, t, k) for h, a, t, k in L if teraz_s - (k.get('_t') or 0) <= KURS_WIEK_MAX * 60 and all(k.get(x) for x in ('1', 'X', '2'))]
    swieze = {}; n = 0
    plik = {(h_, a_): k_ for h_, a_, t_, k_ in pliki.get('superbet') or []}
    for buk, h, a, t, k in zrodla:
        if t <= teraz_u + pd.Timedelta(minutes=5) or t > teraz_u + pd.Timedelta(hours=26): continue
        if re.search(PR.NIE_TE, f'{h} {a}'): continue
        naj = None
        for ph, pa, pt, rn in pin:
            if abs((pt - t).total_seconds()) > 30 * 60: continue
            s1 = A._podobne(h, ph)
            if s1 < 0.6: continue
            s2 = A._podobne(a, pa)
            if s2 >= 0.6 and s1 + s2 >= 1.5 and (naj is None or s1 + s2 > naj[0]): naj = (s1 + s2, ph, pa, rn)
        if not naj: continue
        n += 1; _, ph, pa, rn = naj
        import pinnacle as _P
        liga = _P.LIGI.get((ph, pa)) or ''
        if re.search(PR.NIE_TE, f'{ph} {pa} {liga}'): continue
        d = t.tz_convert('Europe/Warsaw').strftime('%Y-%m-%d')
        if d not in rek: continue
        kl = f'{ph}|{pa}'; mid = 's' + __import__('hashlib').md5(f'{kl}|{d}'.encode()).hexdigest()[:10]
        if mid not in rek[d] and _dopasuj(dict(h=h, a=a, t=t), znane): continue          # jest na zwykłej liście
        c = {x: k[x] for x in ('1', 'X', '2')}
        wst = PR.nauka(dict(rynek=rn, model=_model(dict(rynek=rn))), 1.75, 2.7, 0.96, {'superbet': plik[(h, a)]}) if buk == 'superbet' and (h, a) in plik else None
        ev_ = max(c[x] * (rn.get(x) or 0) for x in ('1', 'X', '2')) if all(isinstance(c.get(x), (int, float)) for x in ('1', 'X', '2')) else 0
        if mid not in rek[d] and not wst and not PR.warto_sledzic(rn, c) and not (0.97 <= ev_ < 1.45 and d == dni[1]): continue          # wersja 132: skaner całej oferty
        nowy_ = mid not in rek[d] and not wst and not PR.warto_sledzic(rn, c)
        r = rek[d].setdefault(mid, dict(mid=mid, h=h, a=a, t=str(t), liga=liga, kraj='', ranga=999, koniec=False, anul=False, start=False, wynik=None))
        if r.get('start') or r.get('koniec'): continue
        if nowy_: r['_nowy'] = 1
        if mid not in swieze: r['ceny'] = {}; swieze[mid] = 1
        r['rynek'] = rn; r['ceny'][buk] = c
        if buk == 'superbet' and k.get('_eid') and do_sb is not None: r['_wst'] = wst['e'] if wst else 0; do_sb.append((r, k['_eid'], h, a))
        try:       # kursy Betclic/STS/Fortuny z serwera, jeśli świeże
            for b2, v in ((KURSY_VPS.get('md_' + mid) or {}).items()):
                t_k = (v.get('t') if isinstance(v, dict) and v.get('t') else KURSY_VPS_T) or 0
                if teraz_s - t_k <= KURS_WIEK_MAX * 60 and v.get('kursy'):
                    kk = {x: y for x, y in v['kursy'].items() if x in KLUCZE_PL and isinstance(y, (int, float)) and y > 1.01}
                    if kk: r['ceny'][b2] = dict(kk, **(r['ceny'].get(b2) or {}))
        except Exception: pass
        try:
            tz_ = _typerzy_meczu(dict(h=h, a=a, t=t), TYPY_NET)
            if tz_: r['typerzy'] = tz_
        except Exception: pass
    for d in dni:
        for r in rek[d].values(): r.pop('_wst', None)
    for d in dni:      # nieodświeżone w tym liczeniu = brak świeżej ceny; po starcie – wynik
        for mid, r in rek[d].items():
            if not mid.startswith('s'): continue
            if pd.Timestamp(r['t']) <= teraz_u: r['start'] = True
            elif mid not in swieze: r.pop('ceny', None)
    STAN['oferta_pary'] = n; STAN['oferta_mecze'] = len(swieze)
    czek = {d for d in dni for m, r in rek[d].items() if m.startswith('s') and not r.get('koniec') and pd.Timestamp(r['t']) < teraz_u - pd.Timedelta(minutes=110)}
    if czek:
        import flash as FL
        for d in czek:
            W = []
            for w in FL.dzien(d, sporty=dict(mapa={'1': 'pilka'})):
                if w.get('sp') == 'pilka' and w.get('t') and w.get('h') and w.get('a'):
                    W.append((w['h'], w['a'], pd.Timestamp(w['t'].replace('Z', '+00:00')), w))
            for m, r in rek[d].items():
                if not m.startswith('s') or r.get('koniec'): continue
                w = _dopasuj(dict(h=r['h'], a=r['a'], t=pd.Timestamp(r['t'])), W, tol_min=45)
                if not w: continue
                if w.get('koniec') and w.get('gh') is not None:
                    st = str(w.get('stan') or '')
                    # 10 = po dogrywce, 11 = po karnych: w 90 minutach był remis
                    r.update(koniec=True, wynik=f"remis po 90 min (dogrywka), końcowo {w['gh']} - {w['ga']}" if st in ('10', '11') else f"{w['gh']} - {w['ga']}")


def main():
    teraz = _warszawa(); dni = [(teraz - pd.Timedelta(days=1)).strftime('%Y-%m-%d'), teraz.strftime('%Y-%m-%d'),
                                (teraz + pd.Timedelta(days=1)).strftime('%Y-%m-%d')]
    rek = {d: wczytaj(d) for d in dni}
    pin = pinnacle_mecze(); sb = superbet_1x2(); pliki = kursy_z_plikow(); TYPY_NET.extend(typy_z_internetu())
    STAN['pinnacle'] = len(pin); STAN['superbet'] = len(sb); STAN['pliki_pl'] = {b: len(v) for b, v in pliki.items()}; STAN['typy_z_internetu'] = len(TYPY_NET)
    do_sb = []
    for d in dni:
        lst = lista_espn(d) if ZRODLO == 'espn' else lista_fotmob(d.replace('-', ''))
        for m in lst:
            r = rek[d].get(m['mid'])
            if r:      # aktualizacja statusu/wyniku, kursów przed meczem
                r.update(koniec=m['koniec'], anul=m['anul'], start=m['start'], wynik=m['wynik'])
                if m.get('lid'): r['lid'] = m['lid']; r['h_id'] = m.get('h_id'); r['a_id'] = m.get('a_id'); r['stad'] = m.get('stad')
            elif not m['start'] and not m['koniec'] and m['t'] > pd.Timestamp.now(tz='UTC'):
                rn = _dopasuj(m, pin)
                if not rn: continue                       # bez kursów Pinnacle – mecz poza ofertą
                r = dict(m, t=str(m['t']), rynek=rn); rek[d][m['mid']] = r
            else: continue
            if not r.get('koniec') and not r.get('start'):
                rn = _dopasuj(dict(m, t=pd.Timestamp(r['t'])), pin)
                if rn: r['rynek'] = rn
                k = _dopasuj(dict(m, t=pd.Timestamp(r['t'])), sb)
                if k: r['pl'] = dict({x: k[x] for x in ('1', 'X', '2')}, buk='Superbet')
                ceny = {}
                teraz_s = time.time()
                for buk, lst_ in pliki.items():       # wersja 124: kurs z pliku tylko, gdy odczytany przed chwilą (pliki są czytane 2× dziennie)
                    kk = _dopasuj(dict(m, t=pd.Timestamp(r['t'])), lst_, tol_min=30)
                    if kk and teraz_s - (kk.get('_t') or 0) <= KURS_WIEK_MAX * 60: ceny[buk] = {x: y for x, y in kk.items() if x != '_t'}
                if k:
                    ceny['superbet'] = dict(ceny.get('superbet') or {}, **{x: k[x] for x in ('1', 'X', '2')})   # świeży Superbet (1X2 z listy)
                    if k.get('_eid'): do_sb.append((r, k['_eid'], k.get('_h'), k.get('_a')))
                try:    # wersja 102: Fortuna/STS/Betclic z serwera dla typów z ekranu Dziś (kursy_vps.json, klucz md_<mid>)
                    for buk, v in ((KURSY_VPS.get('md_' + str(m['mid'])) or {}).items()):
                        t_k = (v.get('t') if isinstance(v, dict) and v.get('t') else KURSY_VPS_T) or 0
                        if teraz_s - t_k > KURS_WIEK_MAX * 60: continue          # wersja 124: stary kurs = brak kursu (każda firma)
                        if isinstance(v, dict) and v.get('kursy'):
                            kk_ = {x: y for x, y in v['kursy'].items() if x in KLUCZE_PL and isinstance(y, (int, float)) and y > 1.01}
                            if kk_: ceny[buk] = dict(ceny.get(buk) or {}, **kk_)
                except Exception: pass
                if ceny: r['ceny'] = ceny
                else: r.pop('ceny', None)
                try:
                    tz_ = _typerzy_meczu(dict(m, t=pd.Timestamp(r['t'])), TYPY_NET)
                    if tz_: r['typerzy'] = tz_
                except Exception as e: _blad(f"typerzy {m['h']}: {e}")
    try: dolacz_oferte(rek, dni, pin, sb, pliki, do_sb)
    except Exception as e: _blad(f'cała oferta: {type(e).__name__} {e}')
    # wersja 124: PEŁNY ŚWIEŻY ODCZYT SUPERBETU (gole, podwójna szansa) dla meczów, z których może być typ: najpierw typy już pokazane
    # i czekające, potem mecze z szansą typu „pewnego” ≥ 60% albo typu z wyższym kursem 45–57%, od najbliższych.
    try:
        import kursy_pl as _K
        try: _Z = json.load(open(os.path.join(OUT, 'typy_dnia.json')))
        except Exception: _Z = {}
        wazne = {mid for k_ in ('najp', 'wyzsze', 'niesp') for mid in list(_Z.get(k_) or {}) + list(((_Z.get('czeka') or {}).get(k_)) or {})}
        wazne |= {y.get('mid') for kp in list((_Z.get('kupon') or {}).values()) + list((_Z.get('kupon2') or {}).values()) for y in (kp.get('typy') or [])}
        plik_ = {(h_, a_): k_ for h_, a_, t_, k_ in pliki.get('superbet') or []}
        _dzis = {r['mid'] for r in rek[dni[1]].values()}
        ze_stat = LO_MECZE_ST                                        # mecze, dla których Superbet ma dziś faule, strzały itd. (z porannego pliku)
        sb_1x2 = {(k_.get('_h'), k_.get('_a')): k_ for _, _, _, k_ in sb}
        def _waga(x):
            r_ = x[0]; rn = r_.get('rynek') or {}
            if r_['mid'] in wazne: return (0, r_['t'])
            if r_['mid'] in _dzis:                                       # wersja 132: najpierw mecze ze statystykami, potem tam, gdzie kurs 1X2 jest najbliżej uczciwego
                if (x[2], x[3]) in ze_stat and str(r_['mid']).startswith('e'): return (0.3, r_['t'])
                k_ = sb_1x2.get((x[2], x[3])) or {}; ev_ = max([(k_.get(q) or 0) * (rn.get(q) or 0) for q in ('1', 'X', '2')])
                if 0.97 <= ev_ < 1.45: return (0.4, f'{2 - ev_:.4f}')
            if r_['mid'] not in wazne and (x[2], x[3]) in plik_:        # wersja 126: najpierw mecze, w których ostatni pełny plik obiecuje dobry typ
                w_ = PR.nauka(dict(rynek=rn, model=_model(r_)), 1.75, 2.7, 0.96, {'superbet': plik_[(x[2], x[3])]})
                if w_: return (0.5, f"{9 - w_['e']:.4f}")
            if r_['mid'] in wazne: return (0, r_['t'])
            if str(r_['mid']).startswith('s'): return (0.8, r_['t']) if PR.warto_sledzic(rn, (r_.get('ceny') or {}).get('superbet') or {}) else (9, r_['t'])
            p1 = max([rynek_typu(rn, k_) or 0 for k_ in OPCJE_PEWNE] or [0])
            p2 = max([v for v in (rynek_typu(rn, k_) or 0 for k_ in ('1', '2', '12', 'Over 2.5', 'Under 2.5')) if 0.45 <= v <= 0.57] or [0])
            return (1, r_['t']) if (p1 >= NAJP_SZANSA_MIN or p2) else (9, r_['t'])
        kol = sorted([x for x in do_sb if _waga(x)[0] < 9], key=_waga)[:SB_NA_ZYWO_MAX]
        ses_ = _K._sesja(); t_sb = time.time(); n_sb = 0
        for r_, eid, h_, a_ in kol:
            if time.time() - t_sb > 150: break
            try:
                kk = superbet_mecz(ses_, eid, h_, a_)
                if OFERTY_SB.get(str(eid)): OFERTY.setdefault(r_['mid'], {})['superbet'] = OFERTY_SB[str(eid)]
                if kk: r_.setdefault('ceny', {})['superbet'] = kk; n_sb += 1
            except Exception: pass
            time.sleep(0.08)
        STAN['superbet_swieze'] = n_sb; STAN['superbet_kolejka'] = len(kol)
    except Exception as e: _blad(f'Superbet świeże: {e}')
    # kolejka: teczki (najpierw mecze najbliższe i z priorytetowych lig; odświeżenie składu < 2 h przed meczem)
    teraz_u = pd.Timestamp.now(tz='UTC')
    kolejka = []
    for d in dni[1:]:
        for r in rek[d].values():
            t = pd.Timestamp(r['t'])
            if r.get('start') or r.get('koniec') or t < teraz_u or t > teraz_u + pd.Timedelta(hours=30): continue
            stara = r.get('teczka') and r['teczka'].get('sklad') != 'standard' and t - teraz_u < pd.Timedelta(hours=2) and not r.get('odswiezona')
            nowa_wersja = r.get('teczka') and (r['teczka'].get('w') or 0) < 112     # wersja 112: nowe dane (cała tabela) – raz
            if not r.get('teczka') or stara or nowa_wersja: kolejka.append((d, r, bool(stara)))
    if ZRODLO == 'espn': kolejka = []           # wersja 120: teczki były z FotMob
    kolejka.sort(key=lambda x: (_priorytet(dict(x[1], t=pd.Timestamp(x[1]['t']))), ))
    t_tecz = time.time()
    for d, r, odsw in kolejka:
        if time.time() - t_tecz > LIMIT_TECZKI_S or _zostalo() < 6 * 60: break
        try:
            tk = teczka(dict(r, t=pd.Timestamp(r['t'])))
            if tk:
                r['teczka'] = tk; STAN['nowych_teczek'] += 1
                if odsw: r['odswiezona'] = True; r.pop('ai', None)     # potwierdzony skład → nowa analiza
        except Exception as e: _blad(f"teczka {r['h']}: {type(e).__name__}: {e}")
    # wyniki Analityka w każdej lidze (z archiwum) – dostaje je przy kolejnych meczach tej ligi
    WYNIKI_LIG.clear()
    for f in sorted(os.listdir(ARCH))[-45:] if os.path.isdir(ARCH) else []:
        try: dd = json.load(gzip.open(os.path.join(ARCH, f)))
        except Exception: continue
        for r in dd.values():
            k = (r.get('ai') or {}).get('typ')
            if k and r.get('koniec'):
                tr = trafiony(k, r.get('wynik'))
                if tr is not None:
                    w = WYNIKI_LIG.setdefault(r['liga'], dict(n=0, weszlo=0, bledy=[]))
                    w['n'] += 1; w['weszlo'] += int(tr)
                    if not tr: w['bledy'] = (w['bledy'] + [f"{r['h']} – {r['a']}: typ {k}, wynik {r.get('wynik')}"])[-4:]
    # analizy
    do_ai = [r for d in dni[1:] for r in rek[d].values() if r.get('teczka') and not r.get('ai') and not r.get('start') and not r.get('koniec')
             and pd.Timestamp(r['t']) > teraz_u]
    do_ai.sort(key=lambda r: _priorytet(dict(r, t=pd.Timestamp(r['t']))))
    if ZRODLO == 'espn': do_ai = []
    for r in do_ai:
        if _zostalo() < 90: break
        try:
            a = analiza(dict(r, t=pd.Timestamp(r['t'])), WYNIKI_LIG.get(r['liga']))
            if a:
                a['rynek_przy_typie'] = rynek_typu(r.get('rynek'), a['typ']); a['kurs_przy_typie'] = (_najlepsza_cena(r, a['typ']) or (None,))[0]
                r['ai'] = a; STAN['nowych_analiz'] += 1
                if r.get('odswiezona') and not r.get('powiadomiono'):    # nowa analiza po potwierdzonym składzie
                    kk = _karta(r)
                    if kk.get('warto') and kk.get('pewnosc') in ('średnia', 'wysoka'):
                        try:
                            import powiadomienia as PW
                            PW.dodaj_push(f"Skład znany: {kk['h']} – {kk['a']}", f"{kk['opis']} @ {kk['kurs_pl']} ({kk['buk']}) – Analityk {round(kk['szansa'] * 100)}%, rynek {round(kk['szansa_rynku'] * 100)}%. Start {kk['godz']}.", './', tag='md_' + r['mid'])
                            r['powiadomiono'] = True; STAN['powiadomienia'] = STAN.get('powiadomienia', 0) + 1
                        except Exception as e: _blad(f'push: {e}')
            elif AI.STAN.get('przeciazenie') or not AI.dostepne_modele(): break
        except Exception as e: _blad(f"AI {r['h']}: {type(e).__name__}: {e}")
    try:       # wersja 128: historia drużyn przy „obie strzelą” + ciche porównanie ze starą metodą
        import historia as HI
        HI.dolicz(rek, dni[1:], dni[1], _dopasuj, PR.nauka, _model, PR.szansa_nauka, trafiony, _blad); STAN['historia'] = HI.STAN
    except Exception as e:
        _blad(f'historia: {type(e).__name__} {e}')
    try:       # wersja 129: przewidywany przebieg meczu + ciche typy z tą wiedzą
        import przebieg as PB
        PB.dolicz(rek, dni[1:], dni[1], PR.nauka, _model, _blad); STAN['przebieg'] = PB.STANP
    except Exception as e:
        _blad(f'przebieg: {type(e).__name__} {e}')
    try: lowca_typow(rek, dni)
    except Exception as e: _blad(f'łowca: {type(e).__name__} {e}')
    for d in dni: zapisz(d, rek[d])
    try: STAN['przebieg_trafnosc'] = __import__('przebieg').sprawdz(ARCH)
    except Exception as e: _blad(f'przebieg – trafność: {type(e).__name__} {e}')
    eksport(rek, dni)


def _sledzone():
    """{mid: {typy}} i {mid: (lista, dzień)} – typy opublikowane na przyszłe mecze i czekające na drugie sprawdzenie."""
    try: Z = json.load(open(os.path.join(OUT, 'typy_dnia.json')))
    except Exception: Z = {}
    T, L = {}, {}
    for l in ('najp', 'wyzsze', 'niesp'):
        for mid, y in (Z.get(l) or {}).items():
            if y.get('trafiony') is None: T.setdefault(mid, set()).add(y['typ'])
            L[mid] = (l, y.get('data'))
    return T, L, Z


def lowca_typow(rek, dni):
    """Wersja 132: typy z całej oferty (lowca.py). Dokłada kursy STS, Fortuny i Betclic z polskiego serwera, jeśli są świeże."""
    T, L, Z = _sledzone(); teraz_s = time.time(); M = [r for d in dni[1:] for r in rek[d].values() if not r.get('start') and not r.get('koniec') and not r.get('anul')]
    for l, c in (Z.get('czeka') or {}).items():
        for mid, x in c.items(): T.setdefault(mid, set()).add(x.get('typ'))
    vps = [(str(v.get('nazwa') or '').split(' - '), b, v) for e in KURSY_VPS.values() if isinstance(e, dict) for b, v in e.items() if isinstance(v, dict) and v.get('kursy') and teraz_s - (v.get('t') or KURSY_VPS_T or 0) <= KURS_WIEK_MAX * 60]
    for r in M:
        for b, v in (KURSY_VPS.get('md_' + str(r['mid'])) or {}).items():
            if isinstance(v, dict) and v.get('kursy') and teraz_s - (v.get('t') or KURSY_VPS_T or 0) <= KURS_WIEK_MAX * 60: OFERTY.setdefault(r['mid'], {}).setdefault(b, ([(*q, c) for x, c in v['kursy'].items() if isinstance(c, (int, float)) for q in [SKA.z_serwera(x)] if q], {}))
        for nz, b, v in vps:
            if len(nz) == 2 and b not in (OFERTY.get(r['mid']) or {}) and A._podobne(r['h'], nz[0].strip()) >= .8 and A._podobne(r['a'], nz[1].strip()) >= .8:
                OFERTY.setdefault(r['mid'], {})[b] = ([(*q, c) for x, c in v['kursy'].items() if isinstance(c, (int, float)) for q in [SKA.z_serwera(x)] if q], {})
    LO.skanuj(M, OFERTY, T, PR.zwrot)
    for d in dni[1:]:          # mecze dołożone tylko do sprawdzenia oferty, bez żadnego typu – nie zostają w archiwum
        for mid in [m for m, r in rek[d].items() if r.get('_nowy') and not r.get('_kand') and m not in T and m not in L]: rek[d].pop(mid)
        for r in rek[d].values(): r.pop('_nowy', None)
    STAN['lowca'] = dict(LO.STAN)


def _ze_skanera(r, lista):
    """Typ z łowcy na daną listę (wersja 132)."""
    w = (r.get('_kand') or {}).get(lista)
    if not w: return None
    t = _typ_dict(r, w['typ'], w['p'], rynek_typu(r.get('rynek') or {}, w['typ']), w['kurs'], BUK_N.get(w['buk'], w['buk']))
    t.update(min_kurs=round(1 / w['p'] + .005, 2), rodzaj=w['rodzaj'], przewaga=round(w['e'] - 1, 3)); return _domknij(r, t)


BUK_N = {'superbet': 'Superbet', 'fortuna': 'Fortuna', 'sts': 'STS', 'betclic': 'Betclic'}


# wersja 121 (właściciel 18.12: „gram i będę grał w Betclic”): typ ma mieć kurs BETCLIC. Betclic sam płaci 12% podatku od stawki
# (u pozostałych firm bez promocji stawka × 0,88), więc jego kurs 7% poniżej uczciwego i tak jest lepszy niż 3% poniżej gdzie indziej.
BUK_GRACZA = None      # wersja 123 (właściciel 19.12: „bez znaczenia, gdzie postawię – mam mieć typy, które wejdą”): typ NIE jest wiązany z jednym bukmacherem;
                       # kurs = najlepszy z polskich firm (Superbet, Fortuna, STS, Betclic), pokazywany tylko informacyjnie. Ustawienie 'betclic' przywraca tryb z wersji 121/122.
MARZA_GRACZA = 0.93
_JEST_KURS_GRACZA = [False]
KURS_GRACZA_WIEK = 50          # wersja 122: kurs Betclic starszy niż tyle minut nie liczy się wcale
KURS_GRACZA_AWARIA_H = 3       # dopiero po tylu godzinach bez ŻADNEGO kursu Betclic typy liczone są z najlepszego polskiego kursu
NAJP_SZANSA_MIN = 0.60         # wersja 122: „Najpewniejsze” to typ z szansą min. 60% (19.12 rano trafiały tam typy po 49–58%)


def _marza_max(): return MARZA_GRACZA if (BUK_GRACZA and _JEST_KURS_GRACZA[0]) else MARZA_MAX


def _najlepsza_cena(r, k):
    if BUK_GRACZA and _JEST_KURS_GRACZA[0]:
        v = ((r.get('ceny') or {}).get(BUK_GRACZA) or {}).get(k)
        return (v, BUK_N.get(BUK_GRACZA, BUK_GRACZA)) if v else None
    best = None
    for buk, kk in (r.get('ceny') or {}).items():
        v = kk.get(k)
        if v and (best is None or v > best[0]): best = (v, BUK_N.get(buk, buk))
    if not best and k in ('1', 'X', '2') and (r.get('pl') or {}).get(k): best = (r['pl'][k], 'Superbet')
    return best


import boisko as BO


def _za_przeciw(r, k):
    try: return BO.za_przeciw(r.get('teczka'), r['h'], r['a'], k)
    except Exception: return [], []


def _boisko_przeczy(r, k):
    """Wersja 108: analiza boiska (forma, tabela, H2H – bez kursów) wskazuje inną stronę → nie typujemy.
    Gole / obie strzelą: przeczą, gdy forma i H2H wyraźnie mówią co innego (średnia goli)."""
    try:
        T = r.get('teczka')
        if not T: return False
        if k in ('1', '2', 'X', '1X', 'X2'): return BO.potwierdza(T, r['h'], r['a'], k) is False
        if BO.przeczy_golom(T, r['h'], r['a'], k): return True
        x = BO.cechy(T, r['h'], r['a'])
        g = [v for v in (x.get('h_gf5'), x.get('h_ga5'), x.get('a_gf5'), x.get('a_ga5')) if v == v]
        if len(g) < 4: return False
        sr = (x['h_gf5'] + x['a_ga5']) / 2 + (x['a_gf5'] + x['h_ga5']) / 2      # spodziewane gole z formy
        if k in ('Over 2.5', 'Over 1.5', 'BTTS Tak') and sr < (2.0 if k == 'Over 2.5' else 1.5): return True
        if k in ('Under 2.5', 'Under 3.5', 'BTTS Nie') and sr > (3.2 if k == 'Under 2.5' else 3.8): return True
        return False
    except Exception: return False


# wersja 120: historia 13,7 tys. meczów z kursami 7 polskich firm (OddsPortal): przy NAJLEPSZYM polskim kursie typy do 2,0
# wychodzą na zero (−1%…+2%), 2,0–3,2 tracą 3%; przy typowym kursie 3–7%. Dlatego typ tylko, gdy kurs jest najwyżej 3% poniżej uczciwego.
MARZA_MAX = 0.94      # wersja 123: z powrotem 0,94 (jak 6–14.12: Najpewniejsze 81%, Wyższe 58%). Przy 0,97 wygrywał zakład, za który ktoś dobrze płaci, a nie ten z największą szansą
OPCJE_PEWNE = ('1', '2', '1X', 'X2', '12', 'Over 1.5', 'Under 3.5', 'Over 2.5', 'Under 2.5', 'BTTS Tak', 'BTTS Nie')


def _p_ai(a, k):
    s = a.get('szanse_wlasne') or {}
    try:
        p1, px, p2 = float(s['1']), float(s['X']), float(s['2'])
        z = p1 + px + p2; p1, px, p2 = p1 / z, px / z, p2 / z
    except Exception: p1 = px = p2 = None
    o25, bt = a.get('powyzej_2_5'), a.get('obie_strzela')
    m = {'1': p1, 'X': px, '2': p2, '1X': p1 + px if p1 is not None else None, 'X2': p2 + px if p1 is not None else None,
         '12': p1 + p2 if p1 is not None else None, 'Over 2.5': o25, 'Under 2.5': 1 - o25 if isinstance(o25, (int, float)) else None,
         'BTTS Tak': bt, 'BTTS Nie': 1 - bt if isinstance(bt, (int, float)) else None}
    v = m.get(k)
    return float(v) if isinstance(v, (int, float)) and 0 < v < 1 else None


import ocena as OC


def _ocena(r):
    """Wersja 111: jedna ocena meczu – kursy + forma, dom/wyjazd, remisy, gole, tabela, H2H (typer/ocena.py)."""
    k = ('_oc', r.get('mid'))
    if k not in _OC_CACHE:
        _OC_CACHE[k] = OC.szanse(r.get('teczka'), r['h'], r['a'], r.get('rynek') or {})
    return _OC_CACHE[k]
_OC_CACHE = {}


def _szansa(r, k):
    """(szansa po pełnej ocenie, szansa z samych kursów albo None)."""
    pm = rynek_typu(r.get('rynek') or {}, k)
    oc = _ocena(r)
    if oc and k in oc: return oc[k], pm
    return PR.szansa(k, pm), pm          # wersja 125: rynek zaniża faworytów i zawyża outsiderów – korekta z archiwum


def _na_reke(ceny, k):
    """Wersja 125: ile NAPRAWDĘ wraca z 100 zł po podatku i u kogo najwięcej (Betclic sam płaci 12%, reszta potrąca)."""
    v = [(round(100 * kk[k] * PR.zwrot(b_)), BUK_N.get(b_, b_), kk[k]) for b_, kk in (ceny or {}).items() if kk.get(k)]
    if not v: return {}
    z, b, c = max(v); return dict(na_reke=z, na_reke_buk=b, na_reke_kurs=c)


def _typ_dict(r, k, p, pm, kurs, buk):
    return dict(**_na_reke(r.get('ceny'), k), typ=k, szansa=round(p, 3), kurs=kurs, buk=buk, szansa_rynku=round(pm, 3) if pm else None, min_kurs=round(0.95 / p, 2),
                ceny={BUK_N.get(b_, b_): kk[k] for b_, kk in (r.get('ceny') or {}).items() if kk.get(k)})


def _domknij(r, best):
    if best:
        best['opis'] = LO.opis(best['typ'], r['h'], r['a']) if best.get('rodzaj') in ('skaner', 'staty') or str(best['typ'])[:3] in ('SK|', 'ST|') else (TYPY.get(best['typ'], best['typ']) or '').replace('gospodarz', r['h']).replace('gość', r['a'])
        best['trafiony'] = trafiony(best['typ'], r.get('wynik')) if r.get('koniec') else None
        best['ocena_pelna'] = bool(_ocena(r))
        rz = OC.rozklad(r.get('teczka'), r['h'], r['a'], r.get('rynek') or {}, best['typ']) if best['ocena_pelna'] else None
        if rz:          # wersja 113: wyjaśnienie z TEGO SAMEGO modelu, który liczy procent (bez osobnych list za/przeciw)
            best.update(p_kursy=rz['p_kursy'], fakty=rz['fakty'], nie_wliczone=rz['nie_wliczone'], boisko=[], przeciw=[])
        else:
            best['boisko'], best['przeciw'] = _za_przeciw(r, best['typ'])
            best['boisko'], best['przeciw'] = best['boisko'][:4], best['przeciw'][:3]
    return best


def _pewny(r):
    """Wersja 111: JEDEN typ na mecz – najbardziej prawdopodobny sensowny zakład (kurs ≥ 1,25). Szansa = jedna ocena meczu
    (kursy + wszystko o drużynach, typer/ocena.py). Polski kurs nie może być gorszy od uczciwego o więcej niż 6%."""
    best = None
    if str(r.get('mid')).startswith('s'): return None          # mecze z całej oferty służą tylko Wyższym i Niespodziankom
    for k in OPCJE_PEWNE:
        if k.startswith('BTTS'): continue
        p, pm = _szansa(r, k)
        if p is None: continue
        if p < NAJP_SZANSA_MIN: continue
        nc = _najlepsza_cena(r, k)
        if not nc and BUK_GRACZA and _JEST_KURS_GRACZA[0]: continue        # wersja 122: bez kursu Betclic nie ma typu
        kurs, buk = nc if nc else (round(1 / (pm or p), 2), None)
        if kurs < 1.25 or (nc and kurs < _marza_max() / (pm or p)): continue
        if best is None or p > best['szansa']: best = _typ_dict(r, k, p, pm, kurs, buk)
    return _domknij(r, best)


OPCJE_WYZSZE = ('1', '2', 'X', '12', 'Over 2.5', 'Under 2.5', 'BTTS Tak', 'BTTS Nie')
WYZSZE_KURS_MIN, WYZSZE_P_MIN = 1.75, 0.45
WYZSZE_MIN = 5
KUPON_KURS, KUPON2_KURS = (4.5, 7.5), (8.0, 15.0)          # wersja 132: kurs łączny kuponów


def _z_przewaga(r, w):
    t = _typ_dict(r, w['typ'], w['p'], (r.get('rynek') or {}).get(w['typ']), w['kurs'], BUK_N.get(w['buk'], w['buk']))
    t.update(min_kurs=w['min_kurs'], rodzaj='przewaga', przewaga=round(w['e'] - 1, 3), zgoda=w['zgoda'])
    return _domknij(r, t)


def _wyzszy(r):
    """Wersja 111: WYŻSZE KURSY – zakład za min. 1,75 z największą szansą wg pełnej oceny meczu, tylko gdy szansa ≥ 45%.
    Bez zakładów łączonych. Polski kurs nie gorszy od uczciwego o więcej niż 6%."""
    w = PR.nauka(dict(r, model=_model(r)))          # wersja 126: zakład, który według nauki oddaje najwięcej (kurs 1,8–2,6)
    if w:
        t = _typ_dict(r, w['typ'], w['p'], rynek_typu(r.get('rynek') or {}, w['typ']), w['kurs'], BUK_N.get(w['buk'], w['buk']))
        t.update(min_kurs=w['min_kurs'], rodzaj='nauka', przewaga=round(w['e'] - 1, 3), zgoda=w['zgoda']); return _domknij(r, t)
    w = PR.ocen(r, *PR.WYZ)          # wersja 125: najpierw typ na zwycięzcę ze zgodą typerów (kurs 1,6–2,6)
    if w: return _z_przewaga(r, w)
    if str(r.get('mid')).startswith('s'): return None
    best = None
    for k in OPCJE_WYZSZE:
        if k.startswith('BTTS'): continue
        p, pm = _szansa(r, k)
        if p is None: continue
        nc = _najlepsza_cena(r, k)
        if not nc: continue
        kurs, buk = nc
        if kurs < WYZSZE_KURS_MIN or kurs < _marza_max() / (pm or p) or p < WYZSZE_P_MIN: continue
        if best is None or p > best['szansa']: best = _typ_dict(r, k, p, pm, kurs, buk)
    return _domknij(r, best)


NIESP_KURS, NIESP_P_MIN = (2.6, 7.0), 0.28


def _niespodzianka(r):
    """Wersja 114: NIESPODZIANKA – wygrana słabszej drużyny (kurs 2,6–7), gdy pełna ocena meczu daje jej min. 28%
    i wiedza o drużynach podnosi jej szansę ponad to, co wynika z samych kursów. Bez łączonych, bez „źle wycenionych”."""
    oc = _ocena(r); rn = r.get('rynek') or {}
    if not oc or not rn.get('1') or not rn.get('2'): return None
    k = '1' if rn['1'] < rn['2'] else '2'
    p, pm = oc[k], rn[k]
    nc = _najlepsza_cena(r, k)
    if not nc: return None
    kurs, buk = nc
    if not (NIESP_KURS[0] <= kurs <= NIESP_KURS[1]) or p < NIESP_P_MIN or kurs < 0.94 / pm: return None
    rz = OC.rozklad(r.get('teczka'), r['h'], r['a'], rn, k)
    if not rz or rz['p'] < rz['p_kursy']: return None          # wiedza o drużynach nie może obniżać szansy
    best = _typ_dict(r, k, p, pm, kurs, buk)
    return _domknij(r, best)


OKAZJA_KURS, OKAZJA_MIN, OKAZJA_MAX = (1.7, 3.3), 0.04, 0.20


def _okazja(r):
    """Wersja 120: OKAZJA – wygrana jednej z drużyn (bez remisów), kurs 1,7–3,3, gdy JEDEN polski bukmacher płaci min. 4% więcej,
    niż wynika z kursów pozostałych firm (Pinnacle + inne polskie, po zdjęciu marży). Historia OddsPortal 2022–2025, 13,7 tys.
    meczów: 352 takie sytuacje (kurs 1,3–3,2), weszło 51% przy śr. kursie 2,5, +17% / +33% / +15% w trzech sezonach;
    bez LV BET (najczęściej spóźniony, nie zbieramy go) 144 sytuacje, +9%. Szansa = średnia pozostałych firm."""
    rn = r.get('rynek') or {}; ceny = r.get('ceny') or {}
    if not all(rn.get(x) for x in ('1', 'X', '2')): return None
    if BUK_GRACZA and _JEST_KURS_GRACZA[0]:
        # wersja 121: OKAZJA W BETCLIC – Betclic płaci min. 97% uczciwego kursu (zwykle ok. 91%). Historia OddsPortal (13,4 tys. meczów
        # z kursem Betclic, typy 1/2, kurs 1,3–3,2): zwykły typ −4…−9%; przy ≥97% uczciwego 552 typy, weszło 50%, +5% (sezony +2 / +6 / +6%).
        kk = ceny.get(BUK_GRACZA) or {}; best = None
        for k in ('1', '2'):
            kurs = kk.get(k)
            if not kurs or not (1.6 <= kurs <= OKAZJA_KURS[1]): continue
            ps = [rn[k]]
            for b2, k2 in ceny.items():
                if b2 == BUK_GRACZA: continue
                bm = _bez_marzy({x: k2.get(x) for x in ('1', 'X', '2')})
                if bm: ps.append(bm[k])
            if len(ps) < 2: continue
            p = sum(ps) / len(ps); w = kurs * p
            if w < 0.97 or w > 1.20 or kurs * min(ps) < 0.94: continue
            if best is None or w > best[0]: best = (w, k, p, kurs)
        if not best: return None
        w, k, p, kurs = best
        t = _typ_dict(r, k, p, rn[k], kurs, BUK_N.get(BUK_GRACZA))
        t.update(min_kurs=round(0.96 / p, 2), rodzaj='okazja', przewaga=round(w - 1, 3))
        return _domknij(r, t)
    best = None
    for k in ('1', '2'):
        for buk, kk in ceny.items():
            kurs = kk.get(k)
            if not kurs or not (OKAZJA_KURS[0] <= kurs <= OKAZJA_KURS[1]): continue
            ps = [rn[k]]
            for b2, k2 in ceny.items():
                if b2 == buk: continue
                bm = _bez_marzy({x: k2.get(x) for x in ('1', 'X', '2')})
                if bm: ps.append(bm[k])
            if len(ps) < 2: continue                      # Pinnacle + co najmniej jedna inna polska firma
            p = sum(ps) / len(ps); e = kurs * p - 1
            if e < OKAZJA_MIN or e > OKAZJA_MAX or kurs * min(ps) < 0.99: continue      # żadna z pozostałych firm nie może temu przeczyć
            if best is None or e > best[0]: best = (e, k, p, kurs, buk)
    if not best: return None
    e, k, p, kurs, buk = best
    t = _typ_dict(r, k, p, rn[k], kurs, BUK_N.get(buk, buk))
    t.update(min_kurs=round(1.02 / p, 2), rodzaj='okazja', przewaga=round(e, 3))
    return _domknij(r, t)


def _nowa_niesp(r):
    w = PR.ocen(r, *PR.NIE)
    return _z_przewaga(r, w) if w else None


def _karta(r):
    a = r.get('ai') or {}; rn = r.get('rynek') or {}; k = a.get('typ')
    pr = rynek_typu(rn, k) if k else None
    pl = r.get('pl') or {}
    nc = _najlepsza_cena(r, k) if k else None
    kurs_pl, buk = (nc if nc else (None, None))
    ceny_typu = sorted([(BUK_N.get(b_, b_), kk[k]) for b_, kk in (r.get('ceny') or {}).items() if k and kk.get(k)], key=lambda x: -x[1])
    # ostrożnie: połowa różnicy zdań Analityka i rynku, maks. ±5 pkt (darmowe modele bywają zbyt pewne siebie);
    # „Warto” tylko gdy polski kurs nie jest gorszy niż uczciwy kurs rynku o więcej niż 3%
    p_ai = a.get('szansa_typu'); p_mix = (pr + max(-0.10, min(0.10, p_ai - pr)) * 0.5) if (p_ai and pr) else None
    # wersja 99: pewność „niska” = sam Analityk mówi, że rynek dobrze wycenia mecz (brak przewagi) → tylko analiza, nigdy „Warto”
    # (pierwszy dzień 5.12: niska 36 typów, weszło 42%, −32%; średnia 38, weszło 71%, 0%)
    warto = bool(kurs_pl and p_mix and pr and p_mix * kurs_pl >= 1.03 and kurs_pl >= 0.97 / pr and a.get('pewnosc') != 'niska')
    stawka = round(min(0.03, max(0.0, (p_mix * kurs_pl - 1) / (kurs_pl - 1)) * 0.25), 4) if warto else None
    p0 = a.get('rynek_przy_typie')
    clv = round(pr / p0 - 1, 3) if (p0 and pr and (r.get('start') or r.get('koniec'))) else None
    t = pd.Timestamp(r['t']).tz_convert('Europe/Warsaw')
    h, g = r['h'], r['a']
    opis = (TYPY.get(k, k) or '').replace('gospodarz', h).replace('gość', g) if k else None
    return dict(mid=r['mid'], kraj=r['kraj'], kraj_pl=NAZWY_KRAJOW.get(r['kraj'], r['kraj'] or 'Inne'), liga=r['liga'], ranga=r.get('ranga') if isinstance(r.get('ranga'), int) and r.get('ranga') < 900 else 0, godz=t.strftime('%H:%M'),
                data=t.strftime('%Y-%m-%d'), h=h, a=g, wynik=r.get('wynik'), koniec=r.get('koniec'), start=r.get('start'),
                rynek={x: round(v, 3) for x, v in rn.items() if x in ('1', 'X', '2', 'Over 2.5', 'Under 2.5')},
                pl={x: pl.get(x) for x in ('1', 'X', '2') if pl.get(x)}, typ=k, opis=opis, szansa=a.get('szansa_typu'),
                szansa_rynku=round(pr, 3) if pr else None, kurs_uczciwy=round(1 / pr, 2) if pr else None, kurs_pl=kurs_pl,
                pewnosc=a.get('pewnosc'), skrot=a.get('w_skrocie'), powody=a.get('powody'), ryzyka=a.get('ryzyka'), wynik_ai=a.get('wynik'),
                szanse_ai=a.get('szanse_wlasne'), teczka=r.get('teczka'), przeb=r.get('przeb'), trafiony=trafiony(k, r.get('wynik')) if k and r.get('koniec') else None,
                buk=buk, ceny_typu=ceny_typu[:5], warto=warto, stawka=stawka, clv=clv, typerzy=r.get('typerzy'),
                typerzy_typu=(r.get('typerzy') or {}).get(k) if k else None, pewny=_ze_skanera(r, 'najp'), wyzszy=_ze_skanera(r, 'wyzsze'), niesp=_ze_skanera(r, 'niesp'), boisko=BO.szanse(r.get('teczka'), r['h'], r['a']), boisko_gole=BO.szansa_gole(r.get('teczka'), r['h'], r['a']),
                boisko_powody=BO.powody(r.get('teczka'), r['h'], r['a']))


def eksport(rek, dni):
    teraz = _warszawa()
    # wersja 122: typ ma kurs Betclic ALBO go nie ma. Powrót do „najlepszego polskiego kursu” tylko przy dłuższej awarii odczytu Betclic.
    ile_g = sum(1 for d in dni[1:] for r in rek[d].values() if not r.get('start') and (r.get('ceny') or {}).get(BUK_GRACZA))
    try: ost_g = json.load(open(os.path.join(OUT, 'typy_dnia.json'))).get('kurs_gracza_ostatnio')
    except Exception: ost_g = None
    if ile_g: ost_g = teraz.strftime('%Y-%m-%d %H:%M')
    try: awaria = ost_g is not None and (teraz - pd.Timestamp(ost_g, tz='Europe/Warsaw')) > pd.Timedelta(hours=KURS_GRACZA_AWARIA_H)
    except Exception: awaria = False
    _JEST_KURS_GRACZA[0] = bool(BUK_GRACZA) and (ile_g > 0 or (ost_g is not None and not awaria))
    STAN['kursy_gracza'] = ile_g; STAN['kursy_gracza_ostatnio'] = ost_g
    karty = [_karta(r) for d in dni[1:] for r in rek[d].values()
             if not r.get('anul') and pd.Timestamp(r['t']).tz_convert('Europe/Warsaw').strftime('%Y-%m-%d') in dni[1:]]
    karty = list({x['mid']: x for x in karty}.values())
    karty.sort(key=lambda x: (x['data'], x['godz']))
    _, zaj_, Z_ = _sledzone()                  # wersja 132: jeden mecz = najwyżej jedna lista
    for l_, c_ in (Z_.get('czeka') or {}).items():
        for m_ in c_: zaj_.setdefault(m_, (l_, teraz.strftime('%Y-%m-%d')))
    LO.przydziel(karty, zaj_)
    # rozliczenie z archiwum (ostatnie 30 dni)
    roz = []
    for f in sorted(os.listdir(ARCH))[-30:] if os.path.isdir(ARCH) else []:
        try: dd = json.load(gzip.open(os.path.join(ARCH, f)))
        except Exception: continue
        for r in dd.values():
            k = (r.get('ai') or {}).get('typ')
            if not k or not r.get('koniec'): continue
            tr = trafiony(k, r.get('wynik')); pr = rynek_typu(r.get('rynek'), k)
            if tr is None or not pr: continue
            kk = _karta(r); kp = (r['ai'].get('kurs_przy_typie') or kk.get('kurs_pl'))
            roz.append(dict(tr=tr, zysk=(0.95 / pr - 1) if tr else -1, pew=(r.get('ai') or {}).get('pewnosc'),
                            wiecej=(r['ai'].get('szansa_typu') or 0) > pr + 0.03, warto=kk.get('warto'), clv=kk.get('clv'),
                            zysk_pl=((kp - 1) if tr else -1) if kp else None))
    def st(x):
        return dict(n=len(x), weszlo=sum(y['tr'] for y in x) / len(x), roi=sum(y['zysk'] for y in x) / len(x)) if x else dict(n=0)
    wyn = dict(wszystkie=st(roz), wysoka=st([x for x in roz if x['pew'] == 'wysoka']), wiecej_niz_rynek=st([x for x in roz if x['wiecej']]),
               srednia=st([x for x in roz if x['pew'] == 'średnia']), niska=st([x for x in roz if x['pew'] == 'niska']),
               bez_niskiej=st([x for x in roz if x['pew'] in ('średnia', 'wysoka')]),
               warto=st([x for x in roz if x['warto']]))
    c = [x['clv'] for x in roz if x.get('clv') is not None]
    wyn['clv'] = dict(n=len(c), srednio=round(sum(c) / len(c), 4) if c else None,
                      lepiej=round(sum(1 for x in c if x > 0) / len(c), 3) if c else None)      # CLV: czy rynek poszedł w stronę typu
    zp = [x['zysk_pl'] for x in roz if x.get('zysk_pl') is not None and x.get('warto')]
    wyn['warto_po_kursie_pl'] = dict(n=len(zp), roi=round(sum(zp) / len(zp), 4) if zp else None)
    # wersja 100: wyniki JEDNEGO typu na mecz (pewny) – dzień po dniu, przy 10 zł na typ
    dni_w = {}
    for f in sorted(os.listdir(ARCH))[-30:] if os.path.isdir(ARCH) else []:
        try: dd = json.load(gzip.open(os.path.join(ARCH, f)))
        except Exception: continue
        for r in dd.values():
            if not r.get('koniec') or not r.get('ai'): continue
            pw = _pewny(r)
            if not pw or pw['trafiony'] is None: continue
            d_ = pd.Timestamp(r['t']).tz_convert('Europe/Warsaw').strftime('%Y-%m-%d')
            x = dni_w.setdefault(d_, dict(dzien=d_, typow=0, weszlo=0, zl=0.0, lista=[]))
            x['typow'] += 1; x['weszlo'] += int(pw['trafiony']); x['zl'] += 10 * (pw['kurs'] - 1) if pw['trafiony'] else -10
            x['lista'].append(dict(mecz=f"{r['h']} – {r['a']}", typ=pw['opis'], kurs=pw['kurs'], wynik=r.get('wynik'), ok=pw['trafiony'], szansa=pw['szansa']))
    wyniki_dni = sorted(dni_w.values(), key=lambda x: x['dzien'], reverse=True)
    for x in wyniki_dni: x['zl'] = round(x['zl'], 2); x['lista'].sort(key=lambda y: -y['szansa'])
    # „Najpewniejsze” (top 70%+) i Kupon dnia – tylko mecze, które się jeszcze nie zaczęły, z polskim kursem
    teraz_u = pd.Timestamp.now(tz='UTC')
    wolne = [k for k in karty if k.get('pewny') and k['pewny'].get('buk') and not k['start'] and not k['koniec']
             and pd.Timestamp(f"{k['data']} {k['godz']}").tz_localize('Europe/Warsaw') > teraz_u]
    wolne.sort(key=lambda k: -k['pewny']['szansa'])
    najp = [dict(mid=k['mid'], data=k['data'], godz=k['godz'], h=k['h'], a=k['a'], liga=k['liga'], kraj=k['kraj_pl'], **k['pewny']) for k in wolne[:15]]
    kupon = None
    for buk in {x['buk'] for x in najp}:
        z = [x for x in najp if x['buk'] == buk][:2]
        if len(z) == 2:
            s = z[0]['szansa'] * z[1]['szansa']
            if kupon is None or s > kupon['szansa']: kupon = dict(typy=z, buk=buk, kurs=round(z[0]['kurs'] * z[1]['kurs'], 2), szansa=round(s, 3))
    wolne_w = [k for k in karty if k.get('wyzszy') and not k['start'] and not k['koniec']
               and pd.Timestamp(f"{k['data']} {k['godz']}").tz_localize('Europe/Warsaw') > teraz_u
               and not (k.get('pewny') and k['pewny'].get('typ') == k['wyzszy']['typ'])]
    # wersja 110: najpierw typy z najmocniejszą analizą boiska (powody za minus przeciw), potem szansa
    _pz = lambda y: y.get('rodzaj') in ('przewaga', 'nauka', 'skaner', 'staty')
    wolne_w.sort(key=lambda k: (0 if k['wyzszy'].get('rodzaj') in ('nauka', 'skaner', 'staty') else 1 if _pz(k['wyzszy']) else 2, -k['wyzszy'].get('przewaga', 0) if k['wyzszy'].get('rodzaj') in ('nauka', 'skaner', 'staty') else 0, -k['wyzszy']['szansa'] - (0.15 if k['wyzszy'].get('zgoda') else 0)))
    # wersja 125: typy starą regułą (bez przewagi) tylko dopełniają listę do WYZSZE_MIN na dzień
    _il = {}
    for k in wolne_w:
        if _pz(k['wyzszy']): _il[k['data']] = _il.get(k['data'], 0) + 1
    _tmp = []
    for k in wolne_w:
        if not _pz(k['wyzszy']):
            if _il.get(k['data'], 0) >= WYZSZE_MIN: continue
            _il[k['data']] = _il.get(k['data'], 0) + 1
        _tmp.append(k)
    wolne_w = _tmp
    wyzsze = [dict(mid=k['mid'], data=k['data'], godz=k['godz'], h=k['h'], a=k['a'], liga=k['liga'], kraj=k['kraj_pl'], **k['wyzszy']) for k in wolne_w[:20]]
    wolne_n = [k for k in karty if k.get('niesp') and not k['start'] and not k['koniec']
               and pd.Timestamp(f"{k['data']} {k['godz']}").tz_localize('Europe/Warsaw') > teraz_u]
    wolne_n.sort(key=lambda k: -k['niesp']['szansa'] - (0.15 if k['niesp'].get('zgoda') else 0))
    niesp = [dict(mid=k['mid'], data=k['data'], godz=k['godz'], h=k['h'], a=k['a'], liga=k['liga'], kraj=k['kraj_pl'], **k['niesp']) for k in wolne_n[:16]]
    # wersja 112: TYPY DNIA ZAMROŻONE – raz pokazany typ nie zmienia się i nie znika do rozpoczęcia meczu (można układać kupon
    # rano na mecze o 12 i o 20). Nowe typy dochodzą tylko do limitu na dzień. Rozliczenie z dokładnie tych typów.
    plik_z = os.path.join(OUT, 'typy_dnia.json')
    try: Z = json.load(open(plik_z))
    except Exception: Z = {}
    for k_ in ('najp', 'wyzsze', 'kupon', 'niesp'): Z.setdefault(k_, {})
    Z['kurs_gracza_ostatnio'] = STAN.get('kursy_gracza_ostatnio')
    czas_pub = teraz.strftime('%Y-%m-%d %H:%M')
    # wersja 117 (właściciel: „rano na WhatsApp mają być typy już sprawdzone drugi raz”):
    # (1) POCZEKALNIA – nowy typ trafia na listę dopiero, gdy przy kolejnym liczeniu (min. 25 min później) nadal jest typem,
    #     rynek nie odjechał od niego (szansa z kursów nie spadła o więcej niż 2 pkt) i polski kurs nadal jest co najmniej „graj od”.
    # (2) PORANNE SPRAWDZENIE – każde liczenie sprawdza od nowa już opublikowane typy dnia (świeże kursy); na WhatsApp idą tylko te,
    #     które przeszły sprawdzenie w tym samym liczeniu. Typ, który nie przeszedł, zostaje w aplikacji (nie znika), z dopiskiem.
    rmap = {r['mid']: r for d in dni[1:] for r in rek[d].values()}
    def _sprawdz(y, pm0):
        r = rmap.get(y['mid'])
        if not r: return False, 'brak świeżych kursów'
        pm = rynek_typu(r.get('rynek') or {}, y['typ']); nc = _najlepsza_cena(r, y['typ'])
        if not nc: return False, 'brak świeżego kursu u polskich bukmacherów'
        if pm0 and not pm: return False, 'brak świeżych kursów rynku'
        if pm0 and pm < pm0 - 0.02: return False, f'rynek przeciw: szansa z kursów {round(pm0 * 100)}% → {round(pm * 100)}%'
        if y.get('min_kurs') and nc[0] < y['min_kurs'] * 0.99: return False, f'kurs spadł do {nc[0]:.2f} (graj od {y["min_kurs"]:.2f})'
        return True, None
    # wersja 124: KURS TERAZ – przy każdym liczeniu aktualny najlepszy kurs pokazanych typów (typ się nie zmienia, zmienia się tylko cena)
    try:
        hm = teraz.strftime('%H:%M'); buk_klucz = {v: k for k, v in BUK_N.items()}
        for k_ in ('najp', 'wyzsze', 'niesp'):
            for y in Z[k_].values():
                r = rmap.get(y['mid'])
                if not r or r.get('start') or r.get('koniec'): continue
                nc = _najlepsza_cena(r, y['typ'])
                if nc: y.update(kurs_teraz=nc[0], buk_teraz=nc[1], kurs_czas=hm, **_na_reke(r.get('ceny'), y['typ']))
        for kp in list(Z['kupon'].values()) + list((Z.get('kupon2') or {}).values()):
            kt = []
            for y in kp.get('typy') or []:
                r = rmap.get(y['mid'])
                if not r or r.get('start') or r.get('koniec'): kt.append(y.get('kurs_teraz') or y['kurs']); continue
                c = ((r.get('ceny') or {}).get(buk_klucz.get(kp.get('buk'), '')) or {}).get(y['typ'])
                if c: y['kurs_teraz'] = c
                kt.append(y.get('kurs_teraz'))
            if kt and all(kt):
                il = 1.0
                for c in kt: il *= c
                if round(il, 2) != kp.get('kurs_teraz'): kp['kurs_czas'] = hm
                kp['kurs_teraz'] = round(il, 2); kp['na_reke'] = round(100 * il * PR.zwrot(kp.get('buk')))
    except Exception as e: _blad(f'kurs teraz: {e}')
    Z.setdefault('czeka', {})
    t_now = pd.Timestamp(czas_pub)
    for klucz, lista, limit in (('najp', najp, 15), ('wyzsze', wyzsze, 10), ('niesp', niesp, 8)):
        cz = Z['czeka'].setdefault(klucz, {})
        for x in lista:
            if x['mid'] in Z[klucz] or not (x.get('ocena_pelna') or ZRODLO == 'espn'): continue
            il_ = sum(1 for y in Z[klucz].values() if y['data'] == x['data'])
            if il_ >= limit or (klucz == 'wyzsze' and x.get('rodzaj') not in ('nauka', 'skaner', 'staty') and il_ >= WYZSZE_MIN): continue
            c = cz.get(x['mid'])
            # wersja 118 (właściciel: „albo typ jest dobry i jest w aplikacji i w porannym powiadomieniu, albo nie ma go wcale”):
            # typy publikowane tylko na bieżący dzień – poranna paczka od 8:00 (razem z WhatsAppem), wcześniej tylko mecze przed 8:30.
            # Przed 8:00 typ jedynie czeka i jest obserwowany (pierwsze liczenie ok. 6:00) – do aplikacji trafia już sprawdzony dwa razy.
            if x['data'] != czas_pub[:10] or x['mid'] in (Z.get('odrzucone') or {}).get(czas_pub[:10], []):
                continue
            if teraz.hour < 8 and x['godz'] >= '08:30':
                if not c or c.get('typ') != x['typ']: cz[x['mid']] = dict(typ=x['typ'], od=czas_pub, szansa_rynku=x.get('szansa_rynku'))
                continue
            if not c or c.get('typ') != x['typ']:
                cz[x['mid']] = dict(typ=x['typ'], od=czas_pub, szansa_rynku=x.get('szansa_rynku')); continue
            if (t_now - pd.Timestamp(c['od'])).total_seconds() < 25 * 60: continue
            ok, powod = _sprawdz(x, c.get('szansa_rynku'))
            if not ok: cz[x['mid']] = dict(typ=x['typ'], od=czas_pub, szansa_rynku=x.get('szansa_rynku'), odrzucony=powod); continue
            Z[klucz][x['mid']] = dict(x, opublikowano=czas_pub, potwierdzony=f"{c['od'][11:16]} i {czas_pub[11:16]}")
            cz.pop(x['mid'], None)
        Z['czeka'][klucz] = {m: v for m, v in cz.items() if t_now - pd.Timestamp(v['od']) < pd.Timedelta(hours=6)}
    # wersja 118: opublikowany typ już się nie zmienia i nie dostaje dopisków (bez ponownego sprawdzania po publikacji)
    for klucz in ('najp', 'wyzsze', 'niesp'):
        for y in Z[klucz].values(): y.pop('spr', None)
    kart = {k['mid']: k for k in karty}
    rek_mid = {r['mid']: r for d in dni[1:] for r in rek[d].values()}
    rek_dni = {r['mid']: r for d in dni for r in rek[d].values()}
    for klucz in ('najp', 'wyzsze'):          # wersja 113: dopisanie wyjaśnienia do już opublikowanych typów (typ i procent bez zmian)
        for mid, y in Z[klucz].items():
            r = rek_mid.get(mid)
            if 'fakty' in y or not r or not r.get('teczka'): continue
            rz = OC.rozklad(r.get('teczka'), r['h'], r['a'], r.get('rynek') or {}, y['typ'])
            if rz: y.update(p_kursy=round(rz['p_kursy'] + (y['szansa'] - rz['p']), 3), fakty=rz['fakty'], nie_wliczone=rz['nie_wliczone'], boisko=[], przeciw=[])
    def _start(y): return pd.Timestamp(f"{y['data']} {y['godz']}").tz_localize('Europe/Warsaw')
    for klucz in ('najp', 'wyzsze', 'niesp'):
        for mid, y in Z[klucz].items():
            k = kart.get(mid) or rek_dni.get(mid)           # wersja 132: także mecze z wczoraj, które skończyły się po północy
            if k and k.get('koniec') and y.get('trafiony') is None:
                y['trafiony'] = _traf(y, rek_dni.get(mid) or k); y['wynik'] = k.get('wynik')
    # wersja 122: rozliczenie Kuponu dnia (każdy typ osobno + cały kupon: wszedł / nie wszedł)
    rek_wsz = {r['mid']: r for d in dni for r in rek[d].values()}
    for kp in list(Z['kupon'].values()) + list((Z.get('kupon2') or {}).values()):
        try:
            for y in kp.get('typy') or []:
                r = rek_wsz.get(y['mid'])
                if r and r.get('koniec') and y.get('trafiony') is None:
                    y['trafiony'] = _traf(y, r); y['wynik'] = r.get('wynik')
            st_ = [y.get('trafiony') for y in kp.get('typy') or []]
            kp['wszedl'] = False if any(x is False for x in st_) else (True if st_ and all(x is True for x in st_) else None)
        except Exception as e: _blad(f'kupon: {e}')
    dzis_w = teraz.strftime('%Y-%m-%d')
    # wersja 120: KUPON DNIA pod wyższy kurs – 3 typy (2, gdy brak trzech) u JEDNEGO bukmachera, każdy z innego meczu, kurs łączny 5–12.
    # Z historii: typy do ok. 2,2 kosztują najmniej marży, remisy −8,5%, kursy 4–8 −17…−20% na każdym typie. Wybór: najmniej marży
    # (iloczyn kurs × szansa), przy remisie większa szansa. Szansa kuponu = iloczyn szans (uczciwie, zwykle 10–18%).
    import itertools
    # wersja 132: DWA KUPONY z typów dnia (lowca.kupon), każdy u jednego bukmachera, z kursów odczytanych w tym liczeniu. Podatek 12% jest potrącany
    # raz od całego kuponu, a przewaga każdego typu się mnoży – dlatego 2–4 typy z przewagą opłacają się bardziej niż pojedyncze.
    # Większy kupon ma zawsze INNE mecze niż Kupon dnia (od 23.12 w 6 z 10 dni miały wspólne i padały razem); gdy ich brakuje, tego dnia go nie ma.
    Z.setdefault('kupon2', {})
    for klucz_k, ile_t, kmin, kmax in (('kupon', (2, 4), *KUPON_KURS), ('kupon2', (3, 5), *KUPON2_KURS)):
        if teraz.hour < 8 or dzis_w in Z[klucz_k]: continue
        pula = []
        for klucz in ('wyzsze', 'niesp', 'najp'):
            for y in Z[klucz].values():
                if y['data'] != dzis_w or not y.get('buk') or _start(y) <= teraz_u + pd.Timedelta(minutes=20) or y.get('trafiony') is not None or y.get('rodzaj') not in ('skaner', 'staty'): continue
                if y.get('kurs_czas') == teraz.strftime('%H:%M') and y.get('kurs_teraz'): y = dict(y, kurs=y['kurs_teraz'], buk=y.get('buk_teraz') or y['buk'])
                elif y.get('opublikowano') != czas_pub: continue
                if not (1.33 <= y['kurs'] <= 3.5) or y['kurs'] * y['szansa'] < 1.01: continue
                pula.append(dict(y))
        b_ = LO.kupon(pula, ile_t, kmin, kmax, {y['mid'] for y in ((Z['kupon'].get(dzis_w) or {}).get('typy') or [])} if klucz_k == 'kupon2' else ())
        if b_: Z[klucz_k][dzis_w] = dict(typy=b_[3], buk=b_[2], kurs=round(b_[1], 2), szansa=round(b_[0], 3), data=dzis_w, na_reke=round(100 * b_[1] * PR.zwrot(b_[2])), kurs_czas=teraz.strftime('%H:%M'))
    granica = (teraz - pd.Timedelta(days=35)).strftime('%Y-%m-%d')
    for klucz in ('najp', 'wyzsze', 'niesp'): Z[klucz] = {m: y for m, y in Z[klucz].items() if y['data'] >= granica}
    Z['kupon'] = {d_: v for d_, v in Z['kupon'].items() if d_ >= granica}; Z['kupon2'] = {d_: v for d_, v in Z['kupon2'].items() if d_ >= granica}
    # wersja 115: WhatsApp (CallMeBot) – rano typy dnia (od 8:00, gdy lista ma min. 5 typów), wieczorem wyniki (od 23:00)
    try:
        import whatsapp as WA
        if WA.wlaczone():
            wa = Z.setdefault('whatsapp', {})
            dz = lambda k: sorted([y for y in Z[k].values() if y['data'] == dzis_w], key=lambda y: -y['szansa'])
            dz_ok = dz; kup_ok = Z['kupon'].get(dzis_w)     # wersja 118: wszystkie opublikowane typy dnia są już sprawdzone dwa razy
            ile_ = len(dz_ok('najp')) + len(dz_ok('wyzsze')) + len(dz_ok('niesp'))       # wersja 120: bez sztywnego „min. 5 najpewniejszych”
            if teraz.hour >= 8 and wa.get('rano') != dzis_w and (kup_ok or teraz.hour >= 9) and (ile_ >= 4 or (ile_ >= 1 and (teraz.hour, teraz.minute) >= (9, 30))):
                if WA.wyslij(WA.wiadomosc_rano(dzis_w, kup_ok, dz_ok('najp'), dz_ok('wyzsze'), dz_ok('niesp'), Z['kupon2'].get(dzis_w))): wa['rano'] = dzis_w
            if teraz.hour >= 23 and wa.get('wieczor') != dzis_w:
                t_ = WA.wiadomosc_wieczor(dzis_w, dz('najp'), dz('wyzsze'), dz('niesp'), Z['kupon'].get(dzis_w), Z['kupon2'].get(dzis_w))
                if t_ and WA.wyslij(t_): wa['wieczor'] = dzis_w
    except Exception as e: _blad(f'whatsapp: {e}')
    json.dump(Z, open(plik_z, 'w'), ensure_ascii=False, default=str)
    najp = sorted([y for y in Z['najp'].values() if _start(y) > teraz_u], key=lambda y: (y['data'], -y['szansa']))
    wyzsze = sorted([y for y in Z['wyzsze'].values() if _start(y) > teraz_u], key=lambda y: (y['data'], -y['szansa']))
    niesp = sorted([y for y in Z['niesp'].values() if _start(y) > teraz_u], key=lambda y: (y['data'], -y['szansa']))
    wyn_n = dict(typow=0, weszlo=0, zl=0.0, lista=[])
    for y in Z['niesp'].values():
        if y.get('trafiony') is None or (ZRODLO == 'espn' and y.get('rodzaj') not in ('okazja', 'przewaga')): continue
        wyn_n['typow'] += 1; wyn_n['weszlo'] += int(y['trafiony']); wyn_n['zl'] += 10 * (y['kurs'] - 1) if y['trafiony'] else -10
        wyn_n['lista'].append(dict(dzien=y['data'], mecz=f"{y['h']} – {y['a']}", typ=y['opis'], kurs=y['kurs'], wynik=y.get('wynik'), ok=y['trafiony'], szansa=y['szansa']))
    wyn_n['zl'] = round(wyn_n['zl'], 2); wyn_n['lista'] = sorted(wyn_n['lista'], key=lambda y: y['dzien'], reverse=True)[:60]
    kupon = Z['kupon'].get(dzis_w) or Z['kupon'].get((teraz + pd.Timedelta(days=1)).strftime('%Y-%m-%d'))
    # wyniki: dni z zamrożonymi typami liczone z nich, wcześniejsze – jak dotąd
    zdni = {}
    for y in Z['najp'].values():
        if y.get('trafiony') is None: continue
        x = zdni.setdefault(y['data'], dict(dzien=y['data'], typow=0, weszlo=0, zl=0.0, lista=[]))
        x['typow'] += 1; x['weszlo'] += int(y['trafiony']); x['zl'] += 10 * (y['kurs'] - 1) if y['trafiony'] else -10
        x['lista'].append(dict(mecz=f"{y['h']} – {y['a']}", typ=y['opis'], kurs=y['kurs'], wynik=y.get('wynik'), ok=y['trafiony'], szansa=y['szansa']))
    for x in zdni.values(): x['zl'] = round(x['zl'], 2); x['lista'].sort(key=lambda q: -q['szansa'])
    wyniki_dni = sorted([x for x in wyniki_dni if x['dzien'] not in zdni] + list(zdni.values()), key=lambda x: x['dzien'], reverse=True)
    wyn_w = dict(typow=0, weszlo=0, zl=0.0, lista=[])
    for y in Z['wyzsze'].values():
        if y.get('trafiony') is None: continue
        wyn_w['typow'] += 1; wyn_w['weszlo'] += int(y['trafiony']); wyn_w['zl'] += 10 * (y['kurs'] - 1) if y['trafiony'] else -10
        wyn_w['lista'].append(dict(dzien=y['data'], mecz=f"{y['h']} – {y['a']}", typ=y['opis'], kurs=y['kurs'], wynik=y.get('wynik'), ok=y['trafiony'], szansa=y['szansa']))
    wyn_w['zl'] = round(wyn_w['zl'], 2); wyn_w['lista'] = sorted(wyn_w['lista'], key=lambda y: y['dzien'], reverse=True)[:60]
    # wersja 121: KANDYDACI – mecze, dla których serwer ma przeczytać kurs Betclic (maks. 45): typy już pokazane i czekające,
    # potem mecze z najwyższą szansą „pewnego” typu, typu z wyższym kursem i możliwej okazji (start w ciągu 20 h)
    kand, wid = [], set()
    def _kand(mid):
        r = rmap.get(mid)
        if not r or mid in wid or r.get('start') or r.get('koniec') or r.get('anul') or len(kand) >= 45: return
        t = pd.Timestamp(r['t'])
        if t <= teraz_u + pd.Timedelta(minutes=5) or t > teraz_u + pd.Timedelta(hours=20): return
        tw = t.tz_convert('Europe/Warsaw'); wid.add(mid)
        kand.append(dict(mid=mid, h=r['h'], a=r['a'], liga=r.get('liga'), data=tw.strftime('%Y-%m-%d'), godz=tw.strftime('%H:%M')))
    for klucz in ('najp', 'wyzsze', 'niesp'):
        for mid in list(Z[klucz]) + list((Z.get('czeka') or {}).get(klucz) or {}): _kand(mid)
    def _naj(r, opcje, lo, hi):
        v = [rynek_typu(r.get('rynek') or {}, k) for k in opcje]
        v = [x for x in v if x and lo <= x <= hi]
        return max(v) if v else 0
    wsz = [r for r in rmap.values() if r.get('rynek')]
    for opcje, lo, hi, ile in ((OPCJE_PEWNE, 0.60, 0.745, 18), (('1', '2', '12', 'Over 2.5', 'Under 2.5'), 0.45, 0.535, 12), (('1', '2'), 0.30, 0.60, 15)):
        n0 = len(kand)
        for r in sorted(wsz, key=lambda r: -_naj(r, opcje, lo, hi)):
            if len(kand) - n0 >= ile or not _naj(r, opcje, lo, hi): break
            _kand(r['mid'])
    out = dict(czas=teraz.strftime('%Y-%m-%d %H:%M'), mecze=karty, wyniki=wyn, najpewniejsze=najp, wyzsze=wyzsze, wyniki_wyzsze=wyn_w, niespodzianki=niesp, wyniki_niesp=wyn_n, kupon_dnia=kupon, kupon_duzy=Z['kupon2'].get(dzis_w), kandydaci=kand, bukmacher=BUK_N.get(BUK_GRACZA) if _JEST_KURS_GRACZA[0] else None, wyniki_dni=wyniki_dni[:14],
               stan=dict(STAN, ai_model=AI.STAN.get('model'), przegladarka_s=round(A._PW.get('czas', 0)), meczow=len(karty),
                         z_analiza=sum(1 for x in karty if x['typ'])))
    with open(os.path.join(OUT, 'mecze_dnia.json'), 'w', encoding='utf-8') as f: json.dump(out, f, ensure_ascii=False, default=str)
    print(f"Mecze dnia: {len(karty)} meczów, z analizą {out['stan']['z_analiza']}; nowe teczki {STAN['nowych_teczek']}, nowe analizy {STAN['nowych_analiz']}; "
          f"rozliczone {wyn['wszystkie'].get('n')}; błędy {STAN['bledy'][:3]}")


if __name__ == '__main__':
    main()
