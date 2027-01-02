# -*- coding: utf-8 -*-
"""Wersja 132 – SKANER CAŁEJ OFERTY: z kursów Pinnacle (zwycięzca, gole, handicapy, gole drużyn) powstaje rozkład wszystkich wyników meczu,
a z niego uczciwa szansa każdego z ok. 50 rodzajów zakładów na cały mecz. Typ powstaje, gdy polska firma płaci wyraźnie więcej.
Sprawdzone na 3,8 mln kursów Superbetu (18,2 tys. meczów, 10–12.2026): obiecane szanse zgadzają się z wynikami w każdym rodzaju zakładu
(np. obie strzelą 49,9% / 49,9%, mecz i gole 22,3% / 22,3%). Kursy muszą być z TEJ SAMEJ chwili: gdy cena Pinnacle jest o 3 h starsza,
przewaga znika (zwrot 0,95), gdy późniejsza – jest złudna. Zakłady na połowy pominięte (brak wyniku do przerwy do rozliczenia).
Klucz typu: 'SK|<rynek>|<wybór>' ({H} = gospodarz, {A} = gość); rynki podstawowe mają zwykłe klucze ('1', 'Over 2.5'…)."""
import math, re
import numpy as np

K = 11
GH, GA = [x.ravel() for x in np.meshgrid(np.arange(K), np.arange(K), indexing='ij')]
_LF = np.array([math.lgamma(k + 1) for k in range(K)])
_DC = ((GH == 0) & (GA == 0)) * 1. + ((GH == 1) & (GA == 1)) - ((GH == 0) & (GA == 1)) - ((GH == 1) & (GA == 0))
_F = np.stack([GH, GA, _DC]).astype(float)                                # cechy wykładnicze rozkładu
STAN = {}


def siatka(t):
    """t = [log goli gosp., log goli gościa, korekta niskich wyników] → szanse wszystkich wyników."""
    L = t[0] * GH + t[1] * GA + t[2] * _DC - _LF[GH] - _LF[GA]; L -= L.max(); P = np.exp(L); return P / P.sum()


def bez_marzy(*k):
    q = np.array([1 / float(x) for x in k])
    if q.sum() <= 1.0005: return q / q.sum()
    a, b = .5, 3.
    for _ in range(40):
        m = (a + b) / 2
        if (q ** m).sum() > 1: a = m
        else: b = m
    q = q ** a; return q / q.sum()


def dopasuj(r):
    """Kursy Pinnacle jednego meczu (klucze ml|0, tot|0|x, spr|0|x, tt|0|strona|x) → parametry siatki albo None."""
    T = []
    ml = r.get('ml|0') or {}
    if not all(ml.get(x) for x in ('home', 'draw', 'away')): return None
    q = bez_marzy(ml['home'], ml['draw'], ml['away']); T += [(GH > GA, q[0], 3), (GH == GA, q[1], 3), (GH < GA, q[2], 3)]; gole = False
    for kl, v in r.items():
        c = kl.split('|')
        if len(c) < 3 or c[1] != '0': continue
        try: l = float(c[-1])
        except ValueError: continue
        if abs(l % 1 - .5) > 1e-6: continue
        if c[0] == 'tot' and .5 <= l <= 4.5 and v.get('over') and v.get('under'): T.append((GH + GA > l, bez_marzy(v['over'], v['under'])[0], 2)); gole = True
        elif c[0] == 'tt' and l <= 2.5 and v.get('over') and v.get('under'): T.append(((GH if c[2] == 'home' else GA) > l, bez_marzy(v['over'], v['under'])[0], 1))
        elif c[0] == 'spr' and abs(l) <= 2.5 and v.get('home') and v.get('away'): T.append((GH - GA + l > 0, bez_marzy(v['home'], v['away'])[0], 1))
    if not gole: return None
    M = np.array([x[0] for x in T], float); p = np.clip([x[1] for x in T], .005, .995); w = np.sqrt([x[2] for x in T]); y = np.log(p / (1 - p)); t = np.array([.35, .1, .06]); lam = 1e-3; pop = None
    def blad(t):
        P = siatka(t); q = np.clip(M @ P, 1e-5, 1 - 1e-5); return P, q, np.concatenate([w * (np.log(q / (1 - q)) - y), [(t[2] - .06) * 1.4]])
    P, q, e = blad(t)
    for _ in range(40):
        E = _F @ P; J = ((M * P) @ _F.T - q[:, None] * E) / (q * (1 - q))[:, None] * w[:, None]; J = np.vstack([J, [0, 0, 1.4]]); A = J.T @ J
        kr = np.linalg.solve(A + lam * np.diag(np.diag(A)), J.T @ e); P2, q2, e2 = blad(t - kr)
        if (e2 ** 2).sum() < (e ** 2).sum(): t, P, q, e, lam = t - kr, P2, q2, e2, lam / 4
        else: lam *= 6
        if np.abs(kr).max() < 1e-5: break
    return [round(float(x), 4) for x in t] if np.abs(q - p).max() < .06 else None          # kursy, których nie da się pogodzić = pomyłka w ofercie


