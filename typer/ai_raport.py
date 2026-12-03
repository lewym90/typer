"""Raport i ocena typu po polsku pisane przez AI (Google Gemini, darmowy plan – bez wyszukiwania Google).
Model dostaje to, co zebrał program
(nieobecni z BSD/Big Balls, zapowiedź BSD, nagłówki) i tylko to streszcza. Bez klucza GEMINI_API_KEY moduł nic nie robi."""
import os, re, json, time, requests
import pandas as pd

KLUCZ = os.environ.get('GEMINI_API_KEY', '')
URL = 'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent'
MODELE = ['gemini-flash-latest', 'gemini-flash-lite-latest']   # zapas, gdy nie uda się pobrać listy modeli
BEZ_SZUKANIA = 'Nie masz dostępu do internetu – opieraj się tylko na danych poniżej (a nazwy źródeł pomiń). '
MAKS_DZIENNIE = 400     # wszystkie zapytania (także ponowienia) – bezpiecznik
MAKS_ANALIZ = 120       # analiz meczów dziennie – bezpiecznik; właściwy limit to budżet miesięczny niżej
BUDZET_ZL = float(os.environ.get('AI_BUDZET_ZL') or 85)   # miesięczny limit kosztu (zł): GitHub 85 + serwer (analiza ręczna) 15 = 100 zł
# Cennik (USD za 1 mln tokenów, ostrożnie – z zapasem): Flash wejście 0,50 / wyjście (z „myśleniem”) 3,00; Flash-Lite 0,10 / 0,40.
# Wyszukiwanie Google: w planie płatnym 1 500 zapytań dziennie bez opłat (używamy dużo mniej).
CENY = {'lite': (0.10, 0.40), 'flash': (0.50, 3.00)}
USD_PLN = 3.75
AI_PILKA, AI_INNE = 6, 6   # darmowy plan: rano typy dnia z każdej dyscypliny po równo; podział przy pełnym liczeniu; resztę uzupełnia „uzupelnij_ai” przy każdym sprawdzeniu
WAZNOSC_H = 8                # raport z pamięci podręcznej jest używany ponownie przez 8 h (ten sam mecz i ten sam typ)
STAN = dict(klucz=bool(KLUCZ), zapytania=0, dzis=0, analiz_dzis=0, udane=0, z_pamieci=0, koszt_miesiac_zl=0.0, budzet_zl=BUDZET_ZL,
            model=None, wyszukiwanie=None, werdykty={}, bledy=[])
_KAT = os.path.join(os.path.dirname(__file__), '..', 'docs', 'data')
PLIK_LICZNIKA = os.path.join(_KAT, 'ai_licznik.json')
PLIK_PAMIECI = os.path.join(_KAT, 'ai_pamiec.json')

PLIK_BLOKADY = os.path.join(_KAT, 'ai_blokada.json')
PONOW_PO_MIN = 45            # po błędzie rozliczeń/klucza: jedna próba na uruchomienie, nie częściej niż co 45 min
_BLOK_RUN = {'stop': False}  # w tym uruchomieniu Google odrzucił zapytanie (402/401) – dalej nie pytamy
OPISY_BLOKADY = {402: 'Klucz Gemini należy do projektu z płatnościami bez środków (błąd 402). Wpisz darmowy klucz z projektu bez rozliczeń – program wznowi analizy sam.',
                 401: 'Google odrzuca klucz GEMINI_API_KEY (błąd 401) – sprawdź klucz w sekretach GitHuba i na koncie Google AI Studio.'}

def blokada():
    """None albo {kod, od, ostatnia_proba, opis} – AI wstrzymane, bo Google odrzuca zapytania z powodu rozliczeń/klucza (wersja 61)."""
    try: b = json.load(open(PLIK_BLOKADY))
    except Exception: return None
    return b if isinstance(b, dict) and b.get('kod') else None

def _minut_od(t):
    try: return (pd.Timestamp.now(tz='UTC') - pd.Timestamp(t)).total_seconds() / 60
    except Exception: return 1e9

def ustaw_blokade(kod, opis=''):
    b = blokada() or {}
    teraz = pd.Timestamp.now(tz='UTC').isoformat()
    b = dict(kod=int(kod), od=b.get('od') if b.get('kod') == kod and b.get('od') else teraz, ostatnia_proba=teraz,
             opis=OPISY_BLOKADY.get(int(kod), str(opis)[:200]), google=str(opis)[:160])
    _BLOK_RUN['stop'] = True; STAN['blokada'] = b
    try:
        os.makedirs(os.path.dirname(PLIK_BLOKADY), exist_ok=True); json.dump(b, open(PLIK_BLOKADY, 'w', encoding='utf-8'), ensure_ascii=False)
    except Exception: pass
    return b

def zdejmij_blokade():
    STAN.pop('blokada', None)
    try: os.remove(PLIK_BLOKADY)
    except Exception: pass

def stan_ai():
    """Dla aplikacji i kontroli zdrowia: czy AI w ogóle może odpowiadać i dlaczego nie."""
    b = blokada()
    if b: return dict(dziala=False, kod=b.get('kod'), od=b.get('od'), powod=b.get('opis'), ostatnia_proba=b.get('ostatnia_proba'))
    if not KLUCZ: return dict(dziala=False, kod=None, powod='Brak klucza GEMINI_API_KEY.')
    return dict(dziala=True)

