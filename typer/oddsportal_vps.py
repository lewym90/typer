"""Wersja 86 – HISTORIA KURSÓW Z POLSKIEGO IP (OddsPortal), uruchamiana nocą na polskim serwerze (k.py --oddsportal).

Po co: archiwum Typera ma 62 dni. Z polskiego adresu OddsPortal pokazuje kursy firm dostępnych w Polsce (z chmury GitHuba –
tylko firmy z USA), więc serwer może zebrać LATA historii: kursy polskich bukmacherów + (jeśli są) Pinnacle i średnia rynku,
z wynikami – w egzotycznych ligach, gdzie Niespodzianki znajdują błędy. To pozwoli sprawdzić i dostroić metody na tysiącach
meczów zamiast setek.

Bezpieczeństwo: osobne środowisko /opt/typer/op (nie rusza przeglądarki STS w /opt/typer/pw), tylko w nocy (0:15–6:30, wersja 87),
wersja 92: para liga × sezon w paczkach po 40 meczów z wznawianiem (mecze zapisywane na bieżąco), limit kroku 40 min.
Wyniki: docs/data/archiwum/oddsportal/<liga>_<sezon>.json.gz. Stan: surowe/oddsportal/stan.json.
"""
import os, sys, json, gzip, time, base64, subprocess, collections, datetime as dt

KAT = '/opt/typer/oddsportal'
VENV = '/opt/typer/op'
PY = os.path.join(VENV, 'bin', 'python')
STAN = os.path.join(KAT, 'stan.json')
LIMIT_S = 45 * 60
CZAS_KROKU = 40 * 60          # wersja 87: w jednym kroku kolejne pary liga × sezon, aż minie 40 min
# Ligi, w których archiwum Niespodzianek znajdowało najwięcej błędów polskich firm + kontrolnie duże ligi
LIGI = ['football/romania/liga-2', 'football/czech-republic/division-2', 'football/indonesia/liga-1', 'football/saudi-arabia/saudi-professional-league',
        'football/jordan/premier-league', 'football/china/super-league', 'football/denmark/1st-division', 'football/poland/division-1',
        'football/poland/division-2', 'football/slovakia/2-liga', 'football/croatia/prva-nl', 'football/turkey/1-lig', 'football/greece/super-league-2',
        'football/portugal/liga-portugal-2', 'football/spain/laliga2', 'football/italy/serie-b', 'football/england/championship',
        'football/brazil/serie-b', 'football/argentina/primera-nacional', 'football/japan/j2-league']
SEZONY = ['2024-2025', '2023-2024', '2022-2023']
SEZONY_ROK = ['2024', '2023', '2022']          # ligi rozgrywane w roku kalendarzowym
ROK_KALENDARZOWY = ('indonesia', 'china', 'brazil', 'argentina', 'japan')


def _stan():
    try: return json.load(open(STAN))
    except Exception: return dict(zrobione=[], bledy=[])


def _zapisz_stan(s):
    os.makedirs(KAT, exist_ok=True); json.dump(s, open(STAN, 'w'), ensure_ascii=False)


def _wyslij(V, sciezka, dane, gz=False):
    try: token = open(V.TOKEN_PLIK).read().strip()
    except Exception: return False
    import requests
    if isinstance(dane, bytes): tresc = dane
    else: tresc = gzip.compress(json.dumps(dane, ensure_ascii=False, separators=(',', ':')).encode()) if gz else json.dumps(dane, ensure_ascii=False, indent=1).encode()
    h = {'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json', 'User-Agent': 'typer-vps'}
    api = f'https://api.github.com/repos/{V.REPO}/contents/{sciezka}'
    for _ in range(3):
        try:
            r = requests.get(api, headers=h, timeout=20); sha = r.json().get('sha') if r.status_code == 200 else None
            body = dict(message=f'Historia kursów {sciezka.rsplit("/", 1)[-1]}', content=base64.b64encode(tresc).decode())
            if sha: body['sha'] = sha
            r = requests.put(api, headers=h, json=body, timeout=60)
            if r.status_code in (200, 201): return True
        except Exception: pass
        time.sleep(5)
    return False