def _w(o, x, y):
    return {'h': x > y, '1': x > y, 'a': x < y, '2': x < y, 'x': x == y, 'remis': x == y, '1x': x >= y, 'x2': x <= y, '12': x != y}.get(o.strip().lower().strip('{}'))


def _ou(o, g):
    m = re.fullmatch(r'(poniżej|powyżej)\s*(\d+\.5)', o.strip().lower()); return None if not m else (g < float(m[2]) if m[1] == 'poniżej' else g > float(m[2]))


def _zak(o, g):
    o = o.strip(); m = re.fullmatch(r'(\d+)-(\d+)', o)
    if m: return (g >= int(m[1])) & (g <= int(m[2]))
    m = re.fullmatch(r'(\d+)(\+?)', o); return None if not m else (g >= int(m[1]) if m[2] else g == int(m[1]))


def _tn(o, v): return {'tak': v, 'nie': ~v}.get(o.strip().lower())
def _i(a, b): return None if a is None or b is None else a & b
def _lub(a, b): return None if a is None or b is None else a | b


def maska(n, o, h, a):
    """Które wyniki (h, a) dają wygraną. None = zakładu nie obsługujemy."""
    N = re.sub(r'\s+', ' ', n.strip().lower()); N = re.sub(r' \(\d+\.5\)$', '', N); g = h + a; bt = (h > 0) & (a > 0); W = lambda x: _w(x, h, a)
    if 'połow' in N: return None
    Pp = [p.strip() for p in re.split(r'\s+&\s+|\s+i\s+', o)]; L = [p.strip() for p in re.split(r'\s+lub\s+', o)]
    if N in ('mecz', 'podwójna szansa'): return W(o)
    if N == 'liczba goli': return _ou(o, g)
    if N == 'obie drużyny strzelą': return _tn(o, bt)
    if N == 'dokładny wynik': m = re.fullmatch(r'(\d+):(\d+)', o.strip()); return None if not m else (h == int(m[1])) & (a == int(m[2]))
    if N in ('przedział goli', 'dokładna liczba goli'): return _zak(o, g)
    for t, z, wy in (('{h}', h, h > a), ('{a}', a, h < a)):
        if N in (f'{t} - liczba goli', f'liczba goli - {t}'): return _ou(o, z)
        if N == f'{t} strzeli gola': return _tn(o, z > 0)
        if N in (f'{t} - dokładna liczba goli', f'dokładna liczba goli - {t}', f'{t} - przedział goli'): return _zak(o, z)
        if N == f'{t} wygra lub obie drużyny strzelą gola': return _tn(o, wy | bt)
        if N == f'{t} wygra lub którakolwiek drużyna zachowa czyste konto': return _tn(o, wy | ~bt)
        m = re.fullmatch(re.escape(t) + r' wygra lub (poniżej|powyżej) x goli w meczu', N)
        if m: q = re.fullmatch(r'(\d+\.5) - (Tak|Nie)', o); return None if not q else _tn(q[2], wy | _ou(f'{m[1]} {q[1]}', g))
        if N == f'mecz & {t} liczba goli': return _i(W(Pp[0]), _ou(Pp[1], z)) if len(Pp) == 2 else None
    if N == 'nieparzysta/parzysta liczba goli': return {'nieparzysta': g % 2 == 1, 'parzysta': g % 2 == 0}.get(o.lower())
    m = re.fullmatch(r'obie drużyny strzelą gola (&|lub) powyżej (\d\.5) gola', N)
    if m: return _tn(o, bt & (g > float(m[2])) if m[1] == '&' else bt | (g > float(m[2])))
    if N == 'obie drużyny strzelą powyżej 1.5 gola': return _tn(o, (h > 1) & (a > 1))
    if N == 'handicap': m = re.fullmatch(r'\{([HA])\} \(([+-]?\d+\.5)\)', o); return None if not m else (h - a if m[1] == 'H' else a - h) + float(m[2]) > 0
    if N == 'handicap 1x2':
        m = re.fullmatch(r'(\{H\}|\{A\}|Remis) \((\d+):(\d+)\)', o)
        if not m: return None
        r = h + int(m[2]) - a - int(m[3]); return r > 0 if m[1] == '{H}' else r < 0 if m[1] == '{A}' else r == 0
    if N == 'mecz lub liczba goli': return _lub(W(L[0]), _ou(L[1], g)) if len(L) == 2 else None
    if len(Pp) != 2: return None
    if N in ('mecz & obie drużyny strzelą', 'podwójna szansa & obie drużyny strzelą'): return _i(W(Pp[0]), _tn(Pp[1], bt))
    if N in ('mecz & liczba goli', 'podwójna szansa & liczba goli'): return _i(W(Pp[0]), _ou(Pp[1], g))
    if N in ('mecz & przedział goli', 'podwójna szansa & przedział goli'): return _i(W(Pp[0]), _zak(Pp[1], g))
    if N == 'liczba goli & obie drużyny strzelą': return _i(_ou(Pp[0], g), _tn(Pp[1], bt))
    return None


