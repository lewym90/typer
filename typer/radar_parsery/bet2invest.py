"""bet2invest (bet2invest.com/tipsters, /en/tipsters, /en-gb/tipsters, /es/tipsters) – brak typów.

Zarchiwizowane strony to RANKING typerów (Nuxt, __NUXT_DATA__): nazwa, ROI, zysk, CLV, liczba zakładów,
obserwujący – bez pojedynczych typów (feedStore.bets = []). Strona /tips pokazuje tylko „Match for subscribers
only … Create a free account to see the tips” – mecz i typ ukryte nawet w danych SSR.
parse() zwraca [] (gdyby w __NUXT_DATA__ pojawiły się obiekty zakładów z nazwami drużyn, czytamy je ostrożnie).
"""
import re
import json

ZRODLO = 'bet2invest'


def _res(d, v, depth=0):
    if depth > 8:
        return None
    if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < len(d):
        x = d[v]
    else:
        return v
    if isinstance(x, dict):
        return {k: _res(d, w, depth + 1) for k, w in x.items()}
    if isinstance(x, list):
        if x and isinstance(x[0], str) and x[0] in ('Reactive', 'ShallowReactive', 'Ref', 'ShallowRef', 'EmptyRef'):
            return _res(d, x[1], depth + 1) if len(x) > 1 else None
        return [_res(d, w, depth + 1) for w in x]
    return x


def parse(html: str, data: str) -> list:
    out = []
    try:
        m = re.search(r'<script[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', html or '', re.S)
        if not m:
            return []
        d = json.loads(m.group(1))
        for i, x in enumerate(d):
            if not (isinstance(x, dict) and ('homeTeam' in x or 'home' in x) and ('price' in x or 'odds' in x)):
                continue
            try:
                b = _res(d, i)
                h = b.get('homeTeam') or b.get('home')
                a = b.get('awayTeam') or b.get('away')
                if isinstance(h, dict):
                    h = h.get('name')
                if isinstance(a, dict):
                    a = a.get('name')
                if not (isinstance(h, str) and isinstance(a, str)):
                    continue
                k = b.get('price') or b.get('odds')
                out.append({'zrodlo': ZRODLO, 'typer': None, 'h': h, 'a': a, 'liga': None, 'start': None,
                            'typ': None, 'typ_raw': json.dumps({kk: b.get(kk) for kk in ('market', 'side', 'points')}),
                            'kurs': float(k) if isinstance(k, (int, float)) and k > 1 else None, 'proc': None,
                            'ile_typerow': None, 'wynik_przewidywany': None})
            except Exception:
                continue
    except Exception:
        return []
    return out
