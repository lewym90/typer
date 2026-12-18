"""Kursy polskich bukmacherów – Superbet (publiczna oferta, bez logowania).
Pozostali (Betclic, STS, Fortuna) blokują serwery spoza Polski – test 30.09: 403/Cloudflare/Geoblock.

Działa jako osobny krok workflow (błąd tutaj nie dotyka reszty programu):
1. pobiera ofertę przedmeczową Superbetu (jedno zapytanie, cała oferta),
2. dopasowuje mecze z naszych list (piłka, tenis, walki) po nazwach i godzinie,
3. dla dopasowanych meczów piłki pobiera wszystkie rynki meczu,
4. dopisuje do każdego typu pole  kursy_pl = {"Superbet": kurs}  w dzis.json i inne.json,
5. zapisuje szczegóły w docs/data/kursy_pl.json (także diagnostykę: nazwy rynków, niedopasowane mecze).
Częstotliwość: po każdym pełnym liczeniu (ok. 7:10), przy push / ręcznym uruchomieniu i co ok. 2 godziny."""
import os, re, json, time, unicodedata, difflib, datetime as dt
from zoneinfo import ZoneInfo

OUT = os.path.join(os.path.dirname(__file__), '..', 'docs', 'data')
TZ = ZoneInfo('Europe/Warsaw')
LIMIT_CZASU = 200
TIMEOUT = 25
CO_ILE_MIN = 115
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
      'Chrome/128.0.0.0 Safari/537.36')
SB = 'https://production-superbet-offer-pl.freetls.fastly.net/v2/pl-PL'
START = time.time()
DIAG = dict(bledy=[], rynki_przyklad={}, niedopasowane=[], sporty={}, czas_offset=[])

# ---------------------------------------------------------------- nazwy
TLUMACZ = {'munich': 'monachium', 'cologne': 'kolonia', 'koln': 'kolonia', 'milan': 'mediolan', 'lisbon': 'lizbona',
           'prague': 'praga', 'belgrade': 'belgrad', 'copenhagen': 'kopenhaga', 'moscow': 'moskwa', 'bucharest': 'bukareszt',
           'kyiv': 'kijow', 'kiev': 'kijow', 'athens': 'ateny', 'warsaw': 'warszawa', 'rome': 'rzym', 'turin': 'turyn',
           'seville': 'sewilla', 'naples': 'neapol', 'florence': 'florencja', 'genoa': 'genua', 'vienna': 'wieden',
           'zurich': 'zurych', 'brussels': 'bruksela', 'saint': 'st', 'united': 'utd'}
STOP = {'fc', 'cf', 'sc', 'afc', 'ac', 'cd', 'ssc', 'sv', 'fk', 'sk', 'if', 'bk', 'club', 'de', 'the', 'and', 'of',
        'calcio', 'kv', 'kaa', 'krc', 'rsc', 'vfb', 'vfl', 'tsg', 'rb', 'as', 'us', 'ud', 'sd', 'rcd', 'ca', 'nk', 'hnk',
        'gnk', 'cfr', 'ks', 'mks', 'gks', 'sa', 'spa', 'ssd'}

def _bez_ogonkow(s):
    s = str(s or '').replace('ł', 'l').replace('Ł', 'L')
    return unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()

def tokeny(s):
    s = _bez_ogonkow(s).lower()
    s = re.sub(r'\((w|z|k|f|kob\.?|women)\)', ' kobiety ', s)
    t = re.findall(r'[a-z0-9]+', s)
    return [TLUMACZ.get(x, x) for x in t if x not in STOP and (len(x) > 1 or x.isdigit())]

def podobne(a, b):
    """0..1 – jak bardzo nazwy są podobne (tokeny + sekwencja znaków)."""
    ta, tb = tokeny(a), tokeny(b)
    if not ta or not tb: return 0.0
    sa, sb = set(ta), set(tb)
    wspolne = sum(1 for x in sa if x in sb or any(len(x) >= 4 and len(y) >= 4 and (x.startswith(y) or y.startswith(x)) for y in sb))
    tok = wspolne / min(len(sa), len(sb))
    seq = difflib.SequenceMatcher(None, ' '.join(ta), ' '.join(tb)).ratio()
    return max(tok * 0.9 + seq * 0.1, seq)

def warianty(nazwa):
    w = [nazwa]
    try:
        from nazwy import pl
        p = pl(nazwa)
        if p and p != nazwa: w.append(p)
    except Exception: pass
    return w

def podobne_w(nasza, ich): return max(podobne(v, ich) for v in warianty(nasza))

# ---------------------------------------------------------------- sieć
def _sesja():
    import requests
    s = requests.Session()
    s.headers.update({'User-Agent': UA, 'Accept-Language': 'pl-PL,pl;q=0.9', 'Accept': 'application/json, text/plain, */*'})
    return s

