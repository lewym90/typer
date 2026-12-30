# Nocne badanie 30.12.2026, krok 0: jakie kursy ESPN ma przy ZAKOŃCZONYCH meczach (pole odds w summary oraz API sports.core) i czy są sprzed meczu. Tylko podgląd, bez nauki.
import sys, json, time, collections, random, concurrent.futures as cf; sys.path.insert(0, 'typer')
import nauka_przebieg as N, przebieg as P
W = N.mecze(); random.seed(1); R = collections.defaultdict(list)
for b in W:
    if b.get('s'): R[b['d'][:4]].append(b)
def bez(x):
    if isinstance(x, dict): return {k: bez(v) for k, v in x.items() if k not in ('links', 'link', 'logos', '$ref', 'team', 'uid')}
    return [bez(v) for v in x] if isinstance(x, list) else x
def core(i):
    try: r = N.S.get(f'https://sports.core.api.espn.com/v2/sports/soccer/leagues/all/events/{i}/competitions/{i}/odds', timeout=30); return r.status_code, r.json() if r.status_code == 200 else None
    except Exception as e: return str(e)[:80], None
def pc(b): return b, (N.g('summary', event=b['id']) or {}).get('odds') or [], core(b['id'])
with cf.ThreadPoolExecutor(4) as ex:
    for r in ('2013', '2016', '2019', '2021', '2023', '2024', '2025', '2026'):
        O = list(ex.map(pc, random.sample(R[r], 40))); print('=====', r, 'odds', sum(bool(o) for _, o, _ in O), 'core', collections.Counter(c[0] for *_, c in O), 'core z pozycjami', sum(bool(c[1] and c[1].get('items')) for *_, c in O), 'dostawcy', collections.Counter((x.get('provider') or {}).get('name') for *_, c in O for x in (c[1] or {}).get('items', [])).most_common(6), flush=True)
        for b, o, c in [x for x in O if x[1]][:2]: print('ODDS', b['d'], b['h'], b['a'], b['gh'], b['ga'], json.dumps(bez(o))[:1300], flush=True)
        for b, o, c in [x for x in O if x[2][1] and x[2][1].get('items')][:2]: print('CORE', b['d'], b['h'], b['a'], b['gh'], b['ga'], json.dumps(bez(c[1]['items']))[:1800], flush=True)
