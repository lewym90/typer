"""💰 Value z polskich kursów (STS, Fortuna, Superbet, Betclic PL).

Liczona w kursy_pl.main() zaraz po pobraniu kursów: rano przed wiadomością na Telegram i przy każdym odświeżeniu kursów w ciągu dnia.
Uczciwa szansa z rynku Pinnacle/Betfair (bez marży):
 - piłka: macierz wyników z rynku (dzis.json → analiza.lam) – wszystkie rodzaje zakładów, które czytamy u bukmacherów;
 - tenis, MMA, boks: zwycięzca (szansa_a / szansa_b z Pinnacle/Betfair; inne rynki tylko z modelu – za mało pewne na Value);
 - KSW (bez Pinnacle) – bez zmian, liczone w sporty.py z rynku polskiego (rynek_pl).
Zakład = najwyższy kurs spośród polskich bukmacherów; przewaga min. 5%, kurs 1,30–2,60 (wersja 57). Przewaga ponad 25% = prawie zawsze błąd
odczytu kursu → pomijana. Mecze już rozpoczęte: Value zostaje taka, jak była przed startem."""
import os, re, json, datetime as dt
import numpy as np, pandas as pd

OUT = os.path.join(os.path.dirname(__file__), '..', 'docs', 'data')
# Wersja 57 – kalibracja na wynikach: archiwum 18 951 kursów Fortuny (ROI wg kursu: 1–2 → −1…−5%, 3–5 → −21%, 5–10 → −36%) i dziennik Value
# (73 rozliczone: kurs > 2,6 → −30% przy 28% trafień zamiast 43%; przewaga < 5% → −26%). Dlatego: kurs 1,30–2,60 i przewaga min. 5%.
MIN_EV = 0.05
# Wersja 59 – dziennik Value (109 rozliczonych): kurs do 1,90 → 79% trafień (+28% zysku), kurs powyżej 1,90 → 41% trafień i ok. 0% zysku
# (szansa z rynku zawyżona o ok. 8 pkt). Przy dłuższych kursach program wymaga więc większej przewagi: min. 7% zamiast 5%.
MIN_EV_DLUGI = 0.07
KURS_DLUGI = 1.90
MAX_EV = 0.25
KURS_MIN, KURS_MAX = 1.30, 2.60        # zakres zapisywany w dzienniku
# Wersja 67 – dziennik Value (840 typów): kurs 1,50–1,90 → +7,6% (obie połowy okresu: +6,4% i +9,0%), reszta → −0,5% i −13,2%.
# Pokazujemy i rozsyłamy tylko ten przedział. Pozostałe typy są zapisywane jako obserwacja, żeby sprawdzać regułę na nowych meczach.
POKAZ_MIN, POKAZ_MAX = 1.50, 1.90
def w_pasmie(kurs): return POKAZ_MIN <= float(kurs) <= POKAZ_MAX
NA_MECZ = 2
# Wersja 70 – archiwum 63 dni (723 tys. rozliczonych kursów Fortuny i Superbetu, 27 tys. meczów połączonych z Pinnacle):
# gdy rano polski kurs na WYNIK MECZU (1/X/2) albo PODWÓJNĄ SZANSĘ jest min. 10% wyższy od uczciwego kursu Pinnacle:
# 1086 zakładów, ROI +14% (90%: +4…+24%), w obu połowach okresu; przewaga 15%+: +29% (486 zakładów). Typy wchodzą tak często,
# jak przewiduje Pinnacle – to błąd wyceny polskiego bukmachera. Rynki goli i „obie strzelą” przy tej samej regule: ok. 0 / minus.
# Dlatego Value pokazuje tylko 1X2 i podwójną szansę; rynki goli zapisujemy jako obserwację.
RYNKI_WYNIK = ('1', 'X', '2', '1X', 'X2', '12')
WYNIK_MIN_EV, WYNIK_MAX_EV, WYNIK_KURS_MAX, WYNIK_MAX_ROZN = 0.10, 0.40, 5.0, 0.15

def _szansa_wynik(m, z):
    sz = m.get('szanse') or {}
    try: s = {k: float(sz[k]) for k in ('1', 'X', '2')}
    except Exception: return None
    return sum(s[c] for c in z)
# Wersja 41 – bezpiecznik rozbieżności: gdy nasza szansa jest o ponad 15% (względnie) wyższa niż szansa z mediany kursów
# 4 polskich bukmacherów (z odjętą typową marżą ~5%), to prawie zawsze błąd przeliczenia, a nie okazja – np. przy wielkim
# faworycie (Hiszpania – Czechy 03.10: „Hiszpania powyżej 2,5 gola” 82% z modelu goli vs ok. 67% u wszystkich bukmacherów).
# Rozkład goli liczony z 1X2 i linii 2,5 przy skrajnych meczach zawyża wysokie linie, handicapy i gole drużyny.
MAX_ROZBIEZNOSC = 1.15
MARZA_PL = 1.05

