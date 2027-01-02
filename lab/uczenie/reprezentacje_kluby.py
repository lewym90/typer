# Nocne badanie 2.01.2027, krok 2: czy grupa „reprezentacje” szkodzi meczom KLUBÓW (w reprezentacje.py na 2018–21 „2” miało −25, z −4,3; w 2022–26 −1)?
# z liczone po meczach nie widzi losowości startu uczenia, więc tu 3 niezależne starty i porównanie z szumem „ten sam model, inny start”.
# WARUNEK ZAPISANY PRZED URUCHOMIENIEM: sezony 2024/25–2026/27 (tyle danych, co dziś), pełny model, kluby: średnia z 3 startów w żadnym pytaniu nie gorsza niż −10. Inaczej kluby zostają na modelu bez tej grupy.
import torch
exec(open('lab/uczenie/reprezentacje.py').read().split('# ------------------------------------------------ sprawdzian')[0])
ILE = {'1': 400, '2': 450, 'BTTS': 330, 'O25': 260}; CE = list(ILE); w4 = os.cpu_count() or 2; ll = lambda p, y: -(y * np.log(np.clip(p, 1e-3, .999)) + (1 - y) * np.log(1 - np.clip(p, 1e-3, .999))); ms = torch.manual_seed; XV = np.hstack([X, V]); WY = collections.defaultdict(list)
for s0 in (2026, 2025, 2024, 2018, 2019, 2020, 2021):
    ta, tb = P.dzien(f'{s0}-07-10T00:00') - (40 if s0 % 2 == 0 else 0), P.dzien(f'{s0 + 1}-07-10T00:00') - (40 if s0 % 2 else 0); tr, te = ok & (t < ta), ok & (t >= ta) & (t < tb); o = '2024–26' if s0 >= 2024 else '2018–21'; ST = {}
    for z in (1, 2, 3):
        for nz, A in (('bez', X), ('z', XV)):
            torch.manual_seed = lambda s, z=z, k=(nz == 'z'): ms(s + 1000 * z + 500 * k); S = N.licz_sieci(N.ucz_sieci(A, Y, t, tr), A[te]); torch.manual_seed = ms
            for c in CE:
                T = np.mean([lgb.train(dict(N.PAR, objective='binary', seed=1000 * z + 500 * (nz == 'z') + s, num_threads=w4), lgb.Dataset(A[tr], Y[c][tr]), ILE[c]).predict(A[te]) for s in range(3)], 0); ST[(z, nz, c)] = ll(.5 * T + .5 * S[:, N.KOL.index(c)], Y[c][te])
    k = ~kr[te]
    for c in CE:
        for z in (1, 2, 3): WY[(o, 'kluby', c, z)].append((ST[(z, 'bez', c)] - ST[(z, 'z', c)])[k]); WY[(o, 'kadry', c, z)].append((ST[(z, 'bez', c)] - ST[(z, 'z', c)])[~k]); WY[(o, 'szum: bez kontra bez', c, z)].append((ST[(z, 'bez', c)] - ST[(z % 3 + 1, 'bez', c)])[k])
    print(s0, 'kluby', int(k.sum()), {c: [round(1e5 * float(WY[(o, 'kluby', c, z)][-1].mean())) for z in (1, 2, 3)] for c in CE}, 'szum', {c: [round(1e5 * float(WY[(o, 'szum: bez kontra bez', c, z)][-1].mean())) for z in (1, 2, 3)] for c in CE}, flush=True)
for o in ('2024–26', '2018–21'):
    for g in ('kluby', 'kadry', 'szum: bez kontra bez'): print('WYNIK', o, g, {c: '%+.0f' % np.mean(v) + ' ' + str([round(x) for x in v]) for c in CE for v in [[1e5 * float(np.concatenate(WY[(o, g, c, z)]).mean()) for z in (1, 2, 3)]]}, flush=True)