def _json(ses, url):
    r = ses.get(url, timeout=TIMEOUT)
    r.raise_for_status()
    j = r.json()
    if isinstance(j, dict) and j.get('error'): raise ValueError(f'błąd w odpowiedzi: {str(j.get("error"))[:80]}')
    return j

# ---------------------------------------------------------------- Superbet
def _czas_sb(e):
    """Czas meczu. utcDate, jeśli jest; inaczej matchDate (przy dopasowaniu sprawdzamy odczyt UTC i polski)."""
    for k in ('utcDate', 'matchDate'):
        v = e.get(k)
        if v:
            try: return dt.datetime.fromisoformat(str(v).replace('Z', '').replace('T', ' ')[:19]).replace(tzinfo=dt.timezone.utc)
            except Exception: pass
    ms = e.get('unixDateMillis')
    if ms: return dt.datetime.fromtimestamp(int(ms) / 1000, dt.timezone.utc)
    return None

def _strony(e):
    n = str(e.get('matchName') or '')
    cz = re.split(r'\s*·\s*|\s+-\s+|\s+–\s+|\s+vs\.?\s+', n)
    return (cz[0].strip(), cz[1].strip()) if len(cz) >= 2 else (n, '')

def oferta_superbet(ses):
    dzien = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d')
    j = _json(ses, f'{SB}/events/by-date?currentStatus=active&offerState=prematch&startDate={dzien}%2000:00:00')
    ev = j.get('data') or []
    for e in ev:
        sp = str(e.get('sportId')); d = DIAG['sporty'].setdefault(sp, dict(n=0, przyklad=[]))
        d['n'] += 1
        if len(d['przyklad']) < 3: d['przyklad'].append(str(e.get('matchName'))[:60])
    if ev: DIAG['pola_zdarzenia'] = sorted(ev[0].keys())[:40]; DIAG['przyklad_glowne'] = (ev[0].get('odds') or [])[:3]
    return ev

def rynki_meczu(ses, event_id):
    j = _json(ses, f'{SB}/events/{event_id}')
    d = j.get('data')
    d = d[0] if isinstance(d, list) and d else d
    return (d or {}).get('odds') or []

# ---------------------------------------------------------------- dopasowanie
def _utc_nasz(start):
    t = dt.datetime.strptime(str(start)[:16], '%Y-%m-%d %H:%M').replace(tzinfo=TZ)
    return t.astimezone(dt.timezone.utc)

def dopasuj(nasz, oferta, tol_min, zamiana):
    """nasz = dict(h, a, start). Zwraca (event, odwrócone, wynik, odczyt_czasu) albo None."""
    try: t0 = _utc_nasz(nasz['start'])
    except Exception: return None
    best = None
    for e in oferta:
        t = _czas_sb(e)
        if t is None: continue
        dts = [abs((t - t0).total_seconds()) / 60,
               abs((t.replace(tzinfo=TZ).astimezone(dt.timezone.utc) - t0).total_seconds()) / 60]
        dmin = min(dts)
        if dmin > tol_min: continue
        h, a = _strony(e)
        s1 = min(podobne_w(nasz['h'], h), podobne_w(nasz['a'], a))
        s2 = min(podobne_w(nasz['h'], a), podobne_w(nasz['a'], h)) if zamiana else 0
        s, odwr = (s1, False) if s1 >= s2 else (s2, True)
        if s < 0.55: continue
        wynik = s - dmin / (tol_min * 20)
        if best is None or wynik > best[2]: best = (e, odwr, wynik, dts.index(dmin))
    return best

# ---------------------------------------------------------------- rynki -> nasze klucze
def _linia(o):
    for v in (o.get('specialBetValue'), o.get('name'), o.get('marketName')):
        m = re.search(r'(\d+[.,]5)', str(v or ''))
        if m: return m.group(1).replace(',', '.')
    return None

def _ou(nazwa):
    n = _bez_ogonkow(nazwa).lower().strip()
    if n.startswith('+') or 'powyzej' in n or 'over' in n or n.startswith('wiecej'): return 'Over'
    if n.startswith('-') or 'ponizej' in n or 'under' in n or n.startswith('mniej'): return 'Under'
    return None

def _cena(o):
    try: c = float(o.get('price') or 0)
    except Exception: return None
    return c if c > 1.0 and str(o.get('status', 'active')).lower() in ('active', '', 'none', '1') else None

def _strona(nazwa, druzyny):
    """'H' / 'A' – której drużynie (wg nazw Superbetu: gospodarz·gość) odpowiada tekst; None gdy niepewne."""
    if not druzyny or len(druzyny) < 2: return None
    ph, pa = podobne(nazwa, druzyny[0]), podobne(nazwa, druzyny[1])
    if max(ph, pa) < 0.6 or abs(ph - pa) < 0.1: return None
    return 'H' if ph > pa else 'A'

