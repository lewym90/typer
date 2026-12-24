import numpy as np,json,pandas as pd
W=np.load('wyn.npz');Y=W['Y'];sez=W['sez'];Z=np.load('kursy.npz');pop=Z['pop'];ll=lambda p,y:-np.log(np.clip(p[np.arange(len(y)),y],1e-9,1))
R=[json.loads(l) for l in open('szuk.jsonl')]; ok=np.isfinite(pop).all(1)
I=np.where(ok&(sez>=2016))[0];y=Y[I];s=sez[I];w=s<=2021;e=(s>2021);lq=np.log(pop[I]);b=ll(pop[I],y)
P=[np.log(np.clip(np.load(r['plik'])[I],1e-6,1)) for r in R]; naz=[r['kind'] for r in R]
P+=[np.log(np.clip(x[I],1e-6,1)) for x in(np.load('n_rano.npy'),W['kursy+pilka'],np.load('n3.npy')[:,:3])];naz+=['n_rano','gbm0','n3']
def sm(l): q=np.exp(l-l.max(1,keepdims=True));return q/q.sum(1,keepdims=True)
f=lambda l,k:(ll(sm(l[k]),y[k])-b[k]).mean()*1e5
wyb=[];A=0;best=9
for t in range(25):
    c=[f((A*len(wyb)+p)/(len(wyb)+1),w) for p in P]; j=int(np.argmin(c))
    if c[j]>best-.05: break
    best=c[j];A=(A*len(wyb)+P[j])/(len(wyb)+1);wyb.append(j)
print('wybrane',[naz[j] for j in wyb]); 
for n,l in(('zespół wybrany',A),('średnia wszystkich',np.mean(P,0)),('dotychczasowy',np.mean(P[-3:],0))):
    d=ll(sm(l),y)-b
    g=[(f(lq+c*(l-lq),w),c) for c in(.7,1,1.3,1.6,2,2.5)];c=min(g)[1]
    print(n,'wybór %.1f | sprawdzian 22-27 %.1f (błąd %.1f) | siła %.1f -> %.1f'%(f(l,w),f(l,e),d[e].std()/e.sum()**.5*1e5,c,f(lq+c*(l-lq),e)),[round(f(l,s==z),0) for z in range(2016,2028)])
    if n=='zespół wybrany' or n[:3]=='śre': r=np.full((len(sez),3),np.nan);r[I]=sm(lq+c*(l-lq));np.save('zes_%s.npy'%('wyb' if n[0]=='z' else 'sr'),r)
c=((sez[I]>2021)); print('kurs zamknięcia na sprawdzianie %.1f'%((ll(Z['pcl'][I],y)-b)[c&np.isfinite(Z['pcl'][I]).all(1)].mean()*1e5))
