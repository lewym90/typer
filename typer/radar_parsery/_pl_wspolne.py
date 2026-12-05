"""Wspólne narzędzia czytników polskich serwisów z typami (typersi, zagranie, typydnia, betonline, legalni,
meczyki, zawodtyper, goal, trafnetypy, sportytrader).

normalizuj_typ(tekst, h, a) – zamienia opis typu (PL/EN) na jeden z kanonicznych typów albo None,
kurs(tekst) – kurs dziesiętny (przecinek lub kropka), daty (dziś/jutro, '5 gru', '05.12', '5 Dec 2026'),
radar_url(html) – adres zapisany przez migawkę w pierwszej linii archiwum.
"""
import re
import datetime as dt
import unicodedata

TYPY = ('1', 'X', '2', '1X', 'X2', '12', 'Over 1.5', 'Under 1.5', 'Over 2.5', 'Under 2.5',
        'Over 3.5', 'Under 3.5', 'BTTS Tak', 'BTTS Nie')

SPORTY = {
    'piłka nożna': 'pilka', 'pilka nozna': 'pilka', 'football': 'pilka', 'soccer': 'pilka', 'piłkanożna': 'pilka',
    'pilkanozna': 'pilka', 'pilka-nozna': 'pilka',
    'tenis': 'tenis', 'tennis': 'tenis', 'tenis ziemny': 'tenis',
    'hokej': 'hokej', 'hokej na lodzie': 'hokej', 'ice hockey': 'hokej', 'hockey': 'hokej',
    'koszykówka': 'kosz', 'koszykowka': 'kosz', 'basketball': 'kosz',
    'siatkówka': 'siatka', 'siatkowka': 'siatka', 'volleyball': 'siatka',
    'piłka ręczna': 'reczna', 'pilka reczna': 'reczna', 'pilka-reczna': 'reczna', 'handball': 'reczna',
    'mma': 'mma', 'sporty walki': 'mma', 'boks': 'boks', 'esport': 'esport', 'e-sport': 'esport',
    'żużel': 'zuzel', 'zuzel': 'zuzel', 'darts': 'darts', 'snooker': 'snooker', 'skoki narciarskie': 'skoki',
    'futbol amerykański': 'futbol_am', 'baseball': 'baseball', 'rugby': 'rugby', 'krykiet': 'krykiet',
}

MIESIACE = {
    'sty': 1, 'lut': 2, 'mar': 3, 'kwi': 4, 'maj': 5, 'cze': 6, 'lip': 7, 'sie': 8, 'wrz': 9, 'paź': 10, 'paz': 10,
    'lis': 11, 'gru': 12,
    'jan': 1, 'feb': 2, 'apr': 4, 'may': 5, 'jun': 6, 'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12,
}
# dopełniacze polskich nazw miesięcy (5 grudnia, 31 października …)
MIESIACE_PELNE = {
    'stycznia': 1, 'lutego': 2, 'marca': 3, 'kwietnia': 4, 'maja': 5, 'czerwca': 6, 'lipca': 7, 'sierpnia': 8,
    'września': 9, 'wrzesnia': 9, 'października': 10, 'pazdziernika': 10, 'listopada': 11, 'grudnia': 12,
}


def sport_z_tekstu(t):
    if not t:
        return None
    t = re.sub(r'\s+', ' ', str(t)).strip().lower()
    if t in SPORTY:
        return SPORTY[t]
    for k, v in SPORTY.items():
        if k in t:
            return v
    return None


def bez_ogonkow(s):
    s = (s or '').replace('ł', 'l').replace('Ł', 'L').replace('ø', 'o').replace('Ø', 'O').replace('ß', 'ss')
    return ''.join(c for c in unicodedata.normalize('NFKD', s) if not unicodedata.combining(c))


def czysc(s):
    """Białe znaki, nbsp, zbędne emoji/znaki dookoła."""
    if s is None:
        return ''
    s = str(s).replace('\xa0', ' ').replace('​', '')
    s = re.sub(r'\s+', ' ', s).strip()
    return s


def bez_emoji(s):
    return czysc(''.join(ch for ch in (s or '') if unicodedata.category(ch)[0] in 'LNPZ' or ch in ':+-/.,()&%@'))


def kurs(t):
    if t is None:
        return None
    m = re.search(r'(\d{1,3}(?:[.,]\d{1,3})?)', str(t).replace('\xa0', ' '))
    if not m:
        return None
    try:
        v = float(m.group(1).replace(',', '.'))
    except ValueError:
        return None
    return v if 1.0 < v < 1000 else None


