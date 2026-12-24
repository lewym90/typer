import warnings;warnings.filterwarnings('ignore')
import pandas as pd,numpy as np,lightgbm as lgb,re,unicodedata,collections,pickle
from rapidfuzz import process,fuzz
lg=lambda p:np.log(np.clip(p,.01,.99)/(1-np.clip(p,.01,.99)));sg=lambda x:1/(1+np.exp(-x));ll=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p))
X=pd.read_pickle('EX.pkl');c0=[c for c in X.columns[7:]];gh,ga=X.gh,X.ga;Y={'BTTS Tak':(gh>0)&(ga>0),'Over 2.5':gh+ga>2.5,'1':gh>ga,'2':gh<ga,'H o0.5':gh>0,'A o0.5':ga>0,'H o1.5':gh>1,'A o1.5':ga>1}
ok=(X.nx>=5).values;tr=ok&(X.date<'2026-08-15');va=ok&(X.date>='2026-08-15')&(X.date<'2026-10-04');te=(X.date>='2026-10-04')
Q=dict(objective='binary',learning_rate=.02,num_leaves=6,min_child_samples=300,feature_fraction=.25,bagging_fraction=.7,bagging_freq=1,lambda_l2=30,verbose=-1,num_threads=2);PR={}
for n,t in Y.items():
    t=t.values.astype(float);o=0
    for s in range(5): m=lgb.train(dict(Q,seed=s),lgb.Dataset(X[c0][tr|va],t[tr|va]),{'1':450,'2':450}.get(n,330));o=o+m.predict(X[c0])/5
    PR[n]=o
F=pd.read_pickle('/home/claude/an/BIG.pkl');T=pd.read_pickle('/home/claude/an/FIN.pkl');F=F[F.rynek.isin(Y)]
ST=set('fc cf sc ac afc cd ud sv as us rc club de sk'.split())
def n_(s): s=unicodedata.normalize('NFKD',str(s).replace('ł','l')).encode('ascii','ignore').decode().lower();w=re.sub(r'[^a-z0-9 ]',' ',s).split();return ' '.join(x for x in w if x not in ST) or ' '.join(w)
dd=collections.defaultdict(list)
for i in np.where(te)[0]: dd[str((X.date[i]+pd.Timedelta(hours=1)).date())].append((i,n_(X.h[i]),n_(X.a[i])))
mm={};K=F.drop_duplicates(['data','pm'])[['data','pm']]
sc=lambda a,b:np.maximum(process.cdist(a,b,scorer=fuzz.token_set_ratio)*.95,process.cdist(a,b,scorer=fuzz.ratio))/100
for D_,G in K.groupby('data'):
    C=dd.get(str(D_)[:10])
    if not C: continue
    p=[[n_(x) for x in q.split('|')[:2]] for q in G.pm];s=np.minimum(sc([x[0] for x in p],[c[1] for c in C]),sc([x[1] for x in p],[c[2] for c in C]))
    for t,q in enumerate(G.pm):
        j=s[t].argmax()
        if s[t,j]>.7: mm[(D_,q)]=C[j][0]
F['i']=[mm.get(k,-1) for k in zip(F.data,F.pm)];F=F[F.i>=0];F['zg']=[bool(Y[r].iloc[i])==bool(y) for r,i,y in zip(F.rynek,F.i,F.traf)];print('połączone mecze',len(mm),'zgodność wyniku',F.zg.mean())
F=F[F.zg&(X.nx.values[F.i.values]>=5)];U=F.groupby(['data','pm','rynek']).agg(p=('p','mean'),y=('traf','max'),i=('i','first'),k=('kurs','max'),liga=('liga','first')).reset_index();U['m']=[PR[r][i] for r,i in zip(U.rynek,U.i)]
print('mecze z historią przebiegu',U.drop_duplicates(['data','pm']).shape[0],U.liga.value_counts().head(8).to_dict())
for r in list(Y)+['wszystkie']:
    x=U if r=='wszystkie' else U[U.rynek==r];y=x.y.values.astype(float);s=(lg(x.m)-lg(x.p)).values;s=s-np.median(s) if r!='wszystkie' else s;g=(x.p*(1-x.p)).values;w=((y-x.p.values)*s).sum();q=np.quantile(s,[.2,.8]);u,d=s>q[1],s<q[0]
    print(f'{r:9s} n={len(x)} Pinnacle {1e5*ll(x.p.values,y).mean():.0f} model bez kursów {1e5*ll(x.m.values,y).mean():.0f} | poprawka z={w/np.sqrt((g*s*s).sum()):.1f} siła {w/(g*s*s).sum():.2f} | za {y[u].mean():.3f} vs {x.p.values[u].mean():.3f}  przeciw {y[d].mean():.3f} vs {x.p.values[d].mean():.3f} | gra „za” po najlepszym polskim kursie: {(y[u]*x.k.values[u]).mean():.3f}')