def klucze_pilka(odds, glowne, druzyny=None):
    """Kursy Superbetu w naszym zapisie kluczy (piłka). glowne = kursy 1/X/2 z oferty dnia.
    druzyny = (gospodarz, gość) w nazewnictwie Superbetu – do goli drużyn, handicapu i „Mecz & liczba goli”.
    Nazwy rynków sprawdzone na prawdziwej ofercie 01.10: „Liczba goli”, „<Drużyna> - liczba goli”, „Handicap” („Drużyna (-1.5)”),
    „Mecz & liczba goli (2.5)” („Drużyna & powyżej 2.5”, „remis & poniżej 2.5”), „Obie drużyny strzelą gola & powyżej 2.5 gola”."""
    k = {}
    for o in glowne or []:
        n = str(o.get('name') or o.get('code') or '').upper(); c = _cena(o)
        if n in ('1', 'X', '2') and c: k.setdefault(n, c)
    for o in odds:
        c = _cena(o)
        if not c: continue
        rn_oryg = str(o.get('marketName') or '')
        if ';' in rn_oryg: continue          # kombinacje (bet builder) – pomijamy
        rn = _bez_ogonkow(rn_oryg).lower().strip(); nz = str(o.get('name') or o.get('code') or '').strip()
        nzl = _bez_ogonkow(nz).lower()
        if any(x in rn for x in ('polow', 'pol.', 'rzut', 'kartk', 'korner', 'rozn', 'faul', 'spalon', 'minut', 'strzal',
                                 'zawodnik', 'gracz', 'dogrywk', 'karn', '15 min', '10 min', 'przedzial', 'multiwynik')): continue
        if rn in ('mecz', '1x2', 'wynik meczu', 'koncowy wynik', 'zwyciezca meczu', 'wynik', 'rezultat meczu') and nz.upper() in ('1', 'X', '2'):
            k.setdefault(nz.upper(), c)
        elif rn == 'podwojna szansa' and nz.upper().replace(' ', '') in ('1X', 'X2', '12'):
            k.setdefault(nz.upper().replace(' ', ''), c)
        elif rn in ('obie druzyny strzela', 'obie druzyny strzela gola', 'gg/ng', 'btts'):
            if nzl in ('tak', 'gg', 'yes'): k.setdefault('BTTS Tak', c)
            elif nzl in ('nie', 'ng', 'no'): k.setdefault('BTTS Nie', c)
        elif rn in ('liczba goli', 'suma goli', 'gole powyzej/ponizej', 'powyzej/ponizej'):       # tylko cały mecz
            ou, ln = _ou(nz), _linia(o)
            if ou and ln: k.setdefault(f'{ou} {ln}', c)
        elif rn.endswith(' - liczba goli'):                                   # gole jednej drużyny
            st, ou, ln = _strona(rn_oryg[:-len(' - liczba goli')], druzyny), _ou(nz), _linia(o)
            if st and ou == 'Over' and ln: k.setdefault(f'{st} o{ln}', c)
        elif rn == 'handicap':                                                # „Drużyna (-1.5)”
            m = re.fullmatch(r'(.+?)\s*\(\s*(-\d+[.,]5)\s*\)', nz)
            if m:
                st = _strona(m.group(1), druzyny)
                if st: k.setdefault(f"{st} {m.group(2).replace(',', '.')}", c)
        elif re.fullmatch(r'mecz & liczba goli \(\d[.,]5\)', rn):            # „Drużyna & powyżej 1.5”, „remis & poniżej 2.5”
            m = re.fullmatch(r'(.+?)\s*&\s*(powyzej|ponizej)\s*(\d)[.,]5', nzl)
            if m:
                kto, ou, ln = m.group(1).strip(), 'o' if m.group(2) == 'powyzej' else 'u', m.group(3) + '.5'
                if kto == 'remis': k.setdefault(f'X & {ou}{ln}', c)
                else:
                    st = _strona(nz.split('&')[0], druzyny)
                    if st: k.setdefault(f"{'1' if st == 'H' else '2'} & {ou}{ln}", c)
        elif rn == 'obie druzyny strzela gola & powyzej 2.5 gola' and nzl == 'tak':
            k.setdefault('BTTS & o2.5', c)
    return k

def klucze_duel(glowne, odwr):
    """Tenis / walki: zwycięzca. '1' = pierwszy w nazwie meczu u Superbetu."""
    k = {}
    for o in glowne or []:
        n = str(o.get('name') or o.get('code') or '').upper(); c = _cena(o)
        if not c: continue
        if n == '1': k.setdefault('B' if odwr else 'A', c)
        elif n == '2': k.setdefault('A' if odwr else 'B', c)
        elif n == 'X': k.setdefault('D', c)
    return k