def _instaluj(s):
    """Osobne środowisko z OddsHarvester + Chromium (raz)."""
    if os.path.exists(os.path.join(VENV, 'bin', 'oddsharvester')): return True
    try:
        subprocess.run([sys.executable, '-m', 'venv', VENV], check=True, timeout=300)
        subprocess.run([PY, '-m', 'pip', 'install', '-q', '--upgrade', 'pip'], timeout=600)
        subprocess.run([PY, '-m', 'pip', 'install', '-q', 'oddsharvester'], check=True, timeout=1200)
        subprocess.run([PY, '-m', 'playwright', 'install', 'chromium'], check=True, timeout=1200)
        return True
    except Exception as e:
        s['bledy'] = (s.get('bledy') or [])[-20:] + [f'instalacja: {type(e).__name__}: {e}'[:300]]
        return False


def _zbierz(liga, sezon, plik, max_strony=None):
    cmd = ['nice', '-n', '19', os.path.join(VENV, 'bin', 'oddsharvester'), 'historic', '-s', 'football', '-l', liga, '--season', sezon, '-m', '1x2',
           '--headless', '--full-scrape', '--locale', 'pl-PL', '--timezone', 'Europe/Warsaw', '-c', '4', '-f', 'json', '-o', plik]
    if max_strony: cmd += ['--max-pages', str(max_strony)]
    kod, cale = _uruchom(cmd, limit=LIMIT_S)
    wazne = [l for l in cale.splitlines() if any(k in l for k in ('ERROR', 'WARNING', 'Error', 'Traceback', 'Found', 'found', 'combos', 'scraped', 'links', 'Navigat', 'consent', 'Cookie'))]
    return kod, '\n'.join(wazne[-60:] + ['--- koniec ---'] + cale.splitlines()[-25:])[-6000:]


def _skroc(d):
    """Zwarty zapis: data, drużyny, wynik, połowy, kursy 1X2 każdej firmy."""
    out = []
    for m in d or []:
        k = {}
        for o in m.get('1x2_market') or []:
            if o.get('period', 'FullTime') not in ('FullTime', 'full_time', None): continue
            try: k[o.get('bookmaker_name')] = [float(o['1']), float(o['X']), float(o['2'])]
            except Exception: continue
        if k: out.append(dict(t=m.get('match_date'), h=m.get('home_team'), a=m.get('away_team'), w=f"{m.get('home_score')}:{m.get('away_score')}",
                              p=m.get('partial_results'), k=k))
    return out


DIAG = r"""
import sys, json, asyncio
from playwright.async_api import async_playwright
URL = 'https://www.oddsportal.com/football/romania/liga-2-2024-2025/results/'
async def main(png, plik_ciastek):
    out = {}
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True)
        # 1) zwykłe wejście
        c = await b.new_context(locale='pl-PL', timezone_id='Europe/Warsaw'); pg = await c.new_page()
        try:
            await pg.goto(URL, timeout=60000, wait_until='domcontentloaded'); await pg.wait_for_timeout(5000); out['1_zwykle'] = pg.url
            out['tytul'] = await pg.title(); out['linkow_h2h'] = await pg.locator('a[href*="/h2h/"]').count()
            await pg.screenshot(path=png)
            # 2) przełączenie strony na English i ponowne wejście
            try:
                await pg.locator('a:has-text("English")').first.click(timeout=8000, force=True); await pg.wait_for_timeout(4000)
            except Exception as e: out['2_klik_blad'] = str(e)[:200]
            await pg.goto(URL, timeout=60000, wait_until='domcontentloaded'); await pg.wait_for_timeout(3000); out['2_po_english'] = pg.url
            ck = [k for k in await c.cookies() if 'oddsportal' in k['domain']]
            out['ciastka'] = [(k['name'], k['value'][:60]) for k in ck]
            if '/pl/' not in pg.url: json.dump(ck, open(plik_ciastek, 'w'))
        except Exception as e: out['blad1'] = f'{type(e).__name__}: {e}'[:300]
        await c.close()
        # 3) ciasteczko z lokalizacją US
        c = await b.new_context(locale='en-GB', timezone_id='Europe/Warsaw')
        await c.add_cookies([{'name': 'op_resolvedGeo', 'value': 'US', 'domain': '.oddsportal.com', 'path': '/'}]); pg = await c.new_page()
        try:
            await pg.goto(URL, timeout=60000, wait_until='domcontentloaded'); await pg.wait_for_timeout(3000); out['3_geo_us'] = pg.url
            if '/pl/' not in pg.url and '/pl/' in out.get('2_po_english', '/pl/'):
                json.dump([{'name': 'op_resolvedGeo', 'value': 'US', 'domain': '.oddsportal.com', 'path': '/'}], open(plik_ciastek, 'w'))
        except Exception as e: out['blad3'] = f'{type(e).__name__}: {e}'[:300]
        await b.close()
    print(json.dumps(out, ensure_ascii=False))
asyncio.run(main(sys.argv[1], sys.argv[2]))
"""
CIASTKA = os.path.join(KAT, 'ciastka.json')
LATKA = """
        import json as _j, os as _o
        _p = _o.environ.get('OP_CIASTKA')
        if _p and _o.path.exists(_p):
            try: await context.add_cookies(_j.load(open(_p)))
            except Exception: pass
"""


