# Nocne badanie 30.12.2026, krok 1: KURSY sprzed meczu z ESPN (sports.core, po id meczu) → kursy/<rok-miesiąc>.json.gz (cache badanie-kursy-). Można przerwać i wznowić.
# TEMPO: najwyżej 5 zapytań/s i koniec przy pierwszej odmowie (403/429). Pierwsza próba szła ok. 140/s i ESPN słusznie odmówił – nie przyspieszać.
# UWAGA: dostawcy „Bet 365” (id 2000), „bloomberg” (1006) i „… Live Odds” to kursy z KOŃCÓWKI meczu (np. 1.03 na prowadzącego) – nie zapisywać, nie używać.
import sys, os, json, gzip, time, threading, collections, concurrent.futures as cf; sys.path.insert(0, 'typer')
import nauka_przebieg as N
OD, MINUT = '2022-07-01', float(os.environ.get('MINUT', 230)); t0 = time.time(); os.makedirs('kursy', exist_ok=True); zle = collections.Counter()
W = [b for b in N.mecze() if b['d'] >= OD and b.get('s')]; print('meczów do sprawdzenia', len(W), flush=True)
liczba = lambda x: float(x) if isinstance(x, (int, float)) else None
def am(q):                                                                  # kurs amerykański z pola open/close
    try: return float(str((q or {}).get('american')).replace('EVEN', '100'))
    except ValueError: return None
Z = threading.Lock(); nast = [0.]; stop = []
def czekaj():
    with Z: w = max(nast[0], time.time()); nast[0] = w + .2
    time.sleep(max(w - time.time(), 0))
def kursy(i):
    """None = błąd (spróbować kiedyś jeszcze raz), [] = brak kursów."""
    for _ in range(3):
        if stop: return None
        czekaj()
        try:
            r = N.S.get(f'https://sports.core.api.espn.com/v2/sports/soccer/leagues/all/events/{i}/competitions/{i}/odds', timeout=30)
            if r.status_code in (403, 429): zle[r.status_code] += 1; stop.append(1); return None
            if r.status_code == 404: return []
            if r.status_code != 200: zle[r.status_code] += 1; time.sleep(1); continue
            o = []
            for x in r.json().get('items') or []:
                p = x.get('provider') or {}; n = str(p.get('name')); h, a, d = (x.get(k) or {} for k in ('homeTeamOdds', 'awayTeamOdds', 'drawOdds'))
                if str(p.get('id')) in ('2000', '1006') or 'live' in n.lower(): continue
                ml = [liczba(q.get('moneyLine')) for q in (h, d, a)]; g = [liczba(x.get(k)) for k in ('overUnder', 'overOdds', 'underOdds')]; op = x.get('open') or {}
                if ml[0] is None and g[1] is None: continue
                o.append(dict(b=str(p.get('id')), n=n, ml=ml, g=g, ot=[am((h.get('open') or {}).get('moneyLine')), am(op.get('draw')), am((a.get('open') or {}).get('moneyLine'))]))
            return o
        except Exception as e: zle[type(e).__name__] += 1; time.sleep(2)
    return None
M = collections.defaultdict(list)
for b in W: M[b['d'][:7]].append(b['id'])
n = 0
with cf.ThreadPoolExecutor(3) as ex:
    for m in sorted(M, reverse=True):
        f = f'kursy/{m}.json.gz'; K = json.load(gzip.open(f)) if os.path.exists(f) else {}; C = [i for i in M[m] if i not in K]
        if time.time() - t0 > MINUT * 60: print('koniec czasu przed', m); break
        for i, o in zip(C, ex.map(kursy, C)):
            n += 1
            if o is not None: K[i] = o
        with gzip.open(f + '.t', 'wt') as h: json.dump(K, h)
        os.replace(f + '.t', f); print(m, 'mecze', len(M[m]), 'z 1X2', sum(any(x['ml'][0] and x['ml'][2] for x in K.get(i, [])) for i in M[m]), 'z golami', sum(any(x['g'][1] and x['g'][2] for x in K.get(i, [])) for i in M[m]), 'min', round((time.time() - t0) / 60, 1), 'błędy', dict(zle), flush=True)
        if stop: print('serwer odmawia – przerywam'); break
print('zapytań', n, 'bukmacherzy', collections.Counter(x['n'] for f in os.listdir('kursy') for q in json.load(gzip.open('kursy/' + f)).values() for x in q).most_common(20))
