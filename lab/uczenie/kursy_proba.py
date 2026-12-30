# Nocne badanie 30.12.2026, krok 0: skąd i od kiedy ESPN ma kursy przy ZAKOŃCZONYCH meczach (po id meczu). Tylko liczenie pokrycia, bez nauki.
import sys, json, time, collections, random, concurrent.futures as cf; sys.path.insert(0, 'typer')
import nauka_przebieg as N, przebieg as P
W = N.mecze(); print('meczów', len(W), flush=True); random.seed(1); R = collections.defaultdict(list)
for b in W:
    if b.get('s'): R[b['d'][:4]].append(b)
def pc(b):
    j = N.g('summary', event=b['id']) or {}; return b, j.get('pickcenter') or [], j.get('odds') or []
wz = 0; t0 = time.time(); n = 0
with cf.ThreadPoolExecutor(4) as ex:
    for r in sorted(R):
        v = random.sample(R[r], min(60, len(R[r]))); O = list(ex.map(pc, v)); n += len(v); k = [(b, p) for b, p, _ in O if p]
        ml = sum(any((x.get('homeTeamOdds') or {}).get('moneyLine') for x in p) for _, p in k); ou = sum(any(x.get('overUnder') for x in p) for _, p in k)
        print(r, 'z relacją', len(R[r]), 'próba', len(v), 'pickcenter', len(k), '1X2', ml, 'gole', ou, 'odds', sum(bool(o) for *_, o in O), 'dostawcy', collections.Counter((x.get('provider') or {}).get('name') for _, p in k for x in p).most_common(5), flush=True)
        if k and wz < 3 or r == '2026' and k: wz += 1; print('WZÓR', k[-1][0]['d'], k[-1][0]['h'], k[-1][0]['a'], json.dumps(k[-1][1])[:2500], flush=True)
print('tempo zapytań/s', round(n / (time.time() - t0), 1))
for d in ('20261228', '20260315', '20241102', '20220409', '20180407'):
    j = N.g('scoreboard', dates=d, limit=1000) or {}; E = j.get('events', []); k = [e for e in E if e['competitions'][0].get('odds')]; print('scoreboard', d, len(E), 'z kursami', len(k), json.dumps(k[0]['competitions'][0]['odds'])[:800] if k else '', flush=True)