def klucze_tenis(odds, glowne, odwr, bo, A_B=('', '')):
    """Tenis: zwycięzca, min. 1 set, handicap setowy, dokładny wynik w setach, liczba setów.
    Nazwy rynków sprawdzone 01.10: „X wygra seta” (Tak/Nie), „Handicap setowy” („Zawodnik (-1.5)”), „Dokładny wynik” (2:0… od
    pierwszego zawodnika u Superbetu), „Liczba setów” (cały mecz; „<Zawodnik> liczba setów” to sety jednego gracza – pomijane)."""
    k = klucze_duel(glowne, odwr)
    def kto(tekst):
        pa, pb = podobne(tekst, A_B[0]), podobne(tekst, A_B[1])
        return None if max(pa, pb) < 0.6 or abs(pa - pb) < 0.1 else ('A' if pa > pb else 'B')
    for o in odds:
        c = _cena(o)
        if not c: continue
        if ';' in str(o.get('marketName') or ''): continue          # kombinacje – pomijamy
        rn_oryg = str(o.get('marketName') or '').strip()
        rn = _bez_ogonkow(rn_oryg).lower(); nz = str(o.get('name') or '').strip()
        mw = re.fullmatch(r'(.+?) wygra seta', rn_oryg)
        if mw:
            if _bez_ogonkow(nz).lower() == 'tak':                        # „X wygra seta – Tak” = min. 1 set
                g = kto(mw.group(1))
                if g: k.setdefault(g + ' min. 1 set', c)
            continue
        if rn in ('handicap setowy', 'handicap setow'):
            m = re.fullmatch(r'(.+?)\s*\(\s*([+-]?\d+[.,]5)\s*\)', nz)
            if m:
                g, ln = kto(m.group(1)), float(m.group(2).replace(',', '.'))
                if g and ln < 0: k.setdefault(f'{g} {ln:g}', c)
                elif g and ln == 1.5 and int(bo or 3) == 3: k.setdefault(g + ' min. 1 set', c)
            continue
        m = re.fullmatch(r'(\d)\s*[:\-]\s*(\d)', nz)
        if m and rn in ('dokladny wynik', 'dokladny wynik w setach', 'wynik w setach', 'dokladny wynik setowy'):
            x, y = int(m.group(1)), int(m.group(2))
            gp, gd = ('B', 'A') if odwr else ('A', 'B')      # gp = pierwszy u Superbetu
            kl = f'{gp} {x}:{y}' if x > y else f'{gd} {y}:{x}'
            k.setdefault(kl, c)
            if int(bo or 3) == 3 and {x, y} == {2, 0}: k.setdefault(kl.split()[0] + ' -1.5', c)
        elif rn in ('liczba setow', 'suma setow', 'liczba setow w meczu'):
            ou, ln = _ou(nz), _linia(o)
            if ou and ln: k.setdefault(f"{'Ponad' if ou == 'Over' else 'Poniżej'} {ln} seta", c)
    return k

def _zapisz_przyklad(event, odds):
    if len(DIAG['rynki_przyklad']) >= 5: return
    rynki = {}
    for o in odds:
        r = str(o.get('marketName'))
        if ';' in r: continue
        if r not in rynki and len(rynki) < 90: rynki[r] = []
        if r in rynki and len(rynki[r]) < 4: rynki[r].append(f"{o.get('name')}|{o.get('specialBetValue', '')}|{o.get('price')}")
    DIAG['rynki_przyklad'][str(event.get('matchName'))[:60]] = rynki

# ---------------------------------------------------------------- nasze mecze
def kandydaci_gracza():
    """Wersja 121: mecze-kandydaci z mecze_dnia.json (lista „kandydaci”) – serwer czyta dla nich TYLKO kursy Betclic
    (zwykłe zapytania, bez przeglądarki), bo właściciel gra w Betclic i typ ma mieć kurs Betclic."""
    wyn = []
    try:
        d = json.load(open(os.path.join(OUT, 'mecze_dnia.json')))
        for m in (d.get('kandydaci') or [])[:45]:
            if m.get('mid') and m.get('h'): wyn.append(('pilka', 'md_' + str(m['mid']), m['h'], m['a'], f"{m['data']} {m['godz']}", 0))
    except Exception: pass
    return wyn


