# Nocne badanie 30.12.2026: (1) czy cechy r_ z Dodatki (aplikacja) są takie same jak w badaniu kursy.py; (2) czy wynik nie bierze się z meczów zapisanych dwa razy pod różnymi datami.
import sys, os, re, collections; sys.path.insert(0, 'typer')
import numpy as np
src = open('lab/uczenie/kursy.py').read().split('# ------------------------------------------------ sprawdzian kroczący')[0]; exec(src)
kol = [P.WSZYSTKIE.index(k) for k in P.WSZYSTKIE if re.match(r'r[ha]?_', k)]
for b in W:
    b.pop('k', None)
    if b['id'] in KU: b['k'] = P.rynek_gole(KU[b['id']])
M2, X2 = N.macierz(W); A = X2[:, kol]; d = np.abs(A - V); print('ZGODNOŚĆ', A.shape, 'te same braki', bool((np.isfinite(A) == np.isfinite(V)).all()), 'największa różnica', np.nanmax(d, 0).round(5).tolist(), 'pozostałe cechy bez zmian', bool(np.array_equal(np.delete(X, kol, 1), np.delete(X2, kol, 1), equal_nan=True)), flush=True)
ost = {}; dup = np.zeros(len(W), bool)
for i, b in enumerate(W):
    k = (b['hi'], b['ai']); dup[i] = k in ost and t[i] - ost[k] < 10; ost[k] = t[i]
print('ta sama para u tego samego gospodarza w ciągu 10 dni:', int(dup.sum()), 'z oceną z kursów', int((dup & ma).sum()))