def radar_url(html):
    m = re.match(r'\s*<!--\s*radar url=(\S+)', html or '')
    return m.group(1) if m else None


# ------------------------------------------------------------------ daty
def _d(data):
    try:
        return dt.date.fromisoformat(str(data)[:10])
    except Exception:
        return dt.date.today()


def rok_dla(dzien, mies, data):
    """Rok, przy którym dzień.miesiąc leży najbliżej daty migawki."""
    d0 = _d(data)
    best = None
    for r in (d0.year - 1, d0.year, d0.year + 1):
        try:
            x = dt.date(r, mies, dzien)
        except ValueError:
            continue
        if best is None or abs((x - d0).days) < abs((best - d0).days):
            best = x
    return best


def start_str(d, godz=None):
    if d is None:
        return None
    if godz:
        m = re.search(r'(\d{1,2})[:.](\d{2})', godz)
        if m and int(m.group(1)) < 24 and int(m.group(2)) < 60:
            return f'{d:%Y-%m-%d} {int(m.group(1)):02d}:{m.group(2)}'
    return f'{d:%Y-%m-%d}'


def godzina(t):
    m = re.search(r'\b(\d{1,2}):(\d{2})\b', t or '')
    return f'{int(m.group(1)):02d}:{m.group(2)}' if m and int(m.group(1)) < 24 else None


def data_z_tekstu(t, data):
    """'Dziś 13:30', 'Jutro', 'Wczoraj', '05.12', '05.12.2026', '5 gru', '6 gru, 21:00', '5 Dec 2026, 13:30',
    '5 grudnia', '2026-12-05' → 'YYYY-MM-DD[ HH:MM]' albo None."""
    if not t:
        return None
    t = czysc(t)
    tl = t.lower()
    d0 = _d(data)
    g = godzina(t)
    d = None
    if re.search(r'\b(dziś|dzis|dzisiaj|today)\b', tl):
        d = d0
    elif re.search(r'\b(jutro|tomorrow)\b', tl):
        d = d0 + dt.timedelta(days=1)
    elif re.search(r'\b(wczoraj|yesterday)\b', tl):
        d = d0 - dt.timedelta(days=1)
    if d is None:
        m = re.search(r'\b(20\d\d)-(\d\d)-(\d\d)\b', t)
        if m:
            try:
                d = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                d = None
    if d is None:
        m = re.search(r'\b(\d{1,2})\.(\d{1,2})\.(20\d\d)\b', t)
        if m:
            try:
                d = dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
            except ValueError:
                d = None
    if d is None:
        m = re.search(r'\b(\d{1,2})\.(\d{1,2})\b(?!\.\d)', t)
        if m and 1 <= int(m.group(2)) <= 12:
            d = rok_dla(int(m.group(1)), int(m.group(2)), data)
    if d is None:
        m = re.search(r'\b(\d{1,2})\.?\s+([a-ząćęłńóśźż]+)\.?(?:\s+(20\d\d))?', tl)
        if m:
            w = m.group(2)
            mies = MIESIACE_PELNE.get(w) or MIESIACE.get(w[:3]) if len(w) >= 3 else None
            if mies:
                try:
                    d = dt.date(int(m.group(3)), mies, int(m.group(1))) if m.group(3) else rok_dla(int(m.group(1)), mies, data)
                except ValueError:
                    d = None
    return start_str(d, g) if d else None


# ------------------------------------------------------------------ dopasowanie drużyny w opisie typu
_OGOLNE = {'fc', 'cf', 'ac', 'as', 'sc', 'sv', 'fk', 'cd', 'ud', 'club', 'clube', 'de', 'la', 'le', 'the', 'afc',
           'ssc', 'us', 'rc', 'rcd', 'ca', 'cs', 'sk', 'nk', 'ks', 'gks', 'mks', 'vfb', 'vfl', 'tsg', 'bk', 'if', 'ff',
           'w', 'u19', 'u21', 'u23', 'b', 'ii', 'calcio', 'football', 'futbol', 'utd', '1.', 'and', 'i', 'y',
           'sporting', 'real', 'city', 'united', 'town', 'athletic', 'atletico', 'borussia', 'olympique', 'stade'}


def _tokeny(nazwa):
    tt = [x for x in re.split(r'[^a-z0-9]+', bez_ogonkow(nazwa).lower()) if x]
    zn = [x for x in tt if x not in _OGOLNE and len(x) >= 3 and not x.isdigit()]
    return zn or [x for x in tt if len(x) >= 3] or tt


def _pasuje(tok, slowa):
    st = tok[:max(4, len(tok) - 3)] if len(tok) > 4 else tok
    return any(w.startswith(st) or (len(w) >= 4 and tok.startswith(w)) for w in slowa)