# ---------------------------------------------------------------- klucze i opisy
def klucz(n, o):
    """Nazwa rynku i wybór z oferty (z {H}/{A} zamiast nazw) → nasz klucz."""
    N = re.sub(r' \(\d+\.5\)$', '', re.sub(r'\s+', ' ', n.strip())); O = o.strip(); l = N.lower(); s = O.lower()
    st = lambda x: {'1': '{H}', '2': '{A}', 'x': 'remis', 'remis': 'remis', '{h}': '{H}', '{a}': '{A}'}.get(x.strip().lower(), x.strip())
    if l == 'mecz': return {'{H}': '1', '{A}': '2', 'remis': 'X'}.get(st(O))
    if l == 'podwójna szansa' and O.upper() in ('1X', 'X2', '12'): return O.upper()
    if l == 'obie drużyny strzelą' and s in ('tak', 'nie'): return 'BTTS Tak' if s == 'tak' else 'BTTS Nie'
    m = re.fullmatch(r'(poniżej|powyżej)\s*(\d+\.5)', s)
    if m and l == 'liczba goli' and m[2] in ('1.5', '2.5', '3.5'): return ('Over ' if m[1] == 'powyżej' else 'Under ') + m[2]
    if m and m[1] == 'powyżej' and m[2] in ('0.5', '1.5') and l in ('{h} - liczba goli', 'liczba goli - {h}', '{a} - liczba goli', 'liczba goli - {a}'): return ('H o' if '{h}' in l else 'A o') + m[2]
    if l in ('{h} strzeli gola', '{a} strzeli gola') and s == 'tak': return 'H o0.5' if '{h}' in l else 'A o0.5'
    if l.startswith('liczba goli - {'): N = '{' + N[-2].upper() + '} - liczba goli'
    for z in (' & ', ' lub '):
        if z in O and l.split(z.strip())[0].strip() in ('mecz', 'podwójna szansa'): a, b = O.split(z, 1); O = st(a) + z + b.strip()
    return f'SK|{N}|{O}'


def z_klucza(k):
    """Nasz klucz → (rynek, wybór) do maska()."""
    if k.startswith('SK|'): _, n, o = k.split('|', 2); return n, o
    if k in ('1', 'X', '2'): return 'Mecz', k
    if k in ('1X', 'X2', '12'): return 'Podwójna szansa', k
    if k.startswith('BTTS'): return 'Obie drużyny strzelą', k.split()[1]
    m = re.fullmatch(r'(Over|Under) (\d+\.5)', k)
    if m: return 'Liczba goli', ('powyżej ' if m[1] == 'Over' else 'poniżej ') + m[2]
    m = re.fullmatch(r'([HA]) ([ou])(\d+\.5)', k)
    if m: return '{%s} - liczba goli' % m[1], ('powyżej ' if m[2] == 'o' else 'poniżej ') + m[3]
    return None


def szansa(t, k):
    """Uczciwa szansa zakładu k w meczu o parametrach siatki t."""
    z = z_klucza(k)
    if not z or not t: return None
    m = maska(*z, GH, GA); return None if m is None else float(siatka(t)[m].sum())


def trafiony(k, gh, ga):
    z = z_klucza(k); m = maska(*z, np.array([gh]), np.array([ga])) if z else None; return None if m is None else bool(m[0])


def _gol(x): x = int(x); return 'gol' if x == 1 else 'gole' if x in (2, 3, 4) else 'goli'


