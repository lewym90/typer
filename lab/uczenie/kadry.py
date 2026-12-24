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

# migawki co pół roku (1.01 i 1.07) z tego samego rachunku; 2026 z transfermarkt-datasets
R=collections.defaultdict(dict)
for i in mp:
    for y in range(2012,2026):
        for h,(mm_) in enumerate((1,8)):
            r=stan(i,int(P.dzien(f'{y}-{mm_:02d}-15T00:00')),y,mm_)
            if r and np.isfinite(r[1]): R[i][f'{y}.{h}']=[round(float(r[0]),2),round(float(r[1]),3)]
pl=pd.read_csv('tm/players.csv.gz',usecols=['player_id','last_season','current_club_id','market_value_in_eur']);pl=pl[(pl.last_season>=2025)&(pl.market_value_in_eur>0)];odw={v:k for k,v in mp.items()};c=0
for k,g in pl.groupby('current_club_id'):
    if k in odw and len(g)>=14:
        v=np.sort(g.market_value_in_eur.values)[::-1];su=v[:18].sum()+1;R[odw[k]]['2026.0']=R[odw[k]]['2026.1']=[round(float(np.log(su)),2),round(float(np.log(v[:3].sum()/su)),3)];c+=1
json.dump(R,open('fifa/kadry.json','w'),separators=(',',':'));print('klubów',len(R),'z 2026',c)
a=[(R[i]['2025.1'][0],R[i]['2026.1'][0]) for i in R if '2025.1' in R[i] and '2026.1' in R[i]];print('ciągłość 2025→2026',np.corrcoef(np.array(a).T)[0,1],np.mean([y-x for x,y in a]),len(a));import os;print(os.path.getsize('fifa/kadry.json'))
nz={i:en[i].most_common(1)[0][0] for i in R};print([(nz[i],nm[mp[i]],R[i].get('2026.1')) for i in list(R)[:12]])