def _latka():
    """Wersja 89: z polskiego IP OddsPortal przekierowuje na /pl/ – OddsHarvester uznaje to za brak sezonu.
    Łatka w zainstalowanym pakiecie: (a) ciasteczka z pliku OP_CIASTKA (wybór języka English) dokładane do przeglądarki,
    (b) adres z /pl/ traktowany jak ten sam sezon."""
    import glob
    for f in glob.glob(os.path.join(VENV, 'lib', 'python3*', 'site-packages', 'oddsharvester', 'core', 'playwright_manager.py')):
        t = open(f).read()
        if 'OP_CIASTKA' not in t:
            t = t.replace("        await context.add_init_script(VIEW_DATA_HOOK_JS)\n", "        await context.add_init_script(VIEW_DATA_HOOK_JS)\n" + LATKA, 1); open(f, 'w').write(t)
    for f in glob.glob(os.path.join(VENV, 'lib', 'python3*', 'site-packages', 'oddsharvester', 'core', 'odds_portal_scraper.py')):
        t = open(f).read()
        st = 'if urlparse(requested_url).path.rstrip("/") == urlparse(landed_url).path.rstrip("/"):'
        if st in t:
            t = t.replace(st, 'if urlparse(requested_url).path.rstrip("/") == urlparse(landed_url).path.rstrip("/").replace("/pl/", "/", 1):', 1); open(f, 'w').write(t)
        # wersja 92: (c) strona ligi z /pl/ linkuje do kraju jako /pl/football/<kraj>/ (sprawdzone 4.12: test dzienny padł na
        # „League page ... does not exist (no link to its country page)”)
        st = "a[href='/{sport}/{country}/']\""
        if st in t:
            t = t.replace(st, "a[href='/{sport}/{country}/'], a[href='/pl/{sport}/{country}/']\"", 1); open(f, 'w').write(t)
    # wersja 92: (d) wiersze meczów na liście mają adresy /pl/football/h2h/... – bez tego wszystkie odpadały jako „inny sport”
    for f in glob.glob(os.path.join(VENV, 'lib', 'python3*', 'site-packages', 'oddsharvester', 'core', 'listing.py')):
        t = open(f).read()
        st = 'if self.sport_prefix and not href.startswith(self.sport_prefix):'
        if st in t:
            t = t.replace(st, 'if self.sport_prefix and not href.replace("/pl/", "/", 1).startswith(self.sport_prefix):', 1); open(f, 'w').write(t)


def _diagnoza(V):
    """Wersja 89: co widzi przeglądarka serwera na OddsPortal (z polskiego IP) i czy da się wyłączyć przekierowanie na /pl/."""
    skr = os.path.join(KAT, 'diag.py'); png = os.path.join(KAT, 'diag.png'); open(skr, 'w').write(DIAG)
    try:
        r = subprocess.run(['nice', '-n', '19', PY, skr, png, CIASTKA], capture_output=True, text=True, timeout=300)
        try: out = json.loads((r.stdout or '').strip().splitlines()[-1])
        except Exception: out = dict(blad=((r.stderr or '') + (r.stdout or ''))[-2000:])
    except Exception as e: out = dict(blad=str(e)[:500])
    out['czas'] = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'); out['ciastka_zapisane'] = os.path.exists(CIASTKA)
    _wyslij(V, 'surowe/oddsportal/diagnoza.json', out)
    try: _wyslij(V, 'surowe/oddsportal/diagnoza.png', open(png, 'rb').read())
    except Exception: pass
    return out