def _ou_pl(s, kto=''):
    m = re.fullmatch(r'(poniżej|powyżej)\s*(\d+)\.5', s.strip().lower())
    if not m: return s
    n = int(m[2]); return f'padną co najmniej {n + 1} {_gol(n + 1)}' if m[1] == 'powyżej' and n else 'padnie gol' if m[1] == 'powyżej' else f'{"padną" if n in (2, 3, 4) else "padnie"} najwyżej {n} {_gol(n)}' if n else 'nie padnie żaden gol'


def _dr(d, st, x):
    if st == 'powyżej': return f'{d} strzeli co najmniej {x + 1} {_gol(x + 1)}' if x else f'{d} strzeli gola'
    return f'{d} strzeli najwyżej {x} {"gola" if x == 1 else _gol(x)}' if x else f'{d} nie strzeli gola'


# tylko zakłady, które da się powiedzieć jednym zwykłym zdaniem
RYNKI_TYPOW = {'mecz', 'podwójna szansa', 'liczba goli', 'obie drużyny strzelą', 'mecz & liczba goli', 'podwójna szansa & liczba goli', 'mecz & obie drużyny strzelą', 'podwójna szansa & obie drużyny strzelą', 'mecz & przedział goli', 'podwójna szansa & przedział goli',
               'mecz lub liczba goli', 'liczba goli & obie drużyny strzelą', 'przedział goli', '{h} - liczba goli', '{a} - liczba goli', '{h} strzeli gola', '{a} strzeli gola', 'handicap', 'mecz & {h} liczba goli', 'mecz & {a} liczba goli',
               'obie drużyny strzelą gola & powyżej 2.5 gola', 'obie drużyny strzelą gola & powyżej 3.5 gola', 'obie drużyny strzelą gola lub powyżej 2.5 gola', 'obie drużyny strzelą gola lub powyżej 3.5 gola'}


def do_typu(k):
    z = z_klucza(k); N = z[0].lower() if z else ''; return N in RYNKI_TYPOW and not (N.startswith('obie drużyny strzelą gola') and z[1].lower() == 'nie')


_MASKI = {}


def zakladki(t, oferta):
    """oferta = [(rynek, wybór, kurs)] z {H}/{A} → [(klucz, szansa, kurs)] tylko dla zakładów, które mogą być typem."""
    P = siatka(t); o = {}
    for n, w, k in oferta:
        q = (n, w)
        if q not in _MASKI:
            try: kl = klucz(n, w); z = z_klucza(kl) if kl else None; m = maska(*z, GH, GA) if z and do_typu(kl) else None
            except Exception: kl = m = None
            _MASKI[q] = (kl, m)
        kl, m = _MASKI[q]
        if m is None: continue
        if kl not in o or k > o[kl][1]: o[kl] = (float(P[m].sum()), k)
    return [(kl, p, k) for kl, (p, k) in o.items()]


def z_serwera(x):
    """Klucz kursu z polskiego serwera (STS, Fortuna, Betclic: '1 & o2.5', 'H -1.5', 'BTTS & o2.5', 'A o1.5') → (rynek, wybór)."""
    ou = lambda s: {'o': 'powyżej ', 'u': 'poniżej '}[s[0]] + s[1:]
    if x in ('1', 'X', '2'): return 'Mecz', x
    if x in ('1X', 'X2', '12'): return 'Podwójna szansa', x
    if x in ('BTTS Tak', 'BTTS Nie'): return 'Obie drużyny strzelą', x[5:].lower()
    m = re.fullmatch(r'(Over|Under) (\d+\.5)', x)
    if m: return 'Liczba goli', ou(m[1][0].lower() + m[2])
    m = re.fullmatch(r'(1X|X2|12|1|X|2) & ([ou]\d+\.5)', x)
    if m: return ('Podwójna szansa' if len(m[1]) == 2 else 'Mecz') + ' & liczba goli', f'{m[1]} & {ou(m[2])}'
    m = re.fullmatch(r'BTTS & o([23]\.5)', x)
    if m: return f'Obie drużyny strzelą gola & powyżej {m[1]} gola', 'tak'
    m = re.fullmatch(r'([HA]) ([ou]\d+\.5)', x)
    if m: return '{%s} - liczba goli' % m[1], ou(m[2])
    m = re.fullmatch(r'([HA]) ([+-]\d+\.5)', x)
    if m: return 'Handicap', '{%s} (%s)' % (m[1], m[2].lstrip('+'))
    return None


