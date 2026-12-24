import numpy as np,pandas as pd,itertools
M=pd.read_pickle('M.pkl');W=np.load('wyn.npz');sez=W['sez'];Y=W['Y'];Z=np.load('kursy.npz');pop=Z['pop'];n3=np.load('n3.npy')
def moc2(o):
    q=1/o;lo=np.ones(len(q));hi=np.full(len(q),1.8)
    for _ in range(35): m=(lo+hi)/2;z=(q**m[:,None]).sum(1)>1;lo=np.where(z,m,lo);hi=np.where(z,hi,m)
    p=q**lo[:,None];return p/p.sum(1,keepdims=True)
g=lambda a:M[a].values.astype(float)
gm=lambda *a:(lambda q:q/q.sum(1,keepdims=True))(np.exp(np.mean([np.log(np.clip(x,1e-9,1)) for x in a],0)))
nn=gm(np.load('n_rano.npy'),W['kursy+pilka'],n3[:,:3])
ps=moc2(g(['PSH','PSD','PSA'])); sh=np.where(np.isfinite(ps),ps,pop)
ou=g(['Avg>2.5','Avg<2.5']);po=moc2(ou)
pS=np.c_[sh,po]; pN=np.c_[nn,n3[:,3],1-n3[:,3]]; pN2=np.c_[gm(nn,nn,sh),pN[:,3:]*.67+.33*po]
b=np.c_[g(['B365H','B365D','B365A']),ou]; av=np.c_[g(['AvgH','AvgD','AvgA']),ou]; mx=np.c_[g(['MaxH','MaxD','MaxA']),g(['Max>2.5','Max<2.5'])]
H=np.c_[Y==0,Y==1,Y==2,(M.FTHG+M.FTAG)>2.5,(M.FTHG+M.FTAG)<2.5]
day=M.date.values.astype('datetime64[D]').astype(int); ok=(sez>=2016)&np.isfinite(pop).all(1)&np.isfinite(nn).all(1)
def dzien(p,o,lo,hi,rem=True,ile=3):
    ev=p*o; k=(o>=lo)&(o<=hi)&np.isfinite(ev)&ok[:,None]
    if not rem: k[:,1]=False
    i,j=np.where(k); D=pd.DataFrame(dict(d=day[i],i=i,j=j,ev=ev[i,j],o=o[i,j],h=H[i,j],p=p[i,j],q=pS[i,j],s=sez[i])).sort_values('ev',ascending=False).drop_duplicates('i')
    return D.groupby('d').head(ile).sort_values(['d','ev'],ascending=[True,False])
def rap(D,n,pr):
    for a,z,t in((2016,2021,'16-21'),(2022,2027,'22-27')):
        x=D[D.s.between(a,z)]; r=[]
        t3=(x.h*x.o).mean(); r.append(f'typy {len(x)} traf {x.h.mean():.3f} (kursy {x.q.mean():.3f}) kurs {x.o.mean():.2f} zwrot {t3:.3f}')
        for m,lo,hi in((2,0,2),(3,0,3)):
            gb=x.groupby('d').head(m).groupby('d'); c=gb.agg(n=('h','size'),h=('h','min'),o=('o','prod'),p=('p','prod')); c=c[c.n==m]
            r.append(f'kupon{m}: {len(c)} dni traf {c.h.mean():.3f} kurs {c.o.mean():.2f} zwrot {(c.h*c.o).mean():.3f}')
        print(f'{n:22s}{pr:8s}{t} | '+' | '.join(r))
for zak in((1.8,2.6),(2.0,3.5)):
  for rem in(True,False):
    print('== kursy',zak,'z remisami' if rem else 'bez remisów')
    for on,o in(('b365',b),('najlep',mx)):
        for n,p in(('obecna (same kursy)',pS),('nowa (model)',pN),('nowa+Pinnacle',pN2)): rap(dzien(p,o,*zak,rem),n,on)
