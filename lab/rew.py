import sys,itertools,json; sys.path.insert(0,'/home/claude/typer/typer')
import pandas as pd,numpy as np,warnings; warnings.filterwarnings('ignore')
import przewaga as PR
OK=['1','2','BTTS Tak','BTTS Nie','Over 1.5','Over 2.5','Over 3.5','Under 1.5','Under 2.5','Under 3.5','H o0.5','H o1.5','A o0.5','A o1.5']
lg=lambda p:np.log(np.clip(p,.01,.99)/(1-np.clip(p,.01,.99))); rng=np.random.default_rng(0)
def przyg(f):
    B=pd.read_pickle(f); B=B[B.rynek.isin(OK)&B.kurs.between(1.25,5)&(B.kurs*B.p<1.5)].reset_index(drop=True)
    B['fam']=np.where(B.rynek.str[:2]=='Ov','Over',np.where(B.rynek.str[:2]=='Un','Under',B.rynek)); B['t']=np.nan
    X=np.column_stack([lg(B.p),lg(1/B.kurs)]); y=B.traf.values; dn=sorted(B.data.unique()); fz=B.fam.values; dz=B.data.values
    def ucz(tr):
        g=PR._logit(X[tr],y[tr]); w={'*':g}
        for q in np.unique(fz):
            k=tr&(fz==q)
            if k.sum()>1500: w[q]=PR._logit(X[k],y[k],l2=30)
        return w
    for i in range(21,len(dn),7):
        w=ucz(dz<dn[i]); te=np.isin(dz,dn[i:i+7])
        for q in np.unique(fz[te]):
            j=te&(fz==q); v=w.get(q,w['*']); B.loc[j,'t']=PR._s(v[0]+X[j]@v[1:])
    W=ucz(np.ones(len(B),bool)); F=B[B.t.notna()].copy(); F['et']=F.kurs*F.t; F['ryw']=np.where(F.rynek.str[:2]=='H ',F.p2,np.where(F.rynek.str[:2]=='A ',F.p1,0)); return F,W
def opis(n,g,dni=None):
    if len(g)<8: return print(f'  {n:34s} n={len(g)}')
    z=g.kurs*g.traf; d=pd.DataFrame(dict(d=g.data,z=z)).groupby('d').z.agg(['sum','size']); b=[]
    for _ in range(1500):
        i=rng.integers(0,len(d),len(d)); b.append(d['sum'].values[i].sum()/d['size'].values[i].sum())
    o=[f"{z[g.data.between(a,c)].mean():.2f}" for a,c in(('2026-10-20','2026-11-09'),('2026-11-10','2026-11-29'),('2026-11-30','2026-12-31'))]
    print(f'  {n:34s} n={len(g):4d} trafia {100*g.traf.mean():.1f}% obiecane {100*g.t.mean():.1f}% kurs {g.kurs.mean():.2f} zwrot {z.mean():.3f} [{np.quantile(b,.05):.2f}–{np.quantile(b,.95):.2f}] {o}')
def kupony(G,nazwa):
    R={'kupon':[],'kupon2':[]}
    for d,q in G.groupby('data'):
        zaj=set()
        for kl,n,lo,hi in(('kupon',2,4,7),('kupon2',3,8,14)):
            best=None
            for om in((zaj,set()) if kl=='kupon2' else (set(),)):
                for bk,h in q.groupby('buk'):
                    h=h[~h.pm.isin(om)]
                    if len(h)<n: continue
                    C=np.array(list(itertools.combinations(range(len(h)),n))); ku=h.kurs.values[C].prod(1); s=h.t.values[C].prod(1); w=h.traf.values[C].min(1); ok=(ku>=lo)&(ku<=hi)
                    if not ok.any(): continue
                    i=np.flatnonzero(ok)[s[ok].argmax()]
                    if best is None or s[i]>best[0]: best=(s[i],ku[i],w[i],d,(w*ku)[ok].mean(),w[ok].mean(),s[ok].mean(),set(h.pm.values[C[i]]))
                if best: break
            if best:
                R[kl].append(best[:7]); 
                if kl=='kupon': zaj=best[7]
    for kl,x in R.items():
        x=np.array([[a[0],a[1],a[2],a[4],a[5],a[6]] for a in x],float)
        print(f'  {nazwa} {kl}: weszło {int(x[:,2].sum())}/{len(x)} = {100*x[:,2].mean():.0f}% (obiecane {100*x[:,0].mean():.0f}%) kurs {x[:,1].mean():.2f} | wszystkie możliwe kupony dnia: {100*x[:,4].mean():.1f}% (obiecane {100*x[:,5].mean():.1f}%), zwrot {x[:,3].mean():.2f}')
for f in('BIG.pkl','BIG2.pkl'):
    F,W=przyg(f); u=F.drop_duplicates(['data','pm','rynek']); ll=lambda y,p:-(y*np.log(p)+(1-y)*np.log(1-p)).mean()
    print('\n=====',f,'dokładność (niżej=lepiej): rozkład',round(ll(u.traf,u.p.clip(.01,.99)),5),'po nauce',round(ll(F.traf,F.t),5),'typów',len(F))
    for r in('H o0.5','A o0.5','BTTS Tak','BTTS Nie'):
        for a,b in((0,.5),(.5,.7),(.7,1)):
            v=u[(u.rynek==r)&np.maximum(u.p1,u.p2).between(a,b)]
            if len(v)>300: print(f'   {r} faworyt {a}-{b}: n={len(v)} rozkład {v.p.mean():.3f} nauka {v.t.mean():.3f} było {v.traf.mean():.3f}')
    for nz,c in(('jak teraz',F),('bez goli drużyn gdy rywal≥70%',F[F.ryw<.7]),('bez goli drużyn w ogóle',F[~F.rynek.str[:2].isin(['H ','A '])])):
        G=c[c.kurs.between(1.8,2.6)&(c.et>=1.02)].sort_values('et',ascending=False).drop_duplicates(['data','pm']).groupby('data').head(10)
        print(' --',nz); opis('WSZYSTKIE WYŻSZE',G)
        if nz=='jak teraz':
            for q,g in G.groupby('fam'): opis(q,g)
            opis('strzeli gola, rywal ≥70%',G[(G.ryw>=.7)])
            for a,b in((1.02,1.05),(1.05,1.1),(1.1,1.5)): opis(f'przewaga {a}-{b}',G[G.et.between(a,b)])
        kupony(G,nz)
    json.dump({k:[round(float(a),4) for a in v] for k,v in W.items()},open(f.replace('.pkl','_w.json'),'w')); F.to_pickle(f.replace('.pkl','_F.pkl'))