def strona_druzyny(tekst, h, a):
    """'1' gdy w tekście jest gospodarz, '2' gdy gość, None gdy nie wiadomo / obie."""
    slowa = [x for x in re.split(r'[^a-z0-9]+', bez_ogonkow(tekst).lower()) if x]
    if not slowa or not (h or a):
        return None
    sh = sum(1 for t in _tokeny(h) if _pasuje(t, slowa)) if h else 0
    sa = sum(1 for t in _tokeny(a) if _pasuje(t, slowa)) if a else 0
    if sh > sa:
        return '1'
    if sa > sh:
        return '2'
    return None


# ------------------------------------------------------------------ normalizacja typu
_KOMBI = re.compile(r'((?<=\S)\s*\+|\+\s*\d|&|\s/\s|\b(i|oraz|and|plus|architekt|builder|kombi)\b)', re.I)
_POZA = re.compile(r'(połow|polow|half|1h|2h|\bht\b|handicap|\bah\b|\beh\b|\(-?\+?\d|\s-\d|\s\+\d|przynajmniej|dwiema|'
                   r'różnic|roznic|margin|to nil|bez straty|czyst|clean sheet|\bdnb\b|draw no bet|zwrot|bez remisu|'
                   r'awans|kwalifik|qualif|\bkarn|rzut|rożn|rozn|corner|\bkart(ki|ek|ka|y|kami)?\b|\bcards?\b|faul|'
                   r'foul|strzał|strzal|\bshots?\b|spalon|offside|\bauty?\b|asyst|assist|strzel[ia] gola\b|anytime|'
                   r'pierwsz|\bfirst\b|ostatni|\blast\b|\bsety?\b|\bsetów|\bsets?\b|\bgem|\bpunkt|'
                   r'\bpoints?\b|tercj|kwart|period|quarter|inning|\bmap[aęyie]?\b|\brund|\brounds?\b|\bko\b|nokaut|decyzj|\btko\b|minut)', re.I)


def _linia(t):
    m = re.search(r'(\d+)\s*[.,]\s*5', t)
    return f'{m.group(1)}.5' if m else None


def normalizuj_typ(raw, h=None, a=None):
    """Zwraca (typ, wynik_przewidywany)."""
    try:
        return _normalizuj(raw, h, a)
    except Exception:
        return None, None


