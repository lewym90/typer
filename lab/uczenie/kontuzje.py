import sys,json,re,unicodedata,collections,bisect;sys.path.insert(0,'/home/claude/typer/typer');import numpy as np,pandas as pd,nauka_przebieg as N,przebieg as P,lightgbm as lgb
from rapidfuzz import process,fuzz
T='fifa/tm2/';A=pd.read_csv(T+'player_performances.csv',usecols=['player_id','season_name','team_id','team_name','nb_in_group','minutes_played'],low_memory=False)
A=A[A.season_name.str.match(r'^\d\d/\d\d$|^20\d\d$',na=False)];A['s']=A.season_name.map(lambda x:2000+int(x[:2]) if '/' in x else int(x));A=A[(A.s>=2012)&(A.s<=2025)&(A.nb_in_group.fillna(0)>0)]
A['kal']=~A.season_name.str.contains('/');K=A.groupby(['team_id','s']).player_id.agg(lambda x:set(x)).to_dict();kal=A.groupby('team_id').kal.mean().to_dict();nm=A.groupby('team_id').team_name.agg(lambda s:s.value_counts().index[0]).to_dict();roz=A.groupby('team_id').size().to_dict();print('klubów',len(nm),flush=True)
V=pd.read_csv(T+'player_market_value.csv');V['d']=(pd.to_datetime(V.date_unix,errors='coerce')-pd.Timestamp('2010-01-01')).dt.days;V=V.dropna().sort_values('d');val={p:(g.d.values,g.value.values) for p,g in V.groupby('player_id')}
I=pd.read_csv(T+'player_injuries.csv');I['a']=(pd.to_datetime(I.from_date,errors='coerce')-pd.Timestamp('2010-01-01')).dt.days;I['b']=(pd.to_datetime(I.end_date,errors='coerce')-pd.Timestamp('2010-01-01')).dt.days;I=I.dropna(subset=['a']);I['b']=I.b.fillna(I.a+45);inj=collections.defaultdict(list)
for p,a,b in I[['player_id','a','b']].itertuples(index=False): inj[p].append((a,b))
print('kontuzji',len(I),I.from_date.min(),I.from_date.max())
ST=set('fc cf sc ac afc cd ud sv as us rc club de sk ca cr ec 1 calcio'.split())
def n(s): s=re.sub(r'\(\d+\)','',str(s).replace('ø','o').replace('ł','l'));s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower();w=re.sub(r'[^a-z0-9 ]',' ',s).split();return ' '.join(x for x in w if x not in ST) or ' '.join(w)
Z=np.load('mac3.npz');Z={k:Z[k] for k in Z.files};W=N.mecze();en=collections.defaultdict(collections.Counter)
for w in W:
    for i,h in((w['hi'],w['h']),(w['ai'],w['a'])): en[i][h]+=1
ids=[i for i,v in en.items() if sum(v.values())>=40];e=[n(en[i].most_common(1)[0][0]) for i in ids];ct=[sum(en[i].values()) for i in ids];tm=[k for k in nm if roz[k]>150 and not re.search(r'(?i)\bU\d\d|\bB\b|II\b|youth|yth|sub-',nm[k])];S=np.maximum(process.cdist(e,[n(nm[k]) for k in tm],scorer=fuzz.ratio),process.cdist(e,[n(nm[k]) for k in tm],scorer=fuzz.token_set_ratio)*.93);mp={}
for j,i in enumerate(ids):
    o=np.argsort(-S[j])[:2]
    if S[j,o[0]]>=88 and (S[j,o[0]]-S[j,o[1]]>=2 or roz[tm[o[0]]]>2*roz[tm[o[1]]]): mp[i]=tm[o[0]]
print('drużyn ESPN',len(ids),'połączone',len(mp),flush=True);cache={}
def stan(i,d,rok,mies):
    k=mp.get(i)
    if k is None: return None
    s=rok if (kal.get(k,0)>.5 or mies>=7) else rok-1;key=(k,s,int(d))
    if key in cache: return cache[key]
    q=K.get((k,s)) or K.get((k,s-1));r=None
    if q and len(q)>=16:
        w=[]
        for p in q:
            x=val.get(p)
            if x is None: continue
            j=bisect.bisect_right(x[0],d)-1
            if j>=0 and d-x[0][j]<800: w.append((x[1][j],p))
        w.sort(reverse=True)
        if len(w)>=14:
            t=w[:18];su=sum(v for v,_ in t)+1;ko=[v for v,p in t if any(a<=d-1 and b>=d for a,b in inj.get(p,()))];r=[np.log(su),np.log(sum(v for v,_ in w[:3])/su),len(ko),sum(ko)/su,float(len(ko)>0 and max(ko)>=t[2][0])]
    cache[key]=r;return r
m=len(Z['t']);X2=np.full((m,12),np.nan,'float32')
for i in range(m):
    d=str(Z['d'][i]);D=int(Z['t'][i]);y,mi=int(d[:4]),int(d[5:7]);u,v=stan(str(Z['hi'][i]),D,y,mi),stan(str(Z['ai'][i]),D,y,mi)
    if u: X2[i,:5]=u
    if v: X2[i,5:10]=v
    if u and v: X2[i,10]=u[0]-v[0];X2[i,11]=u[3]-v[3]
kon=P.dzien('2025-08-15T00:00');okr=(Z['t']<kon);V_=np.load('fifa/V.npy');X=np.hstack([Z['X']]+[Z[k] for k in Z if k[:2]=='g_']+[V_]);nx=Z['X'][:,P.NAZWY.index('nx')];ma=np.isfinite(X2[:,10]);ok=(nx>=5)&okr;te=ok&(Z['t']>=kon-420)&ma;tr=ok&(Z['t']<kon-420);print('mecze z kadrami',(ok&ma).sum(),'sprawdzian',te.sum(),'zgodność wartości z siłą',np.corrcoef(X2[ok&ma,10],Z['X'][ok&ma,P.NAZWY.index('de')])[0,1])
g=ok&ma;h=(Z['y_1']==1);print('wygrana gosp. gdy kontuzje gosp. zabrały (część wartości kadry):',[(lo,round(h[g&(X2[:,3]>=lo)&(X2[:,3]<hi)].mean(),3),int((g&(X2[:,3]>=lo)&(X2[:,3]<hi)).sum())) for lo,hi in((0,.01),(.01,.1),(.1,.2),(.2,.35),(.35,1))])
ll=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p));ile={'1':300,'2':300,'BTTS':250,'O25':240};BZ={}
for nz,c_ in(('wartość kadry',[0,1,5,6,10]),('kontuzje',[2,3,4,7,8,9,11]),('oba',list(range(12)))):
    o={}
    for c in ile:
        f=lambda A:np.mean([lgb.train(dict(N.PAR,objective='binary',seed=s,num_threads=1),lgb.Dataset(A[tr],Z['y_'+c][tr]),ile[c]).predict(A[te]) for s in range(3)],0)
        if c not in BZ: BZ[c]=f(X)
        d=ll(BZ[c],Z['y_'+c][te])-ll(f(np.hstack([X,X2[:,c_]])),Z['y_'+c][te]);o[c]=('%+.1f'%(1e5*d.mean()),'z=%.1f'%(d.mean()/d.std()*len(d)**.5))
    print(nz,o,flush=True)