def nasze_mecze(z_listy=False):
    """[(sport, event_id, h, a, start, bo)] z dzis.json (piłka) i inne.json (tenis, walki);
    z_listy=True (serwer) – także z lista_vps.json (lista wysłana na serwer w trakcie liczenia, zanim dzis/inne trafią do repozytorium)."""
    wyn = {}
    if z_listy:
        try:
            for m in (json.load(open(os.path.join(OUT, 'lista_vps.json'))).get('mecze') or []):
                if isinstance(m, list) and len(m) >= 6: wyn[m[1]] = tuple(m[:6])
        except Exception: pass
    try:
        d = json.load(open(os.path.join(OUT, 'dzis.json')))
        for m in (d.get('pewne') or []) + (d.get('mecze') or []):
            if m.get('event_id') and m.get('gospodarz'):
                wyn[m['event_id']] = ('pilka', m['event_id'], m['gospodarz'], m['gosc'], m['start'], 0)
    except Exception as e: DIAG['bledy'].append(f'dzis.json: {e}')
    try:
        d = json.load(open(os.path.join(OUT, 'inne.json')))
        for sp in ('tenis', 'walki'):
            for m in ((d.get(sp) or {}).get('mecze') or []):
                if m.get('event_id') and m.get('a'):
                    wyn[m['event_id']] = (sp, m['event_id'], m['a'], m['b'], m['start'], m.get('bo') or 3)
    except Exception as e: DIAG['bledy'].append(f'inne.json: {e}')
    try:   # wersja 102: typy z ekranu Dziś (Najpewniejsze, Kupon dnia) – serwer czyta dla nich kursy Fortuny, STS i Betclic
        d = json.load(open(os.path.join(OUT, 'mecze_dnia.json')))
        lst = list(d.get('najpewniejsze') or []) + list((d.get('kupon_dnia') or {}).get('typy') or [])
        for m in lst[:20]:
            if m.get('mid') and m.get('h'):
                wyn['md_' + str(m['mid'])] = ('pilka', 'md_' + str(m['mid']), m['h'], m['a'], f"{m['data']} {m['godz']}", 0)
    except Exception as e: DIAG['bledy'].append(f'mecze_dnia.json: {e}')
    try:   # wersja 103: Wysokie kursy (Niespodzianki) – serwer sprawdza dla nich aktualne kursy Fortuny, STS i Betclic
        d = json.load(open(os.path.join(OUT, 'niespodzianki.json')))
        for x in (d.get('typy') or [])[:10]:
            if x.get('gospodarz') and x.get('start'):
                import hashlib
                k = 'n_' + hashlib.md5(f"{x['gospodarz']}|{x['gosc']}|{x['start']}".encode()).hexdigest()[:12]
                wyn[k] = ('pilka', k, x['gospodarz'], x['gosc'], str(x['start'])[:16], 0)
    except Exception as e: DIAG['bledy'].append(f'niespodzianki.json: {e}')
    return list(wyn.values())

def lista_podpis(nasze):
    """Podpis listy meczów (zmiana listy = nowy podpis) – serwer liczy kursy od razu, gdy się zmieni."""
    import hashlib
    return hashlib.md5(json.dumps(sorted([str(m[1]), str(m[4])] for m in nasze)).encode()).hexdigest()[:12]

VPS_PLIK = None          # świeży kursy_vps.json pobrany w trakcie liczenia (czekaj_na_vps)

def _gh(metoda, sciezka, **kw):
    import requests
    repo = os.environ.get('GITHUB_REPOSITORY', 'lewym90/typer'); token = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    h = {'Accept': 'application/vnd.github+json', 'User-Agent': 'typer'}
    if token: h['Authorization'] = f'Bearer {token}'
    h.update(kw.pop('naglowki', {}))
    return requests.request(metoda, f'https://api.github.com/repos/{repo}/contents/{sciezka}', headers=h, timeout=30, **kw)