def _uruchom(cmd, stdout_plik=None, limit=LIMIT_S):
    """Wersja 92: jedno wywołanie OddsHarvestera we własnej grupie procesów; po przekroczeniu czasu zabijamy całą grupę
    (razem z Chromium – nic nie zostaje w pamięci serwera), a krok idzie dalej (wcześniej TimeoutExpired przerywał
    cały krok i para liga × sezon wracała co noc od zera)."""
    import signal
    env = dict(os.environ, OP_CIASTKA=CIASTKA)
    out = open(stdout_plik, 'a') if stdout_plik else subprocess.PIPE
    p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.PIPE if stdout_plik else subprocess.STDOUT, text=True, env=env,
                         start_new_session=True)
    try:
        so, se = p.communicate(timeout=limit); kod = p.returncode; tekst = se if stdout_plik else so
    except subprocess.TimeoutExpired:
        try: os.killpg(p.pid, signal.SIGKILL)
        except Exception: p.kill()
        so, se = p.communicate(); kod = -9; tekst = 'przekroczony czas\n' + ((se if stdout_plik else so) or '')
    finally:
        if stdout_plik: out.close()
    return kod, (tekst or '')[-20000:]


def _baza():
    return ['nice', '-n', '19', os.path.join(VENV, 'bin', 'oddsharvester'), 'historic', '-s', 'football',
            '--headless', '--locale', 'pl-PL', '--timezone', 'Europe/Warsaw']


def _linki_z_pliku(plik):
    try: d = json.load(open(plik))
    except Exception: return []
    if isinstance(d, dict): d = d.get('matches') or d.get('data') or d.get('success') or []
    out = []
    for r in d or []:
        l = r if isinstance(r, str) else (r.get('match_link') or r.get('link') or r.get('url')) if isinstance(r, dict) else None
        if l and l not in out: out.append(l)
    return out


def _rekordy(nd):
    """Mecze zapisane strumieniowo (jeden JSON na wiersz) – przetrwają przerwanie procesu."""
    out = {}
    try:
        for w in open(nd, encoding='utf-8', errors='replace'):
            w = w.strip()
            if not w.startswith('{'): continue
            try: m = json.loads(w)
            except Exception: continue
            if m.get('match_link'): out[m['match_link']] = m
    except FileNotFoundError: pass
    return out


PACZKA = 40                    # meczów na jedno wywołanie (ok. 3–6 min)


