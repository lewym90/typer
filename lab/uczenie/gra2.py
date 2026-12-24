import numpy as np,pandas as pd
W=np.load('wyn.npz');Y=W['Y'];sez=W['sez'];M=pd.read_pickle('M.pkl');Z=np.load('kursy.npz')
def mxf(c): return np.nanmax(np.dstack([np.nan_to_num(M[[k+c+x for x in 'HDA']].values.astype(float)) for k in('Max','B365')]),2)
gm=lambda *a:(lambda q:q/q.sum(1,keepdims=True))(np.exp(np.mean([np.log(np.clip(x,1e-9,1)) for x in a],0)))
V={'RANO bez składów (22 ligi)':(gm(np.load('n_rano.npy'),W['kursy+pilka']),Z['op'],Z['pop'],mxf('')),
'RANO duże ligi':(np.load('n_ranog.npy'),Z['op'],Z['pop'],mxf('')),
'GODZINĘ PRZED ze składami':(np.load('n_zamk.npy'),Z['cl'],Z['pcl'],mxf('C')),
'GODZINĘ PRZED bez składów':(np.load('n_zamk0.npy'),Z['cl'],Z['pcl'],mxf('C'))}
for n,(p,o,q,mx) in V.items():
    print('==',n,'(wybór: największa przewaga w dniu)')
    for lo,hi in((1.5,1.8),(1.8,2.6),(2.6,4),(4,8)):
        for t in(.02,.04,.06,.1):
            k=(o>=lo)&(o<hi)&(p/q-1>=t)&np.isfinite(p);i,j=np.where(k)
            if len(i)<150: continue
            h=(Y[i]==j);d=h-q[i,j];z=[d[sez[i]==s].mean() for s in np.unique(sez[i]) if (sez[i]==s).sum()>15]
            print(f'{lo}-{hi} >{t}: {len(i)} | traf {h.mean():.3f} kursy {q[i,j].mean():.3f} model {p[i,j].mean():.3f} | kurs {o[i,j].mean():.2f}/{mx[i,j].mean():.2f} | zwrot {(h*o[i,j]).mean():.3f}/{(h*mx[i,j]).mean():.3f} | {sum(x>0 for x in z)}/{len(z)} | z={d.sum()/np.sqrt((q[i,j]*(1-q[i,j])).sum()):.1f}')