def _plik_licznika():
    # wersja 41: doba programu (od 6:00 czasu polskiego) – wcześniej doba pacyficzna, przez co poranne liczenie (7:10)
    # dzieliło limit z poprzednim popołudniem i wieczorem; plan płatny nie ma już dziennego limitu Google
    teraz = pd.Timestamp.now(tz='Europe/Warsaw')
    dzien, mies = (teraz - pd.Timedelta(hours=6)).strftime('%Y-%m-%d'), teraz.strftime('%Y-%m')
    try: d = json.load(open(PLIK_LICZNIKA))
    except Exception: d = {}
    if d.get('data') != dzien: d.update({'data': dzien, 'n': 0, 'analizy': 0})
    if d.get('kod_wersji') != 61: d.update({'kod_wersji': 61, 'n': 0})    # wersja 61: licznik z 10.10 był zjedzony przez odrzucone (402) zapytania
    if d.get('miesiac') != mies: d.update({'miesiac': mies, 'koszt_zl': 0.0})
    return d

def _zapisz_licznik(d):
    try:
        os.makedirs(os.path.dirname(PLIK_LICZNIKA), exist_ok=True); json.dump(d, open(PLIK_LICZNIKA, 'w'))
    except Exception: pass

def analiz_dzis(dodaj=0):
    """Ile analiz meczów zrobiono dziś (bezpiecznik MAKS_ANALIZ)."""
    d = _plik_licznika(); d['analizy'] = d.get('analizy', 0) + dodaj
    if dodaj: _zapisz_licznik(d)
    STAN['analiz_dzis'] = d['analizy']; STAN['koszt_miesiac_zl'] = round(d.get('koszt_zl', 0.0), 2)
    return d['analizy']

def koszt_miesiac(dodaj_zl=0.0):
    d = _plik_licznika()
    if dodaj_zl: d['koszt_zl'] = round(d.get('koszt_zl', 0.0) + dodaj_zl, 4); _zapisz_licznik(d)
    STAN['koszt_miesiac_zl'] = round(d.get('koszt_zl', 0.0), 2)
    return d.get('koszt_zl', 0.0)

def _licznik(dodaj=0):
    """Liczba zapytań do Gemini w dobie programu (od 6:00), zapisywana między uruchomieniami."""
    d = _plik_licznika()
    if dodaj: d['n'] = d.get('n', 0) + dodaj; _zapisz_licznik(d)
    STAN['dzis'] = d.get('n', 0)
    return d.get('n', 0)

def zostalo_analiz():
    if _BLOK_RUN['stop']: return 0
    b = blokada()
    if b and _minut_od(b.get('ostatnia_proba')) < PONOW_PO_MIN: return 0      # AI wstrzymane – bez zapytań, do następnej próby
    if not KLUCZ or not dostepne_modele(): STAN['limit_dzienny'] = bool(KLUCZ); return 0      # dzienny limit wszystkich modeli: czekamy do odnowienia
    return max(0, MAKS_ANALIZ - analiz_dzis())

def _koszt(model, usage):
    """Koszt jednego zapytania w zł z liczby tokenów (usageMetadata)."""
    c_we, c_wy = CENY['lite' if 'lite' in str(model) else 'flash']
    we = usage.get('promptTokenCount', 0) + usage.get('toolUsePromptTokenCount', 0)
    wy = usage.get('candidatesTokenCount', 0) + usage.get('thoughtsTokenCount', 0)
    return (we * c_we + wy * c_wy) / 1e6 * USD_PLN

# ---------------- pamięć raportów: ten sam mecz i typ nie jest analizowany ponownie przez WAZNOSC_H godzin ----------------
def _pamiec():
    try: return json.load(open(PLIK_PAMIECI))
    except Exception: return {}

def klucz_pamieci(*czesci): return '|'.join(str(c or '').strip().lower() for c in czesci)

def z_pamieci(k, godzin=None):
    x = _pamiec().get(k)
    if not x: return None
    try:
        if pd.Timestamp.now(tz='UTC') - pd.Timestamp(x['czas']) > pd.Timedelta(hours=godzin or WAZNOSC_H): return None
    except Exception: return None
    STAN['z_pamieci'] += 1
    return x.get('ai')

def do_pamieci(k, ai):
    if not ai: return
    p = _pamiec(); teraz = pd.Timestamp.now(tz='UTC')
    p = {kk: v for kk, v in p.items() if teraz - pd.Timestamp(v.get('czas', '2000-01-01T00:00:00+00:00')) < pd.Timedelta(days=2)}
    p[k] = dict(czas=teraz.isoformat(), ai=ai)
    try: os.makedirs(os.path.dirname(PLIK_PAMIECI), exist_ok=True); json.dump(p, open(PLIK_PAMIECI, 'w'), ensure_ascii=False)
    except Exception: pass

