"""Wersja 95 – TYPY Z INTERNETU: czytanie archiwum Radaru typerów na serwerze (tryb k.py --radar-typy, raz dziennie ok. 22:00).

Radar od 5.10.2026 zapisuje 3× dziennie strony z typami z ~22 serwisów (/opt/typer/radar/<dzień>/<GGMM>_<źródło>_<n>.html.gz).
Tu każdą stronę czytają parsery z typer/radar_parsery/ (pobierane z repozytorium), a typy (źródło, typer, mecz, typ, kurs,
pewność, ilu typerów) trafiają do repozytorium jako docs/data/archiwum/radar_typy/<dzień>.csv.gz – małe pliki, do rozliczenia
każdego typera i serwisu na wynikach (typer/typerzy.py w GitHubie).
Bezpieczeństwo: osobne środowisko /opt/typer/op (bs4 + lxml), nice 19, limit 25 min na wywołanie; dni już przeczytane pomijane
(dzisiejszy i wczorajszy czytany ponownie – dochodzą nowe migawki).
"""
import os, sys, csv, io, json, gzip, time, base64, subprocess, datetime as dt

ARCH = '/opt/typer/radar'
KAT = '/opt/typer/radar_typy'
VENV = '/opt/typer/op'
PY = os.path.join(VENV, 'bin', 'python')
STAN = os.path.join(KAT, 'stan.json')
POLA = ['dzien', 'migawka', 'zrodlo', 'typer', 'h', 'a', 'liga', 'start', 'typ', 'typ_raw', 'kurs', 'proc', 'ile_typerow', 'ile_w_rynku',
        'wynik_przewidywany', 'sport', 'rodzaj', 'stawka', 'bukmacher', 'typer_skutecznosc', 'typer_yield', 'rozliczenie', 'wynik_koncowy']


def _wyslij(V, sciezka, tresc):
    import requests
    try: token = open(V.TOKEN_PLIK).read().strip()
    except Exception: return False
    h = {'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json', 'User-Agent': 'typer-vps'}
    api = f'https://api.github.com/repos/{V.REPO}/contents/{sciezka}'
    for _ in range(3):
        try:
            r = requests.get(api, headers=h, timeout=20); sha = r.json().get('sha') if r.status_code == 200 else None
            body = dict(message=f'Typy z internetu {sciezka.rsplit("/", 1)[-1]}', content=base64.b64encode(tresc).decode())
            if sha: body['sha'] = sha
            r = requests.put(api, headers=h, json=body, timeout=60)
            if r.status_code in (200, 201): return True
        except Exception: pass
        time.sleep(5)
    return False


def _pobierz_parsery(V):
    """Pliki typer/radar_parsery/*.py z repozytorium → /opt/typer/radar_typy/radar_parsery/."""
    import requests
    try: token = open(V.TOKEN_PLIK).read().strip()
    except Exception: token = None
    h = {'User-Agent': 'typer-vps', 'Accept': 'application/vnd.github+json'}
    if token: h['Authorization'] = f'Bearer {token}'
    cel = os.path.join(KAT, 'radar_parsery'); os.makedirs(cel, exist_ok=True)
    lista = requests.get(f'https://api.github.com/repos/{V.REPO}/contents/typer/radar_parsery', headers=h, timeout=30).json()
    for f in lista:
        if not str(f.get('name', '')).endswith('.py'): continue
        r = requests.get(f['download_url'], timeout=30); r.raise_for_status()
        open(os.path.join(cel, f['name']), 'wb').write(r.content)
    return [f['name'][:-3] for f in lista if str(f.get('name', '')).endswith('.py') and not f['name'].startswith('_')]


CZYTNIK = r'''
import sys, os, csv, gzip, json, importlib, io
sys.path.insert(0, sys.argv[1])
dzien, katalog, wyj = sys.argv[2], sys.argv[3], sys.argv[4]
POLA = json.loads(sys.argv[5])
mods, bledy, ile = {}, {}, {}
widziane = set()
out = io.StringIO(); w = csv.DictWriter(out, fieldnames=POLA, extrasaction='ignore'); w.writeheader()
for f in sorted(os.listdir(katalog)):
    if not f.endswith('.html.gz'): continue
    czesci = f[:-8].split('_')
    if len(czesci) < 3: continue
    mig, zrodlo = czesci[0], '_'.join(czesci[1:-1])
    try:
        if zrodlo not in mods: mods[zrodlo] = importlib.import_module('radar_parsery.' + zrodlo)
        m = mods[zrodlo]
        if m is None: continue
        html = gzip.open(os.path.join(katalog, f)).read().decode('utf-8', 'replace')
        for t in m.parse(html, dzien) or []:
            k = (zrodlo, t.get('typer'), t.get('h'), t.get('a'), t.get('typ_raw'), t.get('start'))
            if k in widziane: continue
            widziane.add(k); t = dict(t, dzien=dzien, migawka=mig, zrodlo=zrodlo)
            w.writerow({p: t.get(p) for p in POLA}); ile[zrodlo] = ile.get(zrodlo, 0) + 1
    except ModuleNotFoundError: mods[zrodlo] = None
    except Exception as e: bledy[zrodlo] = f'{type(e).__name__}: {e}'[:200]
open(wyj, 'wb').write(gzip.compress(out.getvalue().encode()))
print(json.dumps(dict(ile=ile, bledy=bledy)))
'''


def krok(V):
    t0 = time.time(); os.makedirs(KAT, exist_ok=True)
    try: s = json.load(open(STAN))
    except Exception: s = dict(zrobione={}, bledy=[])
    if not os.path.exists(PY):
        subprocess.run([sys.executable, '-m', 'venv', VENV], timeout=300)
    r = subprocess.run([PY, '-c', 'import bs4, lxml'], capture_output=True)
    if r.returncode: subprocess.run([PY, '-m', 'pip', 'install', '-q', 'beautifulsoup4', 'lxml'], timeout=900)
    try: _pobierz_parsery(V)
    except Exception as e: s['bledy'] = (s.get('bledy') or [])[-10:] + [f'parsery: {e}'[:200]]; json.dump(s, open(STAN, 'w')); return
    skr = os.path.join(KAT, 'czytnik.py'); open(skr, 'w').write(CZYTNIK)
    dzis = dt.date.today(); swieze = {dzis.isoformat(), (dzis - dt.timedelta(days=1)).isoformat()}
    dni = sorted(d for d in os.listdir(ARCH) if len(d) == 10 and d[4] == '-') if os.path.isdir(ARCH) else []
    for d in dni:
        if time.time() - t0 > 25 * 60: break
        if d in s['zrobione'] and d not in swieze: continue
        wyj = os.path.join(KAT, f'{d}.csv.gz')
        try:
            r = subprocess.run(['nice', '-n', '19', PY, skr, KAT, d, os.path.join(ARCH, d), wyj, json.dumps(POLA)],
                               capture_output=True, text=True, timeout=900)
            info = json.loads((r.stdout or '').strip().splitlines()[-1]) if r.stdout.strip() else dict(blad=(r.stderr or '')[-300:])
        except Exception as e: info = dict(blad=str(e)[:300])
        if os.path.exists(wyj) and _wyslij(V, f'docs/data/archiwum/radar_typy/{d}.csv.gz', open(wyj, 'rb').read()):
            s['zrobione'][d] = dict(info, czas=dt.datetime.now().strftime('%Y-%m-%d %H:%M'))
        json.dump(s, open(STAN, 'w'))
    _wyslij(V, 'surowe/radar/typy_stan.json', json.dumps(s, ensure_ascii=False, indent=1).encode())