def _ostry(zr): return any(x in str(zr or '') for x in ('Pinnacle', 'Betfair'))

ROZB = dict(n=0, przyklady=[])

def _teraz(): return pd.Timestamp.now(tz='Europe/Warsaw')

def _rozpoczety(m):
    try: return pd.Timestamp(m['start']).tz_localize('Europe/Warsaw', ambiguous=True, nonexistent='shift_forward') <= _teraz()
    except Exception: return False

def _najlepszy(zrodla, klucz):
    kk = {b: float(k[klucz]) for b, k in zrodla.items() if k.get(klucz) and float(k[klucz]) > 1}
    if not kk: return None, None, {}
    b = max(kk, key=kk.get)
    return b, kk[b], kk

def rozbiezne(p, kk):
    """True, gdy szansa p jest nie do pogodzenia z kursami polskich bukmacherów (mediana) – patrz MAX_ROZBIEZNOSC."""
    if not kk: return False
    med = float(np.median(list(kk.values())))
    return med > 1 and p * med * MARZA_PL > MAX_ROZBIEZNOSC

def _zapisz(p, d):
    tmp = p + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False, default=lambda o: float(o) if isinstance(o, (np.floating, np.integer)) else str(o))
    json.load(open(tmp)); os.replace(tmp, p)

def value_pilka(dzis, kursy, vps, KP):
    import core, run_daily as RD
    wyn, odrzucone = [], 0
    for m in dzis.get('mecze') or []:
        eid = m.get('event_id'); lam = (m.get('analiza') or {}).get('lam')
        if not eid or not lam or not _ostry(m.get('zrodlo')) or _rozpoczety(m): continue
        M = core.score_matrix_rynek(float(lam[0]), float(lam[1]))
        r = RD.rynki_rozszerzone(M, m['gospodarz'], m['gosc'])
        zrodla, stan = KP.zrodla_meczu(kursy, vps, m, eid)
        kand = []
        for z, (p, nazwa, opis, _) in r.items():
            b, kurs, kk = _najlepszy(zrodla, z)
            if not b: continue
            if z in RYNKI_WYNIK:                       # wersja 70: szansa wprost z Pinnacle/Betfair, nie z modelu goli
                p = _szansa_wynik(m, z) or p
                e = p * kurs - 1
                if not (KURS_MIN <= kurs <= WYNIK_KURS_MAX) or e <= 0: continue
                if e < WYNIK_MIN_EV:
                    # wersja 76: mniejsza przewaga (0–10%) wchodzi, gdy model ocenia ją jako prawdziwy błąd bukmachera (≥0,7).
                    # Test na późniejszych dniach, kurs 1,3–5: 346 typów, weszło 45%, zysk +24% (±13%) – sama reguła ≥10%: 169 typów.
                    if z not in ('1', 'X', '2'): continue
                    try:
                        import niespodzianki as NS, re as _re
                        txt = f"{m.get('liga', '')} {m.get('gospodarz', '')}"
                        oc = NS.ocena_modelu(e, kurs, p, b, bool(_re.search(r'puchar|cup|coppa|pokal|copa|coupe', txt, _re.I)),
                                             bool(_re.search(r'U\d\d|II\b|\(K\)|Women', f"{m.get('gospodarz', '')} {m.get('gosc', '')}")), m['start'], z)
                    except Exception: oc = None
                    if not oc or oc < 0.7: continue
                if z == 'X' or re.search(r'U\d\d|II\b|\(K\)|Women|Kobiety|Reserves| B$', f"{m.get('gospodarz', '')} {m.get('gosc', '')} {m.get('liga', '')}"):
                    continue                                                   # wersja 85: bez remisów i młodzieży/kobiet (w archiwum na minusie)
                para = {'fortuna': 'superbet', 'superbet': 'fortuna'}.get(b)      # wersja 82: druga firma nie może przeczyć
                if para and kk.get(para) and float(kk[para]) * p - 1 < 0.05: ROZB['sprzeciw'] = ROZB.get('sprzeciw', 0) + 1; continue
                med = float(np.median(list(kk.values())))
                if e > WYNIK_MAX_EV or abs(p - 1 / (med * MARZA_PL)) > WYNIK_MAX_ROZN:      # zbyt duża różnica = zwykle błąd danych
                    ROZB['n'] += 1; ROZB['przyklady'].append(f"{m['gospodarz']} – {m['gosc']}: {z} {p:.0%} vs kurs {med:.2f}"); continue
                kand.append((e, z, p, nazwa, opis, b, kurs, kk, True)); continue
            e = p * kurs - 1
            if not (KURS_MIN <= kurs <= KURS_MAX) or e < (MIN_EV_DLUGI if kurs > KURS_DLUGI else MIN_EV): continue
            if e > MAX_EV: odrzucone += 1; continue
            if rozbiezne(p, kk): ROZB['n'] += 1; ROZB['przyklady'].append(f"{m['gospodarz']} – {m['gosc']}: {z} {p:.0%} vs kurs {np.median(list(kk.values())):.2f}"); continue
            kand.append((e, z, p, nazwa, opis, b, kurs, kk, False))
        for e, z, p, nazwa, opis, b, kurs, kk, pokaz in sorted(kand, key=lambda x: (not x[8], -x[0]))[:NA_MECZ]:
            pola = {k: v for k, v in m.items() if k not in ('klucz', 'zaklad', 'opis', 'kursy_pl', 'kursy_odczyt', 'kursy_czas', 'szansa', 'kurs_uczciwy',
                                                          'kurs_min', 'kurs_betclic', 'ev', 'werdykt', 'raport', 'lepszy_kurs', 'ryzykowny', 'nizsza_pewnosc')}
            # raport meczu (nieobecni, zapowiedź, nagłówki) BEZ oceny AI – ta dotyczy typu z Pewnych; Value dostaje własną ocenę swojego zakładu
            pola['raport'] = {k: v for k, v in (m.get('raport') or {}).items() if k not in ('ai', 'werdykt')}
            wyn.append(dict(pola, klucz=z, zaklad=nazwa, opis=opis, kurs=round(kurs, 2), bukmacher=b, kursy_pl=kk,
                            kursy_odczyt=sorted(x for x, d in stan.items() if KP.czytany(x, 'pilka', z, d)),
                            kursy_czas=dt.datetime.now(KP.TZ).strftime('%H:%M'),
                            szansa=round(p, 4), kurs_uczciwy=round(1 / p, 2), kurs_szukaj=round(1.02 / p, 2), ev=round(e, 4),
                            stawka_proc=round(core.kelly(p, kurs), 4), rynek='klucz', strona=z, linia=0, pokaz=pokaz))
    return wyn, odrzucone