_zly = set()            # modele, które odpowiedziały błędem limitu / brakiem – pomijamy do końca uruchomienia
_szukanie = {'ok': False}   # darmowy plan: bez wyszukiwania Google

def _blad(t):
    t = str(t)[:180]; print('AI:', t)
    if t not in STAN['bledy']: STAN['bledy'].append(t)

POLECENIE = """Jesteś profesjonalnym analitykiem sportowym i typerem. Przygotuj po polsku analizę meczu piłkarskiego:
{mecz} ({rozgrywki}), {kiedy} czasu polskiego. Gospodarz: {dom}. Gość: {gosc}.
{szukaj}
{rynek}
Sprawdź wszystko, co wpływa na wynik: kto na pewno nie zagra (kontuzja, zawieszenie, powołanie), kto jest niepewny, zapowiadana rotacja,
zmiana trenera, o co grają (tabela, motywacja), zmęczenie i terminarz (mecz 2–3 dni wcześniej lub zaraz potem ważniejszy), forma z ostatnich
meczów, styl gry obu drużyn i to, jak do siebie pasują (pressing, kontry, stałe fragmenty, gra w obronie).
{czlowiek}
{zasady}
{ocena}
{kontekst}
Odpowiedz WYŁĄCZNIE obiektem JSON (bez ```), dokładnie w tej postaci:
{{"werdykt": "zgoda" | "ryzyko" | "odradza",
  "powod": "jedno zdanie – najważniejszy powód werdyktu",
  "podsumowanie": "analiza 3–5 zdań, maks. 600 znaków",
  "forma": "jedno zdanie o formie obu drużyn",
  "styl": "jedno zdanie – jak style pasują do siebie",
  "lepszy_zaklad": "inny zakład w tym meczu, który uważasz za rozsądniejszy, albo pusty tekst",
  "braki_gosp": ["Nazwisko (powód)", ...], "braki_gosc": ["Nazwisko (powód)", ...],
  "niepewni": ["Nazwisko (drużyna, powód)", ...],
  "powazne": true/false, "powazne_dla": "gosp" | "gosc" | "oba" | "brak",
  "uzasadnienie": "jedno zdanie – dlaczego braki są / nie są poważne",
  "za": ["argument z faktem", ...], "przeciw": ["argument z faktem", ...], "szansa_wlasna": 0.0,
  "szanse_wlasne": {{"1": 0.0, "X": 0.0, "2": 0.0}}, "ponizej_2_5": 0.0{czlowiek_json}}}
(szanse_wlasne i ponizej_2_5 – Twoja własna ocena po analizie, ułamki 0–1; nie przepisuj szans z kursów, ale odchodź od nich tylko z powodu konkretnych faktów)
"powazne" = true tylko, gdy brakuje co najmniej jednego kluczowego zawodnika (najlepszy strzelec, kapitan, podstawowy bramkarz)
albo zapowiedziano dużą rotację (4+ zmiany w składzie)."""

OCENA = """OCENA TYPU (wersja 36 – bez przytakiwania): program proponuje „{typ}” – szansa z kursów bukmacherów {szansa}.
Najpierw – zanim spojrzysz na tę liczbę – oceń SAM, na podstawie faktów, jaka jest szansa tego typu („szansa_wlasna”). Potem porównaj.
Podaj uczciwie argumenty ZA i PRZECIW (każdy oparty na fakcie ze źródła; co najmniej 2 przeciw – jeśli naprawdę ich nie ma, napisz dlaczego).
Nie zgadzasz się domyślnie z nikim. Werdykt:
 "zgoda" – fakty wspierają typ, a argumenty przeciw są słabsze (musisz je wymienić);
 "ryzyko" – istotny argument przeciw (niepewny ważny zawodnik, zmęczenie, rotacja, forma, zestawienie stylów, stawka meczu);
 "odradza" – mocny, potwierdzony w źródle powód przeciw, którego kurs prawdopodobnie nie uwzględnia.
Kurs zawiera to, co powszechnie wiadomo – Twoja wartość to fakty, których rynek może jeszcze nie wycenić."""

CZLOWIEK = """MYŚL JAK CZŁOWIEK, KTÓRY ZNA TYCH LUDZI – NIE JAK TABELKA (wersja 52–54):
Na boisku/korcie są konkretni ludzie z konkretnym życiem TERAZ. Sprawdź, co dzieje się u nich w tych dniach: zdrowie i to, jak sami o nim
mówią (i czy słowa zgadzają się z tym, co robią – np. wycofanie z debla, skrócony trening), głowa (sprawy prywatne i rodzinne, konflikty,
kontrakt, transfer, presja, media, kibice), zmęczenie i podróż, motywacja (czy na tym meczu/turnieju naprawdę im zależy), atmosfera w zespole.
Nie stosuj schematów („uraz = przegra”) – pomyśl, co TO znaczy u TEJ osoby w TYM meczu. Szukaj nieścisłości (kurs się nie ruszył mimo
złych wieści, deklaracje sprzeczne z zachowaniem, dziwne decyzje trenera) – one mówią najwięcej.
DROGI DO PORAŻKI ZWAŻ, NIE STRASZ: każdy zakład ma jakąś drogę do porażki – samo jej wymienienie nic nie daje. Przy każdej podaj, jak
bardzo jest prawdopodobna DZIŚ (procent, oparty na faktach), a potem podaj JEDNĄ końcową szansę zakładu („szansa_wlasna”), w której
wszystko to już uwzględniłeś. Ta liczba jest Twoją odpowiedzią – ma być rzetelna, nie ostrożna na wszelki wypadek."""
CZLOWIEK_JSON = ''',
  "drogi_do_porazki": [{"jak": "jak zakład może przegrać", "fakt": "na czym to opierasz", "procent": 0}],
  "niescislosci": ["sprzeczność lub dziwny sygnał, jeśli jest"],
  "czlowiek": {"a": "1–2 zdania: co dziś dzieje się u pierwszego zawodnika/drużyny (zdrowie, głowa, motywacja) albo pusty", "b": "to samo dla drugiego"}'''

