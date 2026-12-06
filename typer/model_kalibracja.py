"""Wersja 106 – POPRAWKA SZANSY OUTSIDERA (mały model LightGBM, typer/model_kalibracja.txt).

Uczciwa szansa liczona z kursów Pinnacle (zdjęcie marży proporcjonalnie) zawyża szanse outsiderów – im wyższy kurs,
tym bardziej (archiwum przewagi 3.10–5.12.2026, 1X2: gość przy kursie 8–15 – rynek mówi 9,8%, weszło 4,9%; gość 5–8:
15,5% wobec 14,0%). Model uczy się tylko tej poprawki (punkt wyjścia = szansa rynku; cechy: kurs, szansa rynku, strona).

Test (uczenie co tydzień od nowa na wszystkim, co było wcześniej, sprawdzanie na następnym tygodniu; 43 dni testu):
  Niespodzianki kurs 5–8, przewaga ≥15%:            69 typów, weszło 32%, zysk +100%
  to samo + model potwierdza przewagę (≥0):          55 typów, weszło 40%, zysk +151% (obie połowy +156% / +146%, dolna granica 90% +83%)
  kurs 3,2–5: model niczego nie odrzucił (79/79, weszło 44%) – bez zmian.
  Większy model uczony „dłużej” (3000 drzew, 63 liście) – zapamiętuje przypadek: log loss 0,656 wobec 0,628 rynku, wszystkie wybory na minusie.

Ponowne uczenie: python typer/model_kalibracja.py (na całym archiwum przewagi; zapisuje model tylko, gdy test tygodniowy nie jest gorszy od rynku).
"""
import os, glob
import numpy as np

PLIK = os.path.join(os.path.dirname(__file__), 'model_kalibracja.txt')
ARCH = os.path.join(os.path.dirname(__file__), '..', 'docs', 'data', 'archiwum', 'przewagi')
CECHY = ['lk', 'lp', 'strona']
PARAM = dict(n_estimators=200, learning_rate=0.02, num_leaves=2, min_child_samples=500, reg_lambda=10,
             subsample=0.8, subsample_freq=1, random_state=1, verbose=-1)
_M = {}


def _x(kurs, p, strona):
    p = min(max(float(p), 1e-3), 1 - 1e-3)
    return [np.log(float(kurs)), np.log(p / (1 - p)), {'1': 0, 'X': 1, '2': 2}[str(strona)]]


def szansa(kurs, p, strona):
    """Poprawiona szansa (0–1) albo None, gdy modelu brak."""
    try:
        if 'b' not in _M:
            import lightgbm as lgb
            _M['b'] = lgb.Booster(model_file=PLIK)
        x = _x(kurs, p, strona)
        raw = float(_M['b'].predict(np.array([x], dtype=float), raw_score=True)[0])
        return float(1 / (1 + np.exp(-(raw + x[1]))))
    except Exception:
        return None


def _dane():
    import pandas as pd
    d = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(os.path.join(ARCH, '*.csv.gz')))], ignore_index=True)
    d = d[(d.sp == 'pilka') & (d.kategoria == '1X2') & d.rynek.astype(str).isin(['1', 'X', '2'])]
    d = d[~d.mecz.str.contains(r'U\d\d|\(W\)|Women|Kobiety|Reserves|Rezerwy', regex=True, na=False)]
    d = d[(d.kurs >= 1.5) & (d.kurs <= 15) & (d.kurs * d.pp - 1 > -0.15)].copy()
    d['lk'] = np.log(d.kurs); d['lp'] = np.log(d.pp.clip(1e-3, 1 - 1e-3) / (1 - d.pp.clip(1e-3, 1 - 1e-3)))
    d['strona'] = d.rynek.astype(str).map({'1': 0, 'X': 1, '2': 2}).astype(float)
    return d


def ucz():
    import lightgbm as lgb
    from sklearn.metrics import log_loss
    d = _dane(); dni = sorted(d.data.unique())
    ll_r, ll_m = [], []
    for i in range(len(dni) // 3, len(dni), 7):
        tr, te = d[d.data < dni[i]], d[d.data.isin(dni[i:i + 7])]
        m = lgb.LGBMClassifier(**PARAM).fit(tr[CECHY], tr.traf, init_score=tr.lp)
        pm = 1 / (1 + np.exp(-(m.predict(te[CECHY], raw_score=True) + te.lp)))
        ll_r.append(log_loss(te.traf, te.pp.clip(1e-4, 1 - 1e-4), labels=[0, 1]) * len(te)); ll_m.append(log_loss(te.traf, pm, labels=[0, 1]) * len(te))
    r, mm = sum(ll_r), sum(ll_m)
    print(f'dni {len(dni)}, wierszy {len(d)}; test tygodniowy: log loss rynek {r:.1f}, model {mm:.1f}')
    if mm > r:
        print('Model nie lepszy od rynku – nie zapisuję.'); return False
    lgb.LGBMClassifier(**PARAM).fit(d[CECHY], d.traf, init_score=d.lp).booster_.save_model(PLIK)
    print('Zapisano', PLIK); return True


if __name__ == '__main__':
    ucz()
