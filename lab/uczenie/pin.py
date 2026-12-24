# najtrudniejszy sprawdzian: model uczony tylko do 3.10.2026 kontra Pinnacle i polskie kursy 5.10–21.12
import sys,re,unicodedata,collections;sys.path.insert(0,'/home/claude/typer/typer');import numpy as np,pandas as pd,nauka_przebieg as N,przebieg as P
from rapidfuzz import process,fuzz
W=N.mecze();M,X=N.macierz(W);Y=N.cele(W);t=np.array([P.dzien(b['d']) for b in W]);nx=X[:,P.NAZWY.index('nx')];od=P.dzien('2026-10-04T00:00');tr=(nx>=5)&(t<od);te=np.where((t>=od)&(nx>=5))[0]
m=N.ucz_model(X,Y,tr,{'gh':800,'ga':600,'1':400,'2':450,'BTTS':330,'O25':260},watki=2,t=np.where(t<od,t,od));p=N.licz(m,X[te])
B=pd.read_pickle('/home/claude/an/BIG.pkl');R={'1':'1','2':'2','BTTS Tak':'BTTS','Over 2.5':'O25'};B=B[B.rynek.isin(R)]
ST=set('fc cf sc ac afc cd ud sv as us rc club de sk'.split())
def n_(s): s=unicodedata.normalize('NFKD',str(s).replace('ł','l')).encode('ascii','ignore').decode().lower();w=re.sub(r'[^a-z0-9 ]',' ',s).split();return ' '.join(x for x in w if x not in ST) or ' '.join(w)
dd=collections.defaultdict(list)
for j,i in enumerate(te): dd[str((pd.Timestamp(W[i]['d'])+pd.Timedelta(hours=1)).date())].append((j,n_(W[i]['h']),n_(W[i]['a'])))
sc=lambda a,b:np.maximum(process.cdist(a,b,scorer=fuzz.token_set_ratio)*.95,process.cdist(a,b,scorer=fuzz.ratio))/100;mm={}
for D,G in B.drop_duplicates(['data','pm'])[['data','pm']].groupby('data'):
    C=dd.get(str(D)[:10])
    if not C: continue
    q=[[n_(x) for x in z.split('|')[:2]] for z in G.pm];s=np.minimum(sc([x[0] for x in q],[c[1] for c in C]),sc([x[1] for x in q],[c[2] for c in C]))
    for k,z in enumerate(G.pm):
        j=s[k].argmax()
        if s[k,j]>.7: mm[(D,z)]=C[j][0]
B['j']=[mm.get(k,-1) for k in zip(B.data,B.pm)];B=B[B.j>=0];B['ok']=[bool(Y[R[r]][te[j]])==bool(y) for r,j,y in zip(B.rynek,B.j,B.traf)];B=B[B.ok]
U=B.groupby(['data','pm','rynek']).agg(p=('p','mean'),y=('traf','max'),j=('j','first'),k=('kurs','max')).reset_index();U['m']=[p[R[r]][j] for r,j in zip(U.rynek,U.j)];lg=lambda q:np.log(q/(1-q));ll=lambda q,y:-(y*np.log(q)+(1-y)*np.log(1-q));sg=lambda x:1/(1+np.exp(-x));print('mecze',U.drop_duplicates(['data','pm']).shape[0])
for r in R:
    x=U[U.rynek==r];y=x.y.values.astype(float);q=x.p.values;s=lg(x.m.values)-lg(q);g=q*(1-q);z=((y-q)*s).sum()/np.sqrt((g*s*s).sum());b=1e5*(ll(q,y)-ll(sg(lg(q)+.25*s),y)).mean();h=np.quantile(s,.8);u=s>h
    print(f'{r:9s} n={len(x)} Pinnacle {1e5*ll(q,y).mean():.0f} sam model {1e5*ll(x.m.values,y).mean():.0f} | mieszanka 25%: {b:+.0f} z={z:.1f} | model „za” (20%): weszło {y[u].mean():.3f}, Pinnacle {q[u].mean():.3f}, najlepszy polski kurs zwrot {(y[u]*x.k.values[u]).mean():.3f}')