ZASADY = """ZASADY RZETELNOŚCI (najważniejsze):
- Podawaj WYŁĄCZNIE fakty, które znalazłeś w źródłach z ostatnich 7 dni albo w danych poniżej. Niczego nie wymyślaj: żadnych nazwisk,
  kontuzji, liczb, wyników, serii ani cytatów, których nie widziałeś w źródle. Liczby (gole, miejsca w tabeli, bilanse) tylko ze źródła.
- Jeśli o czymś nie znalazłeś informacji – napisz „brak informacji” albo zostaw pustą listę. Lepiej mniej niż nieprawdziwie.
- Informacje niepotwierdzone (plotki, „może nie zagrać”) oznacz słowem „podobno” i nie opieraj na nich werdyktu „odradza”.
- Nie myl zawodników z innymi o podobnym nazwisku ani drużyn z drużynami z innych lig; sprawdź, że wiadomość dotyczy TEGO meczu.
- Nie powtarzaj kursów jako argumentu – oceniasz to, czego kursy mogą jeszcze nie uwzględniać.
- Nazwiska zawodników zostaw w oryginalnej pisowni. Pisz rzeczowo, jak doświadczony analityk, bez ozdobników."""

WERDYKTY = ('zgoda', 'ryzyko', 'odradza')
def wymagaj_przeciw(w, d):
    """Wersja 36: „zgoda” bez co najmniej 2 rzetelnych argumentów przeciw = „ryzyko” (AI musi rozważyć obie strony)."""
    # wersja 45: zgoda bez kontrargumentów to „ocena niepełna” (szara), a nie „ryzyko niespodzianki” – ryzyko tylko wtedy,
    # gdy AI samo tak oceniło (03.10 Chorwacja–Anglia: AI popierało „12”, ale bez listy przeciw → fałszywe ostrzeżenie)
    if w == 'zgoda' and len([x for x in (d or {}).get('przeciw') or [] if len(str(x).strip()) > 3]) < 2: return 'niepelna'
    return w

def za_przeciw(d):
    L = lambda k: [str(x)[:220] for x in ((d or {}).get(k) or []) if str(x).strip()][:4]
    try: sw = float((d or {}).get('szansa_wlasna'))
    except Exception: sw = None
    return dict(za=L('za'), przeciw=L('przeciw'), szansa_wlasna=sw if sw is not None and 0 < sw < 1 else None)

def werdykt_z(d):
    w = str((d or {}).get('werdykt') or '').strip().lower()
    w = {'zgoda z faworytem': 'zgoda', 'ryzyko niespodzianki': 'ryzyko', 'odradzam': 'odradza'}.get(w, w)
    return w if w in WERDYKTY else None

def pilnuj_werdyktu(w, szukal, zrodla, d):
    """Ocena typu tylko na podstawie źródeł: bez wyszukiwania i bez źródeł – brak oceny; „odradza” bez źródła
    albo oparte na plotce („podobno”) – najwyżej „ryzyko”."""
    if not w: return None
    if w == 'odradza' and (not zrodla or 'podobno' in str(d.get('powod') or '').lower()): return 'ryzyko'
    return w

def ocena_txt(typ=None):
    """typ = (opis zakładu, szansa 0–1)."""
    if not typ: return ''
    return OCENA.format(typ=typ[0], szansa=f"{typ[1] * 100:.0f}%".replace('.', ','))

def _kontekst(braki, zapowiedz, naglowki):
    lin = []
    for s, kto in (('gosp', 'gospodarz'), ('gosc', 'gość')):
        b = (braki or {}).get(s) or []
        if b: lin.append(f"Nieobecni wg bazy danych ({kto}): " + '; '.join(f"{x['zawodnik']} ({x.get('powod') or x.get('typ')})" for x in b[:12]))
    if zapowiedz: lin.append('Zapowiedź meczu (serwis danych): ' + zapowiedz[:1200])
    if naglowki: lin.append('Nagłówki z ostatnich dni: ' + ' | '.join(naglowki[:10]))
    return ('DANE ZEBRANE PRZEZ PROGRAM (traktuj jako wskazówki):\n' + '\n'.join(lin)) if lin else ''