def value_duel(m, kursy, vps, KP, sp):
    import core
    zrodla, stan = KP.zrodla_meczu(kursy, vps, m, m['event_id'])
    out = []
    for strona, sz, kto in (('A', m.get('szansa_a'), m.get('a')), ('B', m.get('szansa_b'), m.get('b')), ('D', m.get('szansa_remis'), None)):
        if not sz: continue
        b, kurs, kk = _najlepszy(zrodla, strona)
        if not b: continue
        e = sz * kurs - 1
        if not (KURS_MIN <= kurs <= KURS_MAX) or not ((MIN_EV_DLUGI if kurs > KURS_DLUGI else MIN_EV) <= e <= MAX_EV): continue
        if rozbiezne(sz, kk): ROZB['n'] += 1; ROZB['przyklady'].append(f"{m.get('a')} – {m.get('b')}: {strona} {sz:.0%} vs kurs {np.median(list(kk.values())):.2f}"); continue
        out.append(dict(event_id=m['event_id'], klucz=strona, zaklad=f'wygra {kto}' if kto else 'remis', kurs=round(kurs, 2), bukmacher=b, kursy_pl=kk,
                        kursy_odczyt=sorted(x for x, d in stan.items() if KP.czytany(x, sp, strona, d)),
                        kursy_czas=dt.datetime.now(KP.TZ).strftime('%H:%M'),
                        szansa=sz, ev=round(e, 4), kurs_uczciwy=round(1 / sz, 3), kurs_szukaj=round(1.02 / sz, 2),
                        stawka_proc=round(core.kelly(sz, kurs), 4)))
    return out

def _przenies_ai(stare, nowe):
    """Własna ocena AI pozycji Value (tego samego zakładu w tym samym meczu) zostaje po przeliczeniu kursów."""
    oceny = {}
    for v in stare:
        ai = (v.get('raport') or {}).get('ai')
        if ai and (v.get('raport') or {}).get('dla_value'): oceny[(str(v.get('event_id')), v.get('klucz') or v.get('zaklad'))] = ai
    for v in nowe:
        ai = oceny.get((str(v.get('event_id')), v.get('klucz') or v.get('zaklad')))
        if ai: v['raport'] = dict(v.get('raport') or {}, ai=ai, werdykt=ai.get('werdykt'), dla_value=True)