def opis(k, H, A):
    """Zwykłe zdanie po polsku."""
    z = z_klucza(k)
    if not z: return k
    n, o = z; N = n.lower(); kto = lambda x: {'{H}': f'wygra {H}', '1': f'wygra {H}', '{A}': f'wygra {A}', '2': f'wygra {A}', 'remis': 'będzie remis', 'X': 'będzie remis', '1X': f'{H} nie przegra', 'X2': f'{A} nie przegra', '12': 'nie będzie remisu'}.get(x.strip(), x)
    P = re.split(r'\s+&\s+', o); L = re.split(r'\s+lub\s+', o); zakres = lambda s: f'padną {s.replace("-", "–")} gole' if s[-1] in '234' else f'padnie {s.replace("-", "–")} goli'
    if N in ('mecz', 'podwójna szansa'): t = kto(o)
    elif N == 'liczba goli': t = _ou_pl(o)
    elif N == 'obie drużyny strzelą': t = 'obie drużyny strzelą gola' if o.lower() == 'tak' else 'przynajmniej jedna drużyna nie strzeli gola'
    elif N in ('mecz & liczba goli', 'podwójna szansa & liczba goli') and len(P) == 2: t = f'{kto(P[0])} i {_ou_pl(P[1])}'
    elif N in ('mecz & obie drużyny strzelą', 'podwójna szansa & obie drużyny strzelą') and len(P) == 2: t = f'{kto(P[0])} i ' + ('obie drużyny strzelą gola' if P[1].lower() == 'tak' else 'przynajmniej jedna drużyna nie strzeli gola')
    elif N in ('mecz & przedział goli', 'podwójna szansa & przedział goli') and len(P) == 2: t = f'{kto(P[0])} i {zakres(P[1])}'
    elif N == 'mecz lub liczba goli' and len(L) == 2: t = f'{kto(L[0])} lub {_ou_pl(L[1])}'
    elif N == 'liczba goli & obie drużyny strzelą' and len(P) == 2: t = f'{_ou_pl(P[0])} i ' + ('obie drużyny strzelą gola' if P[1].lower() == 'tak' else 'przynajmniej jedna drużyna nie strzeli gola')
    elif N == 'przedział goli': t = zakres(o)
    elif N in ('{h} - liczba goli', '{a} - liczba goli'):
        m = re.fullmatch(r'(poniżej|powyżej)\s*(\d+)\.5', o.lower()); d = H if '{h}' in N else A; x = int(m[2]) if m else 0
        t = _dr(d, m[1], x) if m else o
    elif N in ('mecz & {h} liczba goli', 'mecz & {a} liczba goli') and len(P) == 2:
        m = re.fullmatch(r'(poniżej|powyżej)\s*(\d+)\.5', P[1].lower()); d = H if '{h}' in N else A; t = o if not m else f'{kto(P[0])}' + (' i' + _dr(d, m[1], int(m[2]))[len(d):] if kto(P[0]) == f'wygra {d}' else ', a ' + _dr(d, m[1], int(m[2])))
    elif N in ('{h} strzeli gola', '{a} strzeli gola'): d = H if '{h}' in N else A; t = f'{d} strzeli gola' if o.lower() == 'tak' else f'{d} nie strzeli gola'
    elif N == 'handicap':
        m = re.fullmatch(r'\{([HA])\} \(([+-]?)(\d+)\.5\)', o); d = (H if m[1] == 'H' else A) if m else ''; x = int(m[3]) if m else 0
        t = o if not m else f'wygra {d}' if m[2] == '-' and x == 0 else f'{d} wygra różnicą co najmniej {x + 1} {"gola" if x == 0 else "goli"}' if m[2] == '-' else (f'{d} nie przegra' if x == 0 else f'{d} nie przegra więcej niż {x} golami'.replace('niż 1 golami', 'niż jednym golem'))
    elif re.fullmatch(r'obie drużyny strzelą gola & powyżej \d\.5 gola', N) and o.lower() == 'tak': x = int(N[-8]); t = f'obie drużyny strzelą gola i padną co najmniej {x + 1} {_gol(x + 1)}'
    elif re.fullmatch(r'obie drużyny strzelą gola lub powyżej \d\.5 gola', N) and o.lower() == 'tak': x = int(N[-8]); t = f'obie drużyny strzelą gola lub padną co najmniej {x + 1} {_gol(x + 1)}'
    else: t = f'{n.replace("{H}", H).replace("{A}", A)}: {o.replace("{H}", H).replace("{A}", A)}'
    return t[:1].upper() + t[1:] if t and not t.startswith((H, A)) else t