def _domknij(s):
    """Domyka urwany JSON (odpowiedź ucięta limitem): zamyka otwarty tekst, usuwa niedokończone pole, dopisuje nawiasy."""
    stos, w_tekscie, esc = [], False, False
    for ch in s:
        if w_tekscie:
            if esc: esc = False
            elif ch == '\\': esc = True
            elif ch == '"': w_tekscie = False
        elif ch == '"': w_tekscie = True
        elif ch in '{[': stos.append('}' if ch == '{' else ']')
        elif ch in '}]' and stos: stos.pop()
    if w_tekscie: s += '"'
    s = re.sub(r'[,:]\s*$', '', s.rstrip())
    s = re.sub(r',\s*"[^"]*"\s*$', '', s)             # klucz bez wartości
    return s + ''.join(reversed(stos))

def _pelne(d, s):
    """Naprawa nie zgubiła treści (co najmniej 70% długości tekstu) – inaczej lepiej poprosić model o poprawienie."""
    return len(json.dumps(d, ensure_ascii=False)) >= 0.7 * len(s.strip())

def _parsuj(t):
    """Próby odczytu JSON bez pomocy modelu (wersja 41): całość, json_repair (jeśli zainstalowany), domknięcie urwanego tekstu."""
    if not t: return None
    t = re.sub(r'^```(?:json)?|```$', '', t.strip(), flags=re.M).strip()
    a = t.find('{')
    if a < 0: return None
    s, b = t[a:], t.rfind('}')
    proby = [t[a:b + 1]] if b > a else []
    proby += [re.sub(r',\s*([}\]])', r'\1', x) for x in proby]
    for x in proby:
        try:
            d = json.loads(x)
            if isinstance(d, dict): return d
        except Exception: pass
    try:
        import json_repair
        d = json_repair.loads(s)
        if isinstance(d, dict) and d and _pelne(d, s): STAN['naprawione_json'] = STAN.get('naprawione_json', 0) + 1; return d
    except Exception: pass
    try:
        d = json.loads(_domknij(s))
        if isinstance(d, dict) and d and _pelne(d, s): STAN['naprawione_json'] = STAN.get('naprawione_json', 0) + 1; return d
    except Exception: pass
    return None

NAPRAW = ('Poniższy tekst miał być jednym obiektem JSON, ale ma błędy składni (cudzysłowy, przecinki, nawiasy) albo jest urwany. '
          'Zwróć ten sam obiekt jako poprawny JSON: zachowaj wszystkie pola i ich treść bez zmian merytorycznych, popraw tylko składnię, '
          'urwane pole na końcu utnij. Nic nie dodawaj.\n\n')

def _napraw_modelem(t):
    """Ostatnia próba: najtańszy model (Flash-Lite, tryb JSON, bez wyszukiwania) poprawia składnię. Koszt ułamka grosza."""
    if not KLUCZ or not t or _licznik() >= MAKS_DZIENNIE or _BLOK_RUN['stop']: return None
    txt, _ = _pytaj(NAPRAW + t[:30000], temperatura=0, jako_json=True, timeout=120)
    d = _parsuj(txt) if txt else None
    if d: STAN['naprawione_modelem'] = STAN.get('naprawione_modelem', 0) + 1
    return d

def _wyciagnij_json(t, napraw=True):
    """Obiekt JSON z odpowiedzi modelu; przy błędach składni naprawa lokalna, potem modelem (wersja 41 – nie tracimy opłaconych analiz)."""
    d = _parsuj(t)
    if d is None and napraw: d = _napraw_modelem(t)
    return d

_modele = {}
_proby = {}             # ponowienia po błędzie 503 (przeciążenie)
PLIK_LIMITOW = os.path.join(_KAT, 'ai_limity.json')
_chwilowo = {}          # model -> czas, do kiedy omijać go w tym uruchomieniu (limit na minutę)
# Wersja 71: Google przeciążony (503 / brak odpowiedzi) – nie męczymy całej kaskady przy każdym meczu.
# 2 kolejne nieudane pytania z powodu przeciążenia → przerwa 10 min; w GitHubie AI ma łącznie najwyżej 12 min na uruchomienie.
_PRZECIAZENIE = {'porazki': 0, 'do': 0.0, 'czas': 0.0}
CZAS_AI_GITHUB = 12 * 60

def _dzien_google():
    """Dzienne limity darmowego planu odnawiają się o północy czasu pacyficznego."""
    return pd.Timestamp.now(tz='America/Los_Angeles').strftime('%Y-%m-%d')

def _limity():
    try: d = json.load(open(PLIK_LIMITOW))
    except Exception: d = {}
    if d.get('dzien') != _dzien_google(): d = dict(dzien=_dzien_google(), wyczerpane={}, udane={})
    return d

def _zapisz_limity(d):
    try:
        os.makedirs(os.path.dirname(PLIK_LIMITOW), exist_ok=True); json.dump(d, open(PLIK_LIMITOW, 'w', encoding='utf-8'), ensure_ascii=False)
    except Exception: pass

def _oznacz_wyczerpany(m, powod):
    d = _limity(); d['wyczerpane'][m] = str(powod)[:120]; _zapisz_limity(d); STAN['wyczerpane'] = sorted(d['wyczerpane'])