def czekaj_na_vps(maks_s=840):   # 14 min: cron co 3 min + odczyt Fortuna/STS/Betclic ok. 3 min
    """Pełne liczenie: wysyła listę meczów na serwer (docs/data/lista_vps.json przez API GitHuba) i czeka, aż serwer
    policzy dla niej kursy Fortuny/STS (kursy_vps.json z polem lista = podpis). Dzięki temu kursy są już w wiadomości na Telegram."""
    global VPS_PLIK
    import base64
    if not os.environ.get('GITHUB_ACTIONS') or not (os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')): return 'pominięte (poza GitHub)'
    nasze = nasze_mecze(z_listy=False)
    if not nasze: return 'brak meczów'
    try:   # serwer martwy (brak kursów od 6 h) – nie czekamy
        c = json.load(open(os.path.join(OUT, 'kursy_vps.json'))).get('czas')
        if not c or (dt.datetime.now(dt.timezone.utc) - dt.datetime.strptime(c, '%Y-%m-%d %H:%M UTC').replace(tzinfo=dt.timezone.utc)).total_seconds() > 6 * 3600:
            return 'serwer nie odpowiada od 6 h – bez czekania'
    except Exception: pass
    podpis = lista_podpis(nasze); t0 = time.time()
    tresc = json.dumps(dict(czas=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'), podpis=podpis, mecze=[list(m) for m in nasze]), ensure_ascii=False)
    try:
        for _ in range(3):
            r = _gh('GET', 'docs/data/lista_vps.json'); sha = r.json().get('sha') if r.status_code == 200 else None
            body = dict(message='Lista meczów dla serwera kursów', content=base64.b64encode(tresc.encode()).decode())
            if sha: body['sha'] = sha
            r = _gh('PUT', 'docs/data/lista_vps.json', json=body)
            if r.status_code in (200, 201): break
            time.sleep(3)
        else: return f'nie wysłano listy (GitHub {r.status_code})'
    except Exception as e: return f'nie wysłano listy: {e}'[:120]
    while time.time() - t0 < maks_s:
        time.sleep(20)
        try:
            r = _gh('GET', 'docs/data/kursy_vps.json', naglowki={'Accept': 'application/vnd.github.raw'})
            if r.status_code == 200 and r.json().get('lista') == podpis:
                VPS_PLIK = '/tmp/kursy_vps_swiezy.json'; open(VPS_PLIK, 'w').write(r.text)
                return f'kursy z serwera po {round(time.time() - t0)} s'
        except Exception: pass
    return f'serwer nie zdążył w {maks_s // 60} min'

def dopasuj_wszystko(ses, oferta):
    kursy = {}
    przyklady = {}
    for sp, eid, h, a, start, bo in nasze_mecze():
        if time.time() - START > LIMIT_CZASU: DIAG['bledy'].append('limit czasu'); break
        tol, zam = {'pilka': (35, False), 'tenis': (360, True), 'walki': (720, True)}[sp]
        b = dopasuj(dict(h=h, a=a, start=start), oferta, tol, zam)
        if not b:
            DIAG['niedopasowane'].append(f'{sp}: {h} – {a} ({start})'); continue
        e, odwr, s, jak = b
        DIAG['czas_offset'].append(jak)
        glowne = e.get('odds') or []
        odds = []
        if sp in ('pilka', 'tenis'):
            try:
                odds = rynki_meczu(ses, e.get('eventId'))
                if przyklady.get(sp, 0) < (3 if sp == 'pilka' else 2): _zapisz_przyklad(e, odds); przyklady[sp] = przyklady.get(sp, 0) + 1
            except Exception as ex: DIAG['bledy'].append(f'rynki {e.get("eventId")}: {str(ex)[:80]}')
        k = klucze_pilka(odds, glowne, str(e.get('matchName') or '').split('·')) if sp == 'pilka' else (klucze_tenis(odds, glowne, odwr, bo, (h, a)) if sp == 'tenis' else klucze_duel(glowne, odwr))
        if k:
            kursy[eid] = dict(superbet=dict(id=e.get('eventId'), nazwa=e.get('matchName'), zgodnosc=round(s, 2), kursy=k,
                                            pelna=bool(odds) and sp in ('pilka', 'tenis')))
        else:
            DIAG['niedopasowane'].append(f'{sp}: {h} – {a}: dopasowany ({e.get("matchName")}), ale bez kursów')
    return kursy

# ---------------------------------------------------------------- dopisanie do typów
def _typy_w(obj):
    """Wszystkie słowniki-typy (mają 'klucz' i 'szansa') w meczu."""
    if isinstance(obj, dict):
        if 'klucz' in obj and 'szansa' in obj: yield obj
        for v in obj.values():
            if isinstance(v, dict) and 'klucz' in v and 'szansa' in v: yield v

NAZWY_BUK = {'fortuna': 'Fortuna', 'sts': 'STS', 'betclic': 'Betclic PL'}

def _kursy_vps():
    """Kursy z polskiego serwera (Fortuna, STS, Betclic PL) – docs/data/kursy_vps.json, jeśli świeże (do 6 h)."""
    try:
        d = json.load(open(VPS_PLIK or os.environ.get('KURSY_VPS_PLIK') or os.path.join(OUT, 'kursy_vps.json')))
        t = dt.datetime.strptime(d['czas'], '%Y-%m-%d %H:%M UTC').replace(tzinfo=dt.timezone.utc)
        if (dt.datetime.now(dt.timezone.utc) - t).total_seconds() > 6 * 3600: DIAG['vps'] = 'nieaktualne'; return {}
        DIAG['vps'] = dict(czas=d['czas'], mecze=len(d.get('mecze') or {}))
        return d.get('mecze') or {}
    except Exception as e:
        DIAG['vps'] = f'brak: {str(e)[:60]}'; return {}

GLOWNE_KLUCZE = {'1', 'X', '2', 'A', 'B', 'D'}

def czytany(buk, sp, klucz, dane):
    """Czy odczytaliśmy u bukmachera pełną ofertę meczu obejmującą ten rodzaj zakładu. Gdy tak, a kursu nie ma,
    to bukmacher faktycznie nie ma tego zakładu („—”). Gdy nie – „?” (mecz nieznaleziony, błąd odczytu albo rynek jeszcze nieczytany)."""
    if not dane: return False
    if klucz in GLOWNE_KLUCZE: return True
    if not dane.get('pelna'): return False
    if nieczytane(buk, sp, klucz): return False
    return True

def nieczytane(buk, sp, klucz):
    """Wersja 61: True, gdy program tego rodzaju zakładu u tego bukmachera po prostu jeszcze nie czyta (ograniczenie programu, nie awaria) –
    w aplikacji „n/d”, żeby „?” znaczyło wyłącznie prawdziwą awarię odczytu."""
    if klucz in GLOWNE_KLUCZE: return False
    if sp == 'walki' and buk in ('Superbet', 'STS'): return True                      # u nich czytamy tylko zwycięzcę walki (Fortuna – od v61 także metody)
    if buk == 'Betclic PL' and sp == 'pilka' and '&' in klucz: return True            # „wynik i gole” – dodatkowe zakładki Betclic
    return False

def zrodla_meczu(kursy, vps, m, eid):
    """({bukmacher: {klucz: kurs}}, {bukmacher: dane odczytu}) dla meczu: Superbet + serwer (Fortuna, STS, Betclic PL) + KSW."""
    sb = (kursy.get(eid) or {}).get('superbet') or {}
    zrodla = {'Superbet': sb.get('kursy') or {}}
    stan = {'Superbet': sb if sb else None}
    for buk, dane in ((vps.get(eid) or {}).items()):
        zrodla[NAZWY_BUK.get(buk, buk)] = (dane or {}).get('kursy') or {}
        stan[NAZWY_BUK.get(buk, buk)] = dane or None
    for b, k in (m.get('kursy_walki') or {}).items():   # KSW: kursy zebrane przy liczeniu (Fortuna/STS/Superbet) – baza
        zrodla.setdefault(b, {}); zrodla[b] = dict(k, **zrodla[b])
        stan.setdefault(b, dict(pelna=False))
    return zrodla, stan

def dopisz(kursy):
    ile = 0
    vps = _kursy_vps()
    def nadaj(m, eid, sp):
        nonlocal ile
        zrodla, stan = zrodla_meczu(kursy, vps, m, eid)
        for t in _typy_w(m):
            kp = {b: k[t['klucz']] for b, k in zrodla.items() if k.get(t['klucz'])}
            if t.get('rynek_pl'): kp = dict(t.get('kursy_pl') or {}, **kp)   # value KSW – nie kasuj kursów z liczenia
            t['kursy_odczyt'] = sorted(b for b, d in stan.items() if czytany(b, sp, t['klucz'], d))
            nd = sorted(b for b in ('STS', 'Fortuna', 'Superbet', 'Betclic PL') if b not in kp and b not in t['kursy_odczyt'] and nieczytane(b, sp, t['klucz']))
            if nd: t['kursy_nd'] = nd
            else: t.pop('kursy_nd', None)
            if kp: t['kursy_pl'] = kp; t['kursy_czas'] = dt.datetime.now(TZ).strftime('%H:%M'); ile += 1
            else: t.pop('kursy_pl', None)
    p = os.path.join(OUT, 'dzis.json')
    try:
        d = json.load(open(p))
        for m in (d.get('pewne') or []) + (d.get('mecze') or []) + (d.get('value') or []):
            if isinstance(m, dict) and m.get('event_id'): nadaj(m, m['event_id'], 'pilka')
        _zapisz_bezpiecznie(p, d)
    except Exception as e: DIAG['bledy'].append(f'zapis dzis.json: {e}')
    p = os.path.join(OUT, 'inne.json')
    try:
        d = json.load(open(p))
        for sp in ('tenis', 'walki'):
            s = d.get(sp) or {}
            for m in (s.get('mecze') or []) + (s.get('value') or []):
                if isinstance(m, dict) and m.get('event_id'): nadaj(m, m['event_id'], sp)
        _zapisz_bezpiecznie(p, d)
    except Exception as e: DIAG['bledy'].append(f'zapis inne.json: {e}')
    return ile

def _zapisz_bezpiecznie(p, d):
    tmp = p + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False)
    json.load(open(tmp))
    os.replace(tmp, p)

# ---------------------------------------------------------------- start
def czy_teraz(st):
    if os.environ.get('GITHUB_EVENT_NAME', 'push') != 'schedule' or os.environ.get('KURSY_PL_TERAZ'): return True
    ost = (st.get('kursy_pl') or {}).get('utc')
    if not ost: return True
    try: ost_t = dt.datetime.fromisoformat(ost)
    except Exception: return True
    try:   # nowe pełne liczenie (rano) nadpisało dzis.json – dopisz kursy od razu
        wyg = json.load(open(os.path.join(OUT, 'dzis.json'))).get('wygenerowano')
        if wyg and dt.datetime.strptime(wyg, '%Y-%m-%d %H:%M').replace(tzinfo=TZ) > ost_t: return True
    except Exception: pass
    try:   # nowe kursy z polskiego serwera
        c = json.load(open(os.path.join(OUT, 'kursy_vps.json'))).get('czas')
        if c and dt.datetime.strptime(c, '%Y-%m-%d %H:%M UTC').replace(tzinfo=dt.timezone.utc) > ost_t: return True
    except Exception: pass
    minut_od = (dt.datetime.now(dt.timezone.utc) - ost_t).total_seconds() / 60
    if minut_od >= 25 and mecz_wkrotce(): return True   # kurs „zamknięcia” do dziennika – odczyt tuż przed meczem z typem
    return minut_od >= CO_ILE_MIN

def mecz_wkrotce(od=15, do=75):
    """Czy któryś mecz z typami (dzis/inne) zaczyna się za od–do minut."""
    teraz = dt.datetime.now(TZ)
    for m in nasze_mecze():
        try: start = dt.datetime.strptime(str(m[4])[:16], '%Y-%m-%d %H:%M').replace(tzinfo=TZ)
        except Exception: continue
        if od <= (start - teraz).total_seconds() / 60 <= do: return True
    return False

def main():
    try: st = json.load(open(os.path.join(OUT, 'status.json')))
    except Exception: st = {}
    if not czy_teraz(st): print('Kursy PL: za wcześnie (co ~2 h)'); return
    ses = _sesja(); stan = dict(ok=False, zdarzen=0, dopasowane=0, typow=0)
    kursy = {}; oferta = []
    try:
        oferta = oferta_superbet(ses); stan['zdarzen'] = len(oferta)
        kursy = dopasuj_wszystko(ses, oferta); stan['dopasowane'] = len(kursy); stan['ok'] = True
    except Exception as e: DIAG['bledy'].append(f'Superbet: {type(e).__name__}: {str(e)[:150]}')
    stan['typow'] = dopisz(kursy)   # także gdy Superbet nie odpowie – wtedy tylko kursy z serwera
    try:                            # Value z polskich kursów – liczona zaraz po pobraniu kursów (rano przed Telegramem i przy każdym odświeżeniu)
        import value_pl
        DIAG['value'] = value_pl.licz(kursy, _kursy_vps())
    except Exception as e: DIAG['bledy'].append(f'Value: {type(e).__name__}: {str(e)[:150]}')
    try:                            # wersja 72: Niespodzianki – kursy 4–15 min. 15% ponad uczciwy kurs Pinnacle (cała oferta PL)
        import niespodzianki
        niespodzianki.main(oferta_sb=oferta); DIAG['niespodzianki'] = dict(niespodzianki.STAN)
    except Exception as e: DIAG['bledy'].append(f'Niespodzianki: {type(e).__name__}: {str(e)[:150]}')
    try:                            # dzienniki: najlepszy polski kurs z rana i ostatni przed meczem (CLV) – wersja 33
        import dziennik_kursy
        DIAG['dziennik_kursy'] = dziennik_kursy.aktualizuj(OUT)
    except Exception as e: DIAG['bledy'].append(f'Dziennik kursów: {type(e).__name__}: {str(e)[:150]}')
    teraz = dt.datetime.now(TZ).strftime('%Y-%m-%d %H:%M')
    nasze = len(nasze_mecze())
    pelny = dict(czas=teraz, wersja=3, bukmacherzy=dict(superbet=stan), mecze=kursy,
                 przez_serwer=dict(betclic='Betclic PL – polski serwer', sts='STS – polski serwer', fortuna='Fortuna – polski serwer'),
                 diag=dict(DIAG, nasze_mecze=nasze, sekund=round(time.time() - START)))
    try: _zapisz_bezpiecznie(os.path.join(OUT, 'kursy_pl.json'), pelny)
    except Exception as e: print('kursy_pl.json:', e)
    try: st = json.load(open(os.path.join(OUT, 'status.json')))
    except Exception: st = {}
    st['kursy_pl'] = dict(czas=teraz, utc=dt.datetime.now(dt.timezone.utc).isoformat(), superbet=stan, nasze_mecze=nasze,
                          niedopasowane=len(DIAG['niedopasowane']), vps=DIAG.get('vps'), value=DIAG.get('value'), dziennik=DIAG.get('dziennik_kursy'),
                          bledy=DIAG['bledy'][:4], sekund=round(time.time() - START))
    try: _zapisz_bezpiecznie(os.path.join(OUT, 'status.json'), st)
    except Exception as e: print('status.json:', e)
    print('Kursy PL:', json.dumps(st['kursy_pl'], ensure_ascii=False))

if __name__ == '__main__':
    import sys; sys.path.insert(0, os.path.dirname(__file__))
    try: main()
    except Exception as e: print('Kursy PL – błąd (reszta programu działa):', e)
