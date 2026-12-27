# Nocne badanie 27.12.2026, krok 1 (na miejscu): MIEJSCE KLUBU – mieszkańcy i wysokość n.p.m. → lab/uczenie/miejsca.json.
# Mieszkańcy: GeoNames (CC-BY) z paczki PyPI geonamescache (cities1000.json podany jako argument; serwer download.geonames.org zabrania robotów, więc nie stamtąd).
# Wysokość: AWS Terrain Tiles (Registry of Open Data), kafelki terrarium z=10. Klub → miasto: współrzędne z typer/przebieg_dane/miasta.json.
import json, sys, io, math, time, numpy as np, requests
from PIL import Image
M = json.load(open('typer/przebieg_dane/miasta.json')); C = list(json.load(open(sys.argv[1])).values())
la, lo, pp = (np.array([float(c[k] or 0) for c in C]) for k in ('latitude', 'longitude', 'population')); nz = [c['name'] for c in C]
S = requests.Session(); KAF, WY = {}, {}
def wys(a, o, z=10):
    n = 2 ** z; x = (o + 180) / 360 * n; y = (1 - math.asinh(math.tan(math.radians(a))) / math.pi) / 2 * n; k = (int(x), int(y))
    if k not in KAF:
        r = S.get(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{k[0]}/{k[1]}.png', timeout=30); r.raise_for_status(); KAF[k] = np.asarray(Image.open(io.BytesIO(r.content)).convert('RGB')).astype(float); time.sleep(.05)
    q = KAF[k]; i, j = int((y - k[1]) * 256), int((x - k[0]) * 256); q = q[max(i - 3, 0):i + 4, max(j - 3, 0):j + 4]; return max(float(np.median(q[..., 0] * 256 + q[..., 1] + q[..., 2] / 256 - 32768)), 0.)      # mediana okolicy ok. 1 km
for p in sorted({tuple(v) for v in M.values()}):
    r1, r2 = math.radians(p[0]), np.radians(la); d = 12742 * np.arcsin(np.sqrt(np.sin((r2 - r1) / 2) ** 2 + math.cos(r1) * np.cos(r2) * np.sin(np.radians(lo - p[1]) / 2) ** 2))
    b = np.where(d < 6)[0]; i = b[np.argmax(pp[b])] if len(b) else None                   # największa miejscowość do 6 km = miasto klubu
    WY[p] = [int(pp[i]) if i is not None else None, int(pp[d < 30].sum()), round(wys(*p)), nz[i] if i is not None else None]
json.dump({k: WY[tuple(v)] for k, v in M.items()}, open('lab/uczenie/miejsca.json', 'w'), ensure_ascii=False, separators=(',', ':'))
V = sorted(WY.values(), key=lambda v: -v[2]); print('miast', len(WY), 'bez miejscowości', sum(v[0] is None for v in V)); print('najwyżej', [(v[3], v[2]) for v in V[:25]]); print('najludniej', [(v[3], v[0], v[1]) for v in sorted(V, key=lambda v: -(v[0] or 0))[:12]]); print('najmniej', [(v[3], v[0], v[1]) for v in sorted(V, key=lambda v: v[0] or 1e9)[:12]])