def _ranga_modelu(n):
    """Najmocniejszy pierwszy: nowsza generacja przed starszą, w niej Pro → Flash → Flash-Lite, wersje stabilne przed „preview”."""
    w = re.search(r'gemini-(\d+(?:\.\d+)?)', n); wer = float(w.group(1)) if w else 0
    rodzina = 2 if 'lite' in n else 1 if 'flash' in n else 0
    return (-wer, rodzina, 'preview' in n, 'latest' in n, n)

def modele():
    """Wszystkie modele tekstowe dostępne dla klucza, od najmocniejszego. Google zmienia nazwy – lista jest pobierana, nie wpisana na stałe.
    Model bez darmowego limitu odpada sam przy pierwszym zapytaniu (429/403) i do końca doby idziemy do następnego."""
    if 'lista' in _modele: return _modele['lista']
    nazwy = []
    try:
        j = requests.get('https://generativelanguage.googleapis.com/v1beta/models', params={'pageSize': 200}, timeout=30,
                         headers={'x-goog-api-key': KLUCZ}).json()
        for m in j.get('models', []):
            n = m.get('name', '').replace('models/', '')
            if 'generateContent' not in (m.get('supportedGenerationMethods') or []) or not n.startswith('gemini-'): continue
            if re.search(r'image|tts|audio|live|embed|transcribe|translate|thinking|exp|customtools|computer|robotics|vision|omni|banana', n): continue
            nazwy.append(n)
    except Exception as e: _blad(f'lista modeli: {e}')
    _modele['lista'] = sorted(set(nazwy), key=_ranga_modelu) or MODELE
    STAN['modele'] = _modele['lista']
    return _modele['lista']

def dostepne_modele():
    wyc = _limity()['wyczerpane']; t = time.time()
    return [m for m in modele() if m not in wyc and _chwilowo.get(m, 0) <= t]

def _opoznienie_429(r):
    """(limit dzienny?, sekundy oczekiwania) z odpowiedzi 429."""
    dzienny, sek = False, None
    try:
        for d in (r.json().get('error') or {}).get('details') or []:
            for v in d.get('violations') or []:
                q = str(v.get('quotaId') or '') + str(v.get('quotaMetric') or '')
                if re.search(r'perday|per_day|daily', q, re.I) or str(v.get('quotaValue')) == '0': dzienny = True
            if d.get('retryDelay'): sek = float(re.sub(r'[^0-9.]', '', str(d['retryDelay'])) or 0)
    except Exception: pass
    return dzienny, sek

def _pytaj(tekst, temperatura=0.2, maks=12000, jako_json=False, timeout=150):
    """(tekst, model) albo (None, None). Idzie modelami od najmocniejszego; wyczerpany limit to normalny stan, nie awaria."""
    if _BLOK_RUN['stop'] or not KLUCZ: return None, None
    if time.time() < _PRZECIAZENIE['do']: STAN['przeciazenie'] = True; return None, None
    if os.environ.get('GITHUB_ACTIONS') and _PRZECIAZENIE['czas'] > CZAS_AI_GITHUB: STAN['przeciazenie'] = True; return None, None
    t0 = time.time()
    try: return _pytaj_kaskada(tekst, temperatura, maks, jako_json, timeout)
    finally: _PRZECIAZENIE['czas'] += time.time() - t0

def _pytaj_kaskada(tekst, temperatura, maks, jako_json, timeout):
    przec = 0; t0 = time.time()
    cfg = {'temperature': temperatura, 'maxOutputTokens': maks}
    if jako_json: cfg['responseMimeType'] = 'application/json'
    body = {'contents': [{'parts': [{'text': tekst}]}], 'generationConfig': cfg}
    for m in dostepne_modele():
        if przec >= 2: break                       # dwa modele przeciążone w tym pytaniu – reszta zwykle też, nie czekamy
        if os.environ.get('GITHUB_ACTIONS') and _PRZECIAZENIE['czas'] + time.time() - t0 > CZAS_AI_GITHUB: break
        for proba in range(3):
            try:
                STAN['zapytania'] += 1; _licznik(1)
                r = requests.post(URL.format(m=m), json=body, timeout=timeout, headers={'x-goog-api-key': KLUCZ})
            except Exception as e:
                _blad(f'{m}: {e}')
                if isinstance(e, requests.exceptions.Timeout): przec += 1; _chwilowo[m] = time.time() + 300
                break
            if r.status_code in (401, 402):            # zły klucz albo projekt rozliczeniowy bez środków – inny model nic nie da
                _licznik(-1); _blad(f'{m}: HTTP {r.status_code} {re.sub(chr(10), " ", r.text)[:200]}'); ustaw_blokade(r.status_code, r.text)
                return None, None
            if r.status_code == 200:
                if blokada(): zdejmij_blokade()
                j = r.json(); c = (j.get('candidates') or [{}])[0]
                txt = ''.join(p.get('text', '') for p in (c.get('content') or {}).get('parts', []))
                if not txt.strip(): _blad(f'{m}: pusta odpowiedź ({c.get("finishReason")})'); break
                d = _limity(); d['udane'][m] = d['udane'].get(m, 0) + 1; _zapisz_limity(d)
                STAN['model'] = m; time.sleep(1); _PRZECIAZENIE['porazki'] = 0
                return txt, m
            if r.status_code == 429:
                _licznik(-1); dzienny, sek = _opoznienie_429(r)
                if dzienny: _oznacz_wyczerpany(m, 'limit dzienny'); break
                if proba < 2 and (sek or 20) <= 65: time.sleep((sek or 20) + 1); continue
                _chwilowo[m] = time.time() + 120; break      # limit na minutę nie puszcza – w tej chwili następny model
            if r.status_code == 400: _blad(f'{m}: HTTP 400 {re.sub(chr(10), " ", r.text)[:160]}'); break
            if r.status_code in (403, 404): _licznik(-1); _oznacz_wyczerpany(m, f'niedostępny (HTTP {r.status_code})'); break
            _blad(f'{m}: HTTP {r.status_code} {re.sub(chr(10), " ", r.text)[:200]}')
            if r.status_code in (500, 503):
                if proba < 1: time.sleep(15); continue
                przec += 1; _chwilowo[m] = time.time() + 300
            break
    if przec:
        _PRZECIAZENIE['porazki'] += 1
        if _PRZECIAZENIE['porazki'] >= 2: _PRZECIAZENIE['do'] = time.time() + 600; _PRZECIAZENIE['porazki'] = 0; STAN['przeciazenie'] = True
    wyc = _limity()['wyczerpane']
    if not [m for m in modele() if m not in wyc]: STAN['limit_dzienny'] = True   # tylko prawdziwy limit dzienny (nie chwilowe przeciążenie)
    return None, None