def licz(kursy, vps):
    import kursy_pl as KP, core, sporty, wspolne
    diag = dict(pilka=0, tenis=0, walki=0, odrzucone_podejrzane=0)
    ROZB.update(n=0, przyklady=[])
    dzien = wspolne.dzien_str()
    # ⚽ piłka
    p = os.path.join(OUT, 'dzis.json')
    try:
        dzis = json.load(open(p))
        if dzis.get('data') == dzien:
            stare = [v for v in dzis.get('value') or [] if v.get('bukmacher') and _rozpoczety(v)]   # po starcie – bez zmian
            nowe, odrz = value_pilka(dzis, kursy, vps, KP)
            _przenies_ai(dzis.get('value') or [], nowe)
            ids = {str(v['event_id']) for v in stare}
            dzis['value'] = stare + [v for v in nowe if str(v['event_id']) not in ids and v.get('pokaz')]
            diag['pilka'] = len(dzis['value']); diag['odrzucone_podejrzane'] += odrz
            _zapisz(p, dzis)
            wiersze = [dict(data_zapisu=_teraz().strftime('%Y-%m-%d %H:%M'), event_id=v['event_id'], liga=v.get('sport_key'), start=v['start'],
                            mecz=v['mecz'], gospodarz=v['gospodarz'], gosc=v['gosc'], zaklad=v['zaklad'], rynek='klucz', strona=v['klucz'], linia=0,
                            kurs_betclic=v['kurs'], bukmacher=v['bukmacher'], kurs_uczciwy=round(1 / v['szansa'], 3), szansa=round(v['szansa'], 3),
                            EV=v['ev'], stawka_sugerowana=round(core.BANKROLL * core.kelly(v['szansa'], v['kurs']), 0), wynik='', zysk_na_1zl=np.nan,
                            obserwacja=0 if v.get('pokaz') else 1)
                       for v in nowe]
            if wiersze: core.zapisz_value(wiersze)   # dziennik: pierwszy kurs, przy którym pojawiła się Value
    except FileNotFoundError: pass
    # 🎾 tenis, 🥊 walki
    p = os.path.join(OUT, 'inne.json')
    try:
        inne = json.load(open(p))
        if True:
            wiersze = []
            for sp in ('tenis', 'walki'):
                s = inne.get(sp) or {}
                for m in s.get('mecze') or []:
                    if m.get('rynek_pl'): continue                       # KSW – Value z rynku PL liczona w sporty.py
                    if _rozpoczety(m): m['value'] = [v for v in m.get('value') or [] if v.get('bukmacher')]; continue
                    poprzednie = m.get('value') or []
                    wsz = value_duel(m, kursy, vps, KP, sp) if _ostry(m.get('zrodlo')) else []
                    m['value'] = [v for v in wsz if w_pasmie(v['kurs'])]
                    _przenies_ai(poprzednie, m['value'])
                    for v in wsz:
                        wiersze.append(dict(data=dzien, sport=sp, dyscyplina=m.get('dyscyplina'), sport_key=m.get('sport_key'), turniej=m.get('turniej'),
                                            event_id=m['event_id'], start=m['start'], a=m['a'], b=m['b'], bo=m.get('bo'), ai=sporty.werdykt(m) or '',
                                            rodzaj='value' if w_pasmie(v['kurs']) else 'value_obs', poziom='value' if w_pasmie(v['kurs']) else 'value_obs',
                                            klucz=v['klucz'], zaklad=v['zaklad'], szansa=v['szansa'], kurs=v['kurs'], nizsza=False))
                s['value'] = [dict(v, **{k: m[k] for k in ('mecz', 'a', 'b', 'turniej', 'godzina', 'dzien', 'start', 'event_id', 'dyscyplina', 'sport', 'zrodlo') if k in m})
                              for m in s.get('mecze') or [] for v in m.get('value') or []]
                diag[sp] = len(s['value'])
            _zapisz(p, inne)
            if wiersze: sporty.zapisz_typy(wiersze)
    except FileNotFoundError: pass
    # główna lista Value (zakładka Główne) – Pewne zostają bez zmian
    try:
        gl = wspolne.wczytaj()
        if gl.get('data') == dzien:
            nowe = wspolne.wybierz(json.load(open(os.path.join(OUT, 'dzis.json'))), json.load(open(os.path.join(OUT, 'inne.json'))))
            gl['value'] = nowe['value']
            for sp, v in (nowe.get('liczby') or {}).items(): gl.setdefault('liczby', {}).setdefault(sp, {})['value'] = v.get('value', 0)
            wspolne.zapisz(gl)
    except Exception as e: diag['blad_glowne'] = str(e)[:120]
    diag['odrzucone_rozbiezne'] = ROZB['n']; diag['rozbiezne_przyklady'] = ROZB['przyklady'][:6]
    print('Value z polskich kursów:', diag)
    return diag