def _normalizuj(raw, h, a):
    if not raw:
        return None, None
    t = bez_emoji(raw)
    t = re.sub(r'^(typ|tip|pick|prediction|mój typ|nasz typ)\s*\d*\s*:\s*', '', t, flags=re.I).strip()
    tl = t.lower().strip(' .!')
    tla = bez_ogonkow(tl)
    # wynik dokładny
    m = re.fullmatch(r'(\d{1,2})\s*[:\-]\s*(\d{1,2})', tl)
    if m:
        x, y = int(m.group(1)), int(m.group(2))
        return ('1' if x > y else '2' if y > x else 'X'), f'{x}:{y}'
    # podany wprost w nawiasie: „Brentford nie przegra (1X)”
    m = re.search(r'\((1x|x2|12|1|x|2)\)\s*$', tl)
    if m and not _KOMBI.search(tl[:m.start()]) and not re.search(r'handicap|połow|polow|half|\bdnb\b', tl):
        return _kanon(m.group(1)), None
    k = _kanon(tl)
    if k:
        return k, None
    if re.fullmatch(r'(typ\s*)?(1|x|2|1x|x2|12)\s*(dnb|ht.*|.*poł.*)', tl):
        return None, None
    # BTTS
    if re.search(r'btts|\bbts\b|obie (drużyny|druzyny) (strzel|zdobęd|zdobed)|both teams to score|gol[ /-]gol|'
                 r'obie strzelą|obie strzela', tl):
        if _KOMBI.search(re.sub(r'btts\s*-\s*', 'btts ', tl)) or _POZA.search(re.sub(r'strzel\w*|both teams to score', '', tl)):
            return None, None
        if re.search(r'\b(nie|no|nein)\b|:\s*nie|-\s*nie', tl):
            return 'BTTS Nie', None
        return 'BTTS Tak', None
    # over/under goli w meczu
    over = re.search(r'powyżej|powyzej|ponad|więcej niż|wiecej niz|\bover\b|more than|\bo\s*\d[.,]5|^\+\s*\d', tl)
    under = re.search(r'poniżej|ponizej|mniej niż|mniej niz|\bunder\b|less than|fewer than|\bu\s*\d[.,]5|^-\s*\d', tl)
    if (over or under) and not (over and under):
        if _KOMBI.search(tl) or _POZA.search(tl):
            return None, None
        if re.search(r'gol|bram|goal|bramk|liczba goli|total|^\s*(over|under|powyżej|poniżej|powyzej|ponizej)?\s*\d[.,]5\s*$', tl) \
                or re.fullmatch(r'(over|under|powyżej|poniżej|powyzej|ponizej|o|u)\s*\d[.,]5', tl):
            if strona_druzyny(re.sub(r'liczba goli|goli|gola|bramek|bramki|goals?', ' ', tl), h, a):
                return None, None   # liczba goli jednej drużyny
            ln = _linia(tl)
            if ln in ('1.5', '2.5', '3.5'):
                return ('Over ' if over else 'Under ') + ln, None
        return None, None
    if _POZA.search(tl) or _KOMBI.search(tl):
        return None, None
    # remis
    if re.fullmatch(r'(mecz:\s*)?(remis|draw|the draw|x \(remis\)|remis \(x\))', tl):
        return 'X', None
    if re.search(r'wygrana gospodarzy|gospodarze wygraj|zwycięstwo gospodarzy|zwyciestwo gospodarzy|home win', tl):
        return '1', None
    if re.search(r'wygrana gości|wygrana gosci|goście wygraj|goscie wygraj|zwycięstwo gości|zwyciestwo gosci|away win', tl):
        return '2', None
    if re.search(r'gospodarze nie przegraj|home or draw', tl):
        return '1X', None
    if re.search(r'goście nie przegraj|goscie nie przegraj|away or draw', tl):
        return 'X2', None
    if re.search(r'nie będzie remisu|bez remisu w meczu|no draw', tl):
        return '12', None
    # sama nazwa drużyny („SC Freiburg”, „Ian Garry”)
    s0 = strona_druzyny(tl, h, a)
    if s0:
        cz = re.sub(r'[^a-z0-9]', '', tla)
        druz = bez_ogonkow(h if s0 == '1' else a).lower()
        if cz and len(cz) >= 3 and cz in re.sub(r'[^a-z0-9]', '', druz):
            return s0, None
    # drużyna po nazwie
    dc = re.search(r'nie przegra|lub remis|albo remis|or draw|or a draw|win or draw|podwójna szansa|podwojna szansa|double chance', tl)
    win = re.search(r'wygra|wygrana|zwycięstw|zwyciestw|zwycięży|zwyciezy|\bwins?\b|to win|\bwin\b|triumf|pokona|lepsz', tl)
    if dc or win:
        s = strona_druzyny(re.sub(r'wygra\w*|zwyci\w*|nie przegra|lub remis|or draw|wins?|to win|mecz:?|typ:?', ' ', tl), h, a)
        if s:
            if dc:
                return ('1X' if s == '1' else 'X2'), None
            return s, None
    return None, None


def _kanon(t):
    t = re.sub(r'\s+', '', (t or '').lower()).strip('.')
    t = {'x1': '1x', '2x': 'x2', '21': '12', '0': 'x', 'remis': 'x', 'draw': 'x'}.get(t, t)
    return {'1': '1', 'x': 'X', '2': '2', '1x': '1X', 'x2': 'X2', '12': '12'}.get(t)


def wiersz(zrodlo, typer, h, a, liga, start, typ_raw, kurs_v=None, proc=None, wynik=None, **extra):
    h, a = czysc(h), czysc(a)
    if not h or not a or not typ_raw:
        return None
    typ, w2 = normalizuj_typ(typ_raw, h, a)
    r = dict(zrodlo=zrodlo, typer=czysc(typer) or None, h=h, a=a, liga=czysc(liga) or None, start=start,
             typ=typ, typ_raw=czysc(typ_raw), kurs=kurs_v, proc=proc, wynik_przewidywany=wynik or w2)
    for k, v in extra.items():
        if v is not None:
            r[k] = v
    return r


def rozdziel_mecz(t):
    """'A - B', 'A – B', 'A vs B', 'A v B' → (A, B)."""
    t = czysc(t)
    for sep in (r'\s+vs\.?\s+', r'\s+:\s+', r'\s+v\s+', r'\s+[–—]\s+', r'\s+-\s+', r'\s*[–—]\s*', r'(?<=\S)-\s+|\s+-(?=\S)',
                r'(?<=[a-ząćęłńóśźż])-(?=[A-ZĄĆĘŁŃÓŚŹŻ])'):
        p = re.split(sep, t, maxsplit=1, flags=re.I)
        if len(p) == 2 and p[0].strip() and p[1].strip():
            return p[0].strip(), p[1].strip()
    return None, None