def _zapytaj(tekst_szukaj, tekst_bez):
    """Darmowy plan nie ma wyszukiwania Google: AI pracuje na tym, co zebrał program (składy, braki, nagłówki, pamięć ludzi)."""
    txt, _ = _pytaj(tekst_bez)
    return txt, [], False

def _trzy(x):
    """{'1','X','2'} znormalizowane albo None (wersja 44 – dziennik szans Flash)."""
    try:
        v = {k: float(x[k]) for k in ('1', 'X', '2')}; t = sum(v.values())
        return {k: round(v[k] / t, 4) for k in v} if t > 0 and all(q >= 0 for q in v.values()) else None
    except Exception: return None

def _ulamek(x):
    try:
        x = float(x); return round(x, 4) if 0 < x < 1 else None
    except Exception: return None

def raport_ai(dom, gosc, dom_pl, gosc_pl, rozgrywki, start, braki=None, zapowiedz=None, naglowki=None, polski=False, typ=None, szanse=None, wymus=False):
    """Zwraca słownik z analizą i werdyktem albo None (brak klucza, limit, błąd). typ = (zakład, szansa); szanse = {'1','X','2'}.
    Ten sam mecz i typ z ostatnich WAZNOSC_H godzin bierzemy z pamięci (wymus=True – zawsze nowa analiza, np. przed meczem)."""
    kp = klucz_pamieci('pilka', dom, gosc, str(start)[:10] if start is not None else '', typ[0] if typ else '')
    if not wymus:
        z = z_pamieci(kp)
        if z: return z
    if not KLUCZ or zostalo_analiz() <= 0: return None
    kiedy = pd.Timestamp(start).strftime('%d.%m.%Y, %H:%M') if start is not None else 'najbliższy mecz tych drużyn (data nieznana)'
    szukaj_txt = ('Wyszukaj w Google najnowsze wiadomości o obu drużynach (konferencje trenerów, składy, kontuzje)'
                  + (' – koniecznie w polskich źródłach (Sport.pl, TVP Sport, Meczyki, WP SportoweFakty, Przegląd Sportowy, Interia)' if polski else
                     ' – w lokalnych mediach obu krajów i w mediach angielskojęzycznych') + '.')
    rynek = (f"Szanse z kursów bukmacherów: wygra {dom_pl} {szanse['1']*100:.0f}%, remis {szanse['X']*100:.0f}%, wygra {gosc_pl} {szanse['2']*100:.0f}%."
             if szanse and all(k in szanse for k in ('1', 'X', '2')) else '')
    t = lambda sz: POLECENIE.format(mecz=f'{dom_pl} – {gosc_pl}', rozgrywki=rozgrywki, kiedy=kiedy, dom=f'{dom_pl} ({dom})', gosc=f'{gosc_pl} ({gosc})',
                                    szukaj=sz, rynek=rynek, ocena=ocena_txt(typ), zasady=ZASADY, czlowiek=CZLOWIEK, czlowiek_json=CZLOWIEK_JSON,
                                    kontekst=_kontekst(braki, zapowiedz, naglowki) + _pamiec_ludzi(dom, gosc))
    txt, zr, szukal = _zapytaj(t(szukaj_txt), t(BEZ_SZUKANIA))
    if not txt: return None
    try: d = _wyciagnij_json(txt)
    except Exception: d = None
    if not d or not d.get('podsumowanie'):
        _blad(f'nieczytelna odpowiedź modelu ({len(txt)} znaków): ' + txt[:100]); return None
    STAN['udane'] += 1; analiz_dzis(1)
    lista = lambda k: [str(x)[:120] for x in (d.get(k) or []) if x][:10]
    w = pilnuj_werdyktu(werdykt_z(d) if typ else None, szukal, zr, d)
    w = wymagaj_przeciw(w, d)
    if w: STAN['werdykty'][w] = STAN['werdykty'].get(w, 0) + 1
    out = dict(za_przeciw(d), tekst=str(d['podsumowanie'])[:700], braki_gosp=lista('braki_gosp'), braki_gosc=lista('braki_gosc'),
                niepewni=lista('niepewni'), powazne=bool(d.get('powazne')), powazne_dla=str(d.get('powazne_dla') or 'brak'),
                uzasadnienie=str(d.get('uzasadnienie') or '')[:200], zrodla=zr[:6], szukal=bool(szukal), model=STAN['model'],
                werdykt=w, powod=str(d.get('powod') or '')[:220], forma=str(d.get('forma') or '')[:260], styl=str(d.get('styl') or '')[:260],
                lepszy_zaklad=str(d.get('lepszy_zaklad') or '')[:160], typ=typ[0] if typ else None,
                szanse_wlasne=_trzy(d.get('szanse_wlasne')), ponizej_2_5=_ulamek(d.get('ponizej_2_5')),
                czas=pd.Timestamp.now(tz='Europe/Warsaw').strftime('%H:%M'), **czlowiek_z(d))
    out['szansa_rynek'] = typ[1] if typ else None
    out['szansa_koncowa'] = szansa_koncowa(out, typ[1]) if typ else None
    out['werdykt'] = werdykt_po_drogach(out['werdykt'], out, typ[1] if typ else None)
    if out['werdykt'] != w and out['werdykt']: STAN['werdykty'][out['werdykt']] = STAN['werdykty'].get(out['werdykt'], 0) + 1
    do_pamieci(kp, out)
    try:
        import pamiec_ludzi; pamiec_ludzi.z_analizy((dom, gosc), out)
    except Exception as e: _blad(f'pamięć ludzi: {e}')
    return out


