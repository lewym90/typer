"""Wersja 93 – MECZ W CAŁOŚCI: typy Analityka AI, który patrzy na mecz w całości (składy i braki z FotMob, sędzia, tabela,
H2H, forma, wiadomości o meczu), a dopiero potem porównuje swoje zdanie z kursami.

Skąd ten pomysł (dziennik typy_analityk.csv, 152 rozliczone typy Analityka do 5.12.2026, kurs rynku −5% marży):
  - wszystkie własne typy Analityka: weszło 60%, wynik +13% (90%: −2…+28%), pierwsza połowa +24%, druga +3%;
  - gdy Analityk widzi WIĘKSZĄ szansę niż rynek: 117 typów, +22%; gdy nie: 35 typów, −14%.
  - Do 5.12 FotMob odrzucał zapytania (401) i połowa analiz szła „na pusto” – od wersji 93 teczka jest pełna.
Próba mała, więc to nie reguła z gwarancją – każdy typ trafia do dziennika i wynik jest pokazywany uczciwie.

Typ pokazujemy, gdy: Analityk ma własny typ (nie „brak”), jego szansa > szansa rynku, mecz jeszcze się nie zaczął.
Kurs: najwyższy u polskich bukmacherów (kursy_pl.json), „graj od” = uczciwy kurs rynku (bez sensu brać taniej niż rynek).
Wynik: docs/data/calosc.json.
"""
import os, re, json, datetime as dt
import numpy as np, pandas as pd

OUT = os.path.join(os.path.dirname(__file__), '..', 'docs', 'data')
BUKN = {'superbet': 'Superbet', 'fortuna': 'Fortuna', 'sts': 'STS', 'betclic': 'Betclic'}


def _wczytaj(n, dom=None):
    try: return json.load(open(os.path.join(OUT, n)))
    except Exception: return dom


def _najlepszy(kursy, eid, klucz):
    m = ((kursy or {}).get('mecze') or {}).get(eid) or {}
    best = None
    for buk, v in m.items():
        if not isinstance(v, dict): continue
        k = (v.get('kursy') or {}).get(klucz)
        try: k = float(k)
        except Exception: continue
        if k > 1.01 and (best is None or k > best[0]): best = (k, buk)
    return best


def _opis(kl, mecz):
    h, _, a = str(mecz).partition(' – ')
    s = {'1': f'wygra {h}', 'X': 'remis', '2': f'wygra {a}', '1X': f'{h} lub remis', 'X2': f'{a} lub remis', '12': 'bez remisu',
         'BTTS Tak': 'obie strzelą – tak', 'BTTS Nie': 'obie strzelą – nie'}
    if kl in s: return s[kl]
    for pre, n in (('Over ', 'powyżej '), ('Under ', 'poniżej ')):
        if kl.startswith(pre): return n + kl[len(pre):].replace('.', ',') + ' gola'
    for pre, n in (('H o', h), ('A o', a)):
        if kl.startswith(pre): return f"{n} powyżej {kl[3:].replace('.', ',')} gola"
    return kl


def _f(x):
    try: return None if pd.isna(x) else float(x)
    except Exception: return None


def main():
    d = pd.read_csv(os.path.join(OUT, 'typy_analityk.csv'))
    d = d[d.sport == 'pilka'].copy()
    d['start_t'] = pd.to_datetime(d.start, errors='coerce')
    pam = _wczytaj('analityk_ai_pamiec.json', {}) or {}
    kursy = _wczytaj('kursy_pl.json', {})
    teraz = pd.Timestamp.now(tz='Europe/Warsaw').tz_localize(None)

    # --- typy na teraz (ostatnia analiza każdego meczu)
    ost = d.sort_values('data_zapisu').groupby('event_id').tail(1)
    typy = []
    for _, r in ost[(ost.start_t > teraz) & (ost.start_t < teraz + pd.Timedelta(hours=36))].iterrows():
        kl = r.get('typ_klucz_ai'); sa, sr = _f(r.get('typ_szansa_ai_wlasna')), _f(r.get('typ_szansa_rynku_ai'))
        if not isinstance(kl, str) or kl in ('', 'brak') or sa is None or sr is None or sa <= sr: continue
        a = (pam.get(f"pilka|{r.event_id}") or {}).get('a') or {}
        if re.search(r'brak (zweryfikowanych |twardych |jakichkolwiek )?danych|pust[aej]+ teczk|ubog', str(a.get('powod') or ''), re.I): continue   # analiza „na pusto” – nie pokazujemy
        ta = a.get('typ_analityka') or {}
        best = _najlepszy(kursy, r.event_id, kl)
        uczciwy = round(1 / sr, 2)
        typy.append(dict(event_id=r.event_id, mecz=r.mecz, start=str(r.start), liga=r.liga, klucz=kl, opis=ta.get('opis') if ta.get('klucz') == kl and ta.get('opis') else _opis(kl, r.mecz),
                         szansa_ai=round(sa, 3), szansa_rynku=round(sr, 3), kurs_uczciwy=uczciwy,
                         kurs=best[0] if best else None, buk=BUKN.get(best[1], best[1]) if best else None,
                         warto=bool(best and best[0] >= uczciwy), werdykt=a.get('werdykt'), powod=a.get('powod'),
                         za=(a.get('za') or [])[:3], przeciw=(a.get('przeciw') or [])[:3],
                         wynik_ai=(a.get('wynik_dokladny') or {}).get('wynik'), model=r.get('model')))
    typy.sort(key=lambda x: x['start'])

    # --- wyniki (uczciwie: wszystkie rozliczone typy, które spełniały warunek)
    z = d[d.typ_ai_trafiony.notna() & d.typ_szansa_rynku_ai.notna() & (d.typ_szansa_ai_wlasna > d.typ_szansa_rynku_ai)].copy()
    z['kurs'] = 0.95 / z.typ_szansa_rynku_ai; z['zysk'] = z.typ_ai_trafiony * z.kurs - 1
    wyniki = dict(n=int(len(z)), weszlo=float(z.typ_ai_trafiony.mean()) if len(z) else None,
                  roi=float(z.zysk.mean()) if len(z) else None, od=str(z.start.min())[:10] if len(z) else None)
    z30 = z[pd.to_datetime(z.start) > teraz - pd.Timedelta(days=30)]
    wyniki['n30'] = int(len(z30)); wyniki['roi30'] = float(z30.zysk.mean()) if len(z30) else None
    hist = [dict(mecz=r.mecz, start=str(r.start), typ=r.typ_klucz_ai, wynik=r.wynik, trafiony=bool(r.typ_ai_trafiony),
                 kurs=round(float(r.kurs), 2)) for _, r in z.sort_values('start', ascending=False).head(30).iterrows()]
    out = dict(czas=pd.Timestamp.now(tz='Europe/Warsaw').strftime('%Y-%m-%d %H:%M'), typy=typy, wyniki=wyniki, historia=hist)
    with open(os.path.join(OUT, 'calosc.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, default=lambda o: float(o) if isinstance(o, (np.floating, np.integer)) else str(o))
    print(f"Mecz w całości: {len(typy)} typów teraz; dziennik {wyniki['n']} typów, weszło {wyniki['weszlo']}, ROI {wyniki['roi']}")


if __name__ == '__main__':
    main()
