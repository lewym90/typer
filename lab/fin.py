import sys,json; sys.path.insert(0,'/home/claude/typer/typer')
import pandas as pd,numpy as np,itertools,warnings; warnings.filterwarnings('ignore')
import przewaga as PR
T=pd.read_pickle('KUP.pkl'); OK=['1','2','BTTS Tak','BTTS Nie','Over 1.5','Over 2.5','Over 3.5','Under 1.5','Under 2.5','Under 3.5','H o0.5','H o1.5','A o0.5','A o1.5']
B=pd.read_pickle('BIG.pkl'); lg=lambda p:np.log(np.clip(p,.01,.99)/(1-np.clip(p,.01,.99)))
B=B[B.rynek.isin(OK)&B.kurs.between(1.25,5)&(B.kurs*B.p<1.5)].merge(T[['data','mecz','cr']].drop_duplicates(['data','mecz']),on=['data','mecz'],how='left')
# zgoda typerów dotyczy tylko 1/2; brak danych w pierwszych tygodniach = 0
B['cr']=np.where(B.rynek.isin(['1','2']),T.set_index(['data','buk','mecz','rynek']).cr.reindex(pd.MultiIndex.from_frame(B[['data','buk','mecz','rynek']])).fillna(0).values,0.)
B['fam']=np.where(B.rynek.str[:2]=='Ov','Over',np.where(B.rynek.str[:2]=='Un','Under',B.rynek)); B['t']=np.nan
X=np.column_stack([lg(B.p),lg(1/B.kurs),B.cr]); y=B.traf.values; dn=sorted(B.data.unique()); fz=B.fam.values; dz=B.data.values
def ucz(tr):
    g=PR._logit(X[tr],y[tr]); w={'*':g}
    for f in np.unique(fz):
        k=tr&(fz==f)
        if k.sum()>1500: w[f]=PR._logit(X[k],y[k],l2=30)
    return w
for i in range(21,len(dn),7):
    w=ucz(dz<dn[i]); te=np.isin(dz,dn[i:i+7])
    for f in np.unique(fz[te]):
        j=te&(fz==f); v=w.get(f,w['*']); B.loc[j,'t']=PR._s(v[0]+X[j]@v[1:])
W=ucz(np.ones(len(B),bool)); json.dump({k:[round(float(a),4) for a in v] for k,v in W.items()},open('wagi.json','w'),indent=1); print({k:np.round(v,2).tolist() for k,v in W.items()})
F=B[B.t.notna()].copy(); F['et']=F.kurs*F.t; F.to_pickle('FIN.pkl'); nd=F.data.nunique(); rng=np.random.default_rng(3)
def st(n,g):
    z=g.kurs*g.traf; d=pd.DataFrame(dict(d=g.data,z=z)).groupby('d').z.agg(['sum','size']); b=[]
    for _ in range(3000):
        i=rng.integers(0,len(d),len(d)); b.append(d['sum'].values[i].sum()/d['size'].values[i].sum())
    h=[f"{z[g.data.between(a,c)].mean():.2f}" for a,c in(('2026-10-20','2026-11-09'),('2026-11-10','2026-11-29'),('2026-11-30','2026-12-31'))]
    print(f'{n:44s} {len(g)/nd:4.1f}/dz n={len(g):4d} trafia {100*g.traf.mean():.1f}% (ob. {100*g.t.mean():.1f}) kurs {g.kurs.mean():.2f} zwrot {z.mean():.3f} [{np.quantile(b,.05):.2f}–{np.quantile(b,.95):.2f}] {h} {g.fam.value_counts().head(5).to_dict()}')
def wyb(lo,hi,a,n): return F[F.kurs.between(lo,hi)&(F.et>=a)].sort_values('et',ascending=False).drop_duplicates(['data','pm']).groupby('data').head(n)
for a in(1.0,1.01,1.02,1.03,1.04):
    st(f'WYŻSZE 1.8–2.6 ≥{a} top8',wyb(1.8,2.6,a,8)); st(f'NIESP 2.6–5 ≥{a} top6',wyb(2.6,5,a,6))
def kup(n,lo,hi,emin,klo=1.5,khi=3.5):
    K=[]
    for d,q in F[F.et>=emin].groupby('data'):
        best=None
        for bk,h in q.groupby('buk'):
            h=h[h.kurs.between(klo,khi)].sort_values('et',ascending=False).drop_duplicates('pm').head(16)
            if len(h)<n: continue
            k=h.kurs.values;p=h.t.values;tr=h.traf.values; C=np.array(list(itertools.combinations(range(len(h)),n))); ku=k[C].prod(1); s=p[C].prod(1); ok=(ku>=lo)&(ku<hi)
            if not ok.any(): continue
            C,ku,s=C[ok],ku[ok],s[ok]; i=int(s.argmax()); o=np.argsort(-s)[:40]; wi=tr[C].min(1)
            if best is None or s[i]>best[0]: best=(s[i],d,ku[i],wi[i],wi[o].mean(),(wi*ku)[o].mean(),ku[o].mean())
        if best: K.append(best)
    K=pd.DataFrame(K,columns='s d ku w w40 z40 k40'.split()); h=K.d<'2026-11-20'; print(f'KUPON {n} typy {lo}-{hi} ≥{emin}: {int(K.w.sum())}/{len(K)} = {100*K.w.mean():.0f}% (ob. {100*K.s.mean():.0f}%) kurs {K.ku.mean():.2f} | 40 podobnych: {100*K.w40.mean():.0f}% przy {K.k40.mean():.1f}, zwrot {K.z40.mean():.2f}, połowy {K.z40[h].mean():.2f}/{K.z40[~h].mean():.2f}')
for a in(1.0,1.02):
    for n,lo,hi in((2,4,7),(3,6,10),(3,8,14),(4,10,20)): kup(n,lo,hi,a)
# dawne kupony dla porównania: 3 typy max kurs×szansa rynku
