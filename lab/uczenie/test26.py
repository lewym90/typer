import warnings;warnings.filterwarnings('ignore')
import pandas as pd,numpy as np,pickle,re,unicodedata,difflib,collections,sys
sys.path.insert(0,'/home/claude/typer/typer');import przewaga as PR
H=pd.read_pickle('H26.pkl');mod=pickle.load(open('swiat_mod.pkl','rb'));F=pd.read_pickle('/home/claude/an/FIN.pkl')
lg=lambda p:np.log(np.clip(p,.01,.99)/(1-np.clip(p,.01,.99)));sg=lambda x:1/(1+np.exp(-x))
ST=set('fc cf sc ac afc cd ud sv as us rc club de sk fk nk ks sd ca the al el'.split())
def n(s): s=unicodedata.normalize('NFKD',str(s).replace('ł','l')).encode('ascii','ignore').decode().lower();w=re.sub(r'[^a-z0-9 ]',' ',s).split();return ' '.join(x for x in w if x not in ST) or ' '.join(w)
def sim(a,b):
    A,B=set(a.split()),set(b.split());j=len(A&B)/max(min(len(A),len(B)),1);return max(difflib.SequenceMatcher(None,a,b).ratio(),.95*j if any(len(x)>3 for x in A&B) else 0)
dd=collections.defaultdict(list)
for i in np.where(H.date>='2026-10-27')[0]: dd[str(H.date[i].date())].append((i,n(H.h[i]),n(H.a[i])))
# pary i wynik do kontroli
kt=F[F.rynek.isin(['1','2','BTTS Tak','Over 2.5'])].groupby(['data','pm','rynek']).traf.max().unstack();mm={};odr=0
kt=kt.reindex(F[['data','pm']].drop_duplicates().set_index(['data','pm']).index)
naz=F.drop_duplicates(['data','pm']).set_index(['data','pm']).mecz
from rapidfuzz import process,fuzz
def kr(A,B): return np.maximum(process.cdist(A,B,scorer=fuzz.token_set_ratio)*.95,process.cdist(A,B,scorer=fuzz.ratio))/100
import os
MF='mm26.pkl'
def lacz():
    mm={};odr=0
    for dt,G in kt.groupby(level=0):
        P0=[[n(x) for x in pm.split('|')[:2]] for _,pm in G.index];Q0=[[n(x) for x in (re.split(r'\s+[–-]\s+',str(naz[k]))+['',''])[:2]] for k in G.index]
        C=[(o,x) for o in(0,1,-1) for x in dd.get(str((pd.Timestamp(dt)+pd.Timedelta(days=o)).date()),[])]
        if not C: continue
        hh=[x[1] for _,x in C];aa=[x[2] for _,x in C];sc=np.minimum(np.maximum(kr([p[0] for p in P0],hh),kr([p[0] for p in Q0],hh)),np.maximum(kr([p[1] for p in P0],aa),kr([p[1] for p in Q0],aa)))-np.array([.05 if o else 0 for o,_ in C])
        for t,(k,r) in enumerate(G.iterrows()):
            for j in np.argsort(-sc[t])[:3]:
                if sc[t,j]<.72: break
                i=C[j][1][0];g,l=H.gh[i],H.ga[i];w={'1':g>l,'2':g<l,'BTTS Tak':g>0 and l>0,'Over 2.5':g+l>2.5}
                if all(pd.isna(r.get(x)) or bool(r[x])==w[x] for x in w): mm[k]=H.id[i];break
                if j==np.argmax(sc[t]): odr+=1
    print('odrzucone',odr);return mm