def _pamiec_ludzi(*nazwy):
    try:
        import pamiec_ludzi; k = pamiec_ludzi.kontekst(nazwy)
        return ('\n' + k) if k else ''
    except Exception: return ''


def czlowiek_z(d):
    """Wersja 52/54: drogi do porażki z procentem, nieścisłości i obserwacje „ludzkie” z odpowiedzi AI."""
    drogi = []
    for x in (d.get('drogi_do_porazki') or [])[:6]:
        if isinstance(x, dict) and x.get('jak'):
            try: pr = max(0, min(100, int(round(float(str(x.get('procent', '')).strip('% ') or 0)))))
            except Exception: pr = None
            drogi.append(dict(jak=str(x['jak'])[:200], fakt=str(x.get('fakt') or '')[:240], procent=pr, realna=bool(x.get('realna')) or (pr or 0) >= 15))
    drogi.sort(key=lambda x: -(x['procent'] or 0))
    cz = d.get('czlowiek') if isinstance(d.get('czlowiek'), dict) else {}
    return dict(drogi=drogi, niescislosci=[str(x)[:200] for x in (d.get('niescislosci') or []) if x][:4],
                czlowiek={k: str(cz.get(k) or '')[:300] for k in ('a', 'b')})


WAGA_AI = 0.5           # ile ważą fakty z analizy AI wobec szansy z kursów (do samokorekty na dzienniku)


def szansa_koncowa(out, p_rynek):
    """Wersja 54: JEDNA szansa zakładu po analizie: szansa z kursów przesunięta w stronę oceny AI (po zważeniu dróg do porażki).
    Bez wyszukiwania (AI bez świeżych faktów) – mniejsza waga."""
    sw = out.get('szansa_wlasna')
    try: p = float(p_rynek)
    except Exception: return None
    if sw is None or not 0 < p < 1: return None
    w = WAGA_AI if out.get('szukal') else WAGA_AI / 2
    return round(max(0.01, min(0.99, p + w * (sw - p))), 4)


def werdykt_po_drogach(w, out, p_rynek=None):
    """Wersja 54: werdykt zgodny z liczbą – „zgoda” zostaje, chyba że końcowa szansa spadła o ≥ 6 pkt wobec kursów (wtedy „ryzyko”)."""
    sk = out.get('szansa_koncowa')
    try: p = float(p_rynek)
    except Exception: p = None
    if w == 'zgoda' and sk is not None and p is not None and sk <= p - 0.06: return 'ryzyko'
    return w

def zmiana_istotna(stary, nowy):
    """Czy odświeżony raport przynosi coś nowego (nowy brak, zmiana oceny powagi)."""
    if not stary or not nowy: return bool(nowy) and not stary
    n = lambda r: {re.sub(r'\s*\(.*', '', x).strip().lower() for x in r.get('braki_gosp', []) + r.get('braki_gosc', [])}
    return bool(n(nowy) - n(stary)) or nowy.get('powazne') != stary.get('powazne') or nowy.get('werdykt') != stary.get('werdykt')
