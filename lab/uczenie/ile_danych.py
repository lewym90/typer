import sys;sys.path.insert(0,'typer');import numpy as np,nauka_przebieg as N,przebieg as P
W=N.mecze();M,X=N.macierz(W);Y=N.cele(W);nx=X[:,P.NAZWY.index('nx')];t=np.array([P.dzien(b['d']) for b in W]);kon=t.max();ok=nx>=5;te=ok&(t>=kon-240);np.savez_compressed('/home/claude/an/hist/mac.npz',X=X,t=t,**{'y_'+k:v for k,v in Y.items()})
ile={'gh':340,'ga':340,'1':270,'2':200,'BTTS':220,'O25':220}
for nz,od in(('od 2025',5479),('od 2024',5114),('od 2022',4383),('wszystko',0)):
    tr=ok&(t<kon-240)&(t>=od);m=N.ucz_model(X,Y,tr,{k:int(v*(.6 if od>5000 else 1)) for k,v in ile.items()},nas=2,watki=2);p=N.licz(m,X[te]);print(nz,tr.sum(),{c:round(1e5*(N.strata(c,np.full(te.sum(),Y[c][tr].mean()),Y[c][te])-N.strata(c,p[c],Y[c][te]))) for c in N.CELE},flush=True)