def _para(V, s, liga, sz, t0):
    """Wersja 92: jedna para liga × sezon w kawałkach, z wznawianiem. Zwraca True, gdy para skończona."""
    kl = f'{liga}|{sz}'; klucz = liga.replace('football/', '').replace('/', '_') + '_' + sz
    kat = os.path.join(KAT, 'pary'); os.makedirs(kat, exist_ok=True)
    pl_linki = os.path.join(kat, klucz + '.linki.json'); nd = os.path.join(kat, klucz + '.ndjson')
    pomin_plik = os.path.join(kat, klucz + '.pominiete.json')
    linki = _linki_z_pliku(pl_linki) if os.path.exists(pl_linki) else []
    if not linki:
        tmp = os.path.join(kat, klucz + '.linki_tmp.json')
        try: os.remove(tmp)
        except Exception: pass
        kod, log = _uruchom(_baza() + ['-l', liga, '--season', sz, '--links-only', '-f', 'json', '-o', tmp], limit=15 * 60)
        linki = _linki_z_pliku(tmp)
        if not linki:
            p = s.setdefault('proby_par', {}); p[kl] = p.get(kl, 0) + 1
            s['bledy'] = (s.get('bledy') or [])[-20:] + [f'{kl} lista: kod {kod}: {log[-300:]}']
            return p[kl] >= 3                       # trzy nieudane listy → pomijamy parę (np. liga nie istnieje)
        json.dump(linki, open(pl_linki, 'w'))
    try: pominiete = set(json.load(open(pomin_plik)))
    except Exception: pominiete = set()
    while True:
        gotowe = _rekordy(nd)
        reszta = [l for l in linki if l not in gotowe and l not in pominiete]
        s.setdefault('wyniki', {})[kl] = dict(linkow=len(linki), meczow=len(gotowe), pominiete=len(pominiete))
        if not reszta: break
        zostalo = CZAS_KROKU - (time.time() - t0)
        if zostalo < 3 * 60: return False
        paczka = reszta[:PACZKA]; pp = os.path.join(kat, 'paczka.txt'); open(pp, 'w').write('\n'.join(paczka) + '\n')
        kod, log = _uruchom(_baza() + ['--match-links-file', pp, '--season', sz, '-m', '1x2', '--full-scrape', '-c', '3',
                                       '--stream-ndjson'], stdout_plik=nd, limit=int(min(20 * 60, zostalo + 5 * 60)))
        nowe = len(_rekordy(nd)) - len(gotowe)
        if nowe <= 0:                               # paczka nic nie dała – pierwszy mecz paczki odkładamy, żeby nie kręcić się w kółko
            pominiete.add(paczka[0]); json.dump(sorted(pominiete), open(pomin_plik, 'w'))
            s['bledy'] = (s.get('bledy') or [])[-20:] + [f'{kl} paczka: kod {kod}: {log[-300:]}']
            if len(pominiete) > max(30, len(linki) // 3): break      # strona nie oddaje meczów – kończymy z tym, co jest
        _zapisz_stan(s)
    d = _skroc(list(_rekordy(nd).values()))
    if d: _wyslij(V, f'docs/data/archiwum/oddsportal/{klucz}.json.gz', dict(liga=liga, sezon=sz, mecze=d), gz=True)
    s.setdefault('wyniki', {})[kl] = dict(linkow=len(linki), meczow=len(d), pominiete=len(pominiete))
    return True


def krok(V):
    s = _stan(); t0 = time.time()
    os.makedirs(KAT, exist_ok=True)
    if not _instaluj(s): _zapisz_stan(s); _wyslij(V, 'surowe/oddsportal/stan.json', s); return
    _latka()
    if s.get('wersja_rozp') != '92b': s['wersja_rozp'] = '92b'; s['proby_rozp'] = []
    rp = s.get('rozpoznanie') or {}
    if not rp.get('meczow') and len(s.get('proby_rozp') or []) < 8:     # wersja 89: pusta próba nie blokuje już całej nocy
        s.setdefault('proby_rozp', []).append(dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M'))
        s['diagnoza'] = _diagnoza(V)
        plik = os.path.join(KAT, 'rozpoznanie.json')
        try: os.remove(plik)
        except Exception: pass
        kod, log = _zbierz('football/romania/liga-2', '2024-2025', plik, max_strony=1)
        try: d = json.load(open(plik))
        except Exception: d = []
        firmy = collections.Counter(o.get('bookmaker_name') for m in d for o in (m.get('1x2_market') or []))
        s['rozpoznanie'] = dict(czas=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'), meczow=len(d), firmy=firmy.most_common(60), kod=kod, log=log)
        _wyslij(V, 'surowe/oddsportal/rozpoznanie.json', s['rozpoznanie'])
        _zapisz_stan(s); _wyslij(V, 'surowe/oddsportal/stan.json', s)
    try:
        from zoneinfo import ZoneInfo; g = dt.datetime.now(ZoneInfo('Europe/Warsaw')).hour
    except Exception: g = 3
    if 7 <= g < 23: _zapisz_stan(s); return                     # wersja 89: w dzień tylko test, zbieranie lig wyłącznie nocą
    firmy = [f for f, n in ((s.get('rozpoznanie') or {}).get('firmy') or [])]
    if len(firmy) < 3: return                                   # z polskiego IP też za mało firm – nie ma sensu zbierać
    kolejka = [(liga, (SEZONY_ROK if any(x in liga for x in ROK_KALENDARZOWY) else SEZONY)[i]) for i in range(3) for liga in LIGI]   # najpierw ostatni sezon wszystkich lig
    for liga, sz in kolejka:
        kl = f'{liga}|{sz}'
        if kl in s.get('zrobione', []): continue
        if time.time() - t0 > CZAS_KROKU - 3 * 60: break
        try: skonczona = _para(V, s, liga, sz, t0)
        except Exception as e:
            s['bledy'] = (s.get('bledy') or [])[-20:] + [f'{kl}: {type(e).__name__}: {e}'[:300]]; skonczona = False
        if skonczona: s.setdefault('zrobione', []).append(kl)
        _zapisz_stan(s); _wyslij(V, 'surowe/oddsportal/stan.json', s)
        if not skonczona: break