if not os.path.exists(MF): pickle.dump(lacz(),open(MF,'wb'))
idx={v:i for i,v in enumerate(H.id)};mm={k:idx[v] for k,v in pickle.load(open(MF,'rb')).items() if v in idx};odr=0
print('mecze',len(kt),'połączone',len(mm),'odrzucone (inny wynik)',odr)
F['i']=[mm.get(x,-1) for x in zip(F.data,F.pm)];F=F[F.i>=0].copy()
# rynek 1X2 z archiwum Pinnacle (bez marży)
B=pd.read_pickle('/home/claude/an/BIG.pkl');W=B[B.rynek.isin(['1','X','2'])].groupby(['data','pm','rynek']).p.mean().unstack();W['X']=W['X'].fillna(1-W['1']-W['2']);W=W.div(W.sum(axis=1),axis=0)
F=F.join(W.rename(columns={'1':'q1','X':'qX','2':'q2'}),on=['data','pm']);F=F[F.q1.notna()&F.q2.notna()]
U=F.drop_duplicates(['data','pm']).copy();X=H.iloc[U.i.values][[c for c in H.columns if c[:2] in('H_','A_') or c in('lh','la','pbt','de','Lg','Lbt','Lx','Lh','Ln','L6','nmin')]].reset_index(drop=True);X['pH'],X['pX'],X['pA']=[np.log(U[c].values) for c in('q1','qX','q2')]
sy={}
for (r,v),(c,m) in mod.items(): sy[r,v]=m.predict(X[c],raw_score=True)
S=pd.DataFrame({r:(sy[r,'B']-sy[r,'A']) for r in set(k[0] for k in mod)});S['nmin']=X.nmin;S['k']=list(zip(U.data,U.pm));S=S.set_index('k')
F['k']=list(zip(F.data,F.pm));F['nm']=S.nmin.reindex(F.k).values
F['s']=0.
for r in S.columns[:-1]: k=F.rynek==r;F.loc[k,'s']=S[r].reindex(F.k[k]).values
for a,b_ in(('Under 2.5','Over 2.5'),('BTTS Nie','BTTS Tak')): k=F.rynek==a;F.loc[k,'s']=-S[b_].reindex(F.k[k]).values
F['s']=F.s.where(F.nm>=6,0).fillna(0);F.to_pickle('F26.pkl')
RY=['BTTS Tak','BTTS Nie','H o0.5','A o0.5','Over 2.5','Under 2.5','H o1.5','A o1.5','1','2'];dn=sorted(F.data.unique());m0=dn[len(dn)//2]
print('podział',m0,'z historią',(F.drop_duplicates('k').nm>=6).mean());L=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p))
E=F[F.rynek.isin(RY)].sort_values('kurs',ascending=False).drop_duplicates(['k','rynek'])
for r in RY:
    x=E[(E.rynek==r)&(E.nm>=6)];y=x.traf.values.astype(float);b=lg(x.t.values);s=x.s.values
    w=[(L(sg(b+c*s),y).mean()-L(x.t.values,y).mean())*1e5 for c in(.25,.5,.75,1)];q=np.quantile(s,[.15,.85]) if len(s) else [0,0];u=s>q[1];d=s<q[0]
    G=x.t.values*(1-x.t.values);z=((y-x.t.values)*s).sum()/np.sqrt((G*s*s).sum())
    print(f'{r:9s} n={len(x)} zysk przy sile .25/.5/.75/1: {np.round(w)} istotność z={z:.1f} | za: {y[u].mean():.3f} vs obecna {x.t.values[u].mean():.3f} | przeciw {y[d].mean():.3f} vs {x.t.values[d].mean():.3f}')
def gra(nm,p,lo=1.8,hi=2.6,th=1.02,ile=8,od=None,FF=None):
    z=(F if FF is None else FF);z=z.assign(e=z.kurs*p,pp=p);z=z[z.kurs.between(lo,hi)&(z.e>=th)&(z.kurs*z.p<1.5)]
    z=z.sort_values('e',ascending=False).drop_duplicates('k').groupby('data').head(ile);v=z.kurs*z.traf
    o=[f'{nm:24s} {lo}-{hi} ≥{th} n={len(z)} traf {z.traf.mean():.3f} obiec {z.pp.mean():.3f} kurs {z.kurs.mean():.2f} zwrot {v.mean():.3f}±{v.std()/max(len(v),1)**.5:.3f}']
    for m in(2,3):
        c=z.groupby('data').head(m).groupby('data').agg(n=('traf','size'),h=('traf','min'),o=('kurs','prod'));c=c[c.n==m];o.append(f'k{m} {c.h.sum()}/{len(c)} @{c.o.mean():.1f}')
    print(' | '.join(o))
for lo,hi in((1.8,2.6),(2.2,3.5)):
    for th in(1.0,1.02,1.05):
        for c in(0,.5,1): gra(f'historia x{c}',sg(lg(F.t.values)+c*F.s.values),lo,hi,th)
