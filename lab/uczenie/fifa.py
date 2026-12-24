import pandas as pd,numpy as np,unicodedata,re,json,collections,sys;sys.path.insert(0,'/home/claude/typer/typer');import nauka_przebieg as N,przebieg as P,lightgbm as lgb
from rapidfuzz import process,fuzz
D='fifa/';A=pd.read_csv(D+'a/male_teams.csv',low_memory=False);A['rok']=A.fifa_version.astype(int);print(A.rok.value_counts().sort_index().to_dict())
A=A[['rok','team_name','nationality_name','overall','attack','midfield','defence','international_prestige','club_worth_eur','starting_xi_average_age','league_name']].rename(columns=dict(team_name='t',nationality_name='k'))
def z_graczy(d,t,o,p,v,lg_,rok,kr=None):
    R=[]
    for n,g in d.groupby(t):
        g=g.sort_values(o,ascending=False);x=g[o].values;ps=g[p].astype(str).str.split(',').str[0].str.strip()
        if len(g)<14: continue
        f=lambda S,k:g[ps.isin(S)][o].head(k).mean()
        R.append(dict(rok=rok,t=n,k=None,overall=x[:11].mean(),attack=f(['ST','CF','LW','RW','LM','RM','CAM'],4),midfield=f(['CM','CDM','CAM','LM','RM'],4),defence=f(['CB','LB','RB','LWB','RWB','GK'],5),international_prestige=np.nan,club_worth_eur=g[v].sum() if v else np.nan,starting_xi_average_age=np.nan,league_name=g[lg_].iloc[0]))
    return pd.DataFrame(R)
b=pd.read_csv(D+'b/male_players.csv',low_memory=False);c=pd.read_csv(D+'c/FC26_20250921.csv',low_memory=False)
tb=[x for x in b if x.lower()=='team'][0];ob=[x for x in b if x.upper()=='OVR'][0];pb=[x for x in b if x.lower()=='position'][0];lb=[x for x in b if x.lower()=='league'][0]
A=pd.concat([A,z_graczy(b,tb,ob,pb,None,lb,25),z_graczy(c,'club_name','overall','player_positions','value_eur','league_name',26)],ignore_index=True);print(A.rok.value_counts().sort_index().to_dict())
ST=set('fc cf sc ac afc cd ud sv as us rc club de sk ca cr ec sporting sport 1'.split())
def n(s): s=unicodedata.normalize('NFKD',str(s).replace('ø','o').replace('ł','l')).encode('ascii','ignore').decode().lower();w=re.sub(r'[^a-z0-9 ]',' ',s).split();return ' '.join(x for x in w if x not in ST) or ' '.join(w)
# poziom roku wyrównany, żeby FC25/26 (liczone z zawodników) pasowały do wcześniejszych
for q in('overall','attack','midfield','defence'): A[q]=A.groupby('rok')[q].transform(lambda s:s.rank(pct=True)*0+(s-s.median())/s.std())
A['worth']=np.log(A.club_worth_eur.clip(lower=1e4));A['worth']=A.groupby('rok').worth.transform(lambda s:(s-s.mean())/s.std())
W=N.mecze();nm=collections.defaultdict(collections.Counter)
for w in W:
    for i,h in((w['hi'],w['h']),(w['ai'],w['a'])): nm[i][h]+=1
cnt={i:sum(v.values()) for i,v in nm.items()};T={i:v.most_common(1)[0][0] for i,v in nm.items() if cnt[i]>=30};ids=list(T);en=[n(T[i]) for i in ids];fn=sorted(set(A.t));ff=[n(x) for x in fn]
S=np.maximum(process.cdist(ff,en,scorer=fuzz.ratio),process.cdist(ff,en,scorer=fuzz.token_set_ratio)*.93);mp={}
for j,x in enumerate(fn):
    o=np.argsort(-S[j])[:3]
    if S[j,o[0]]>=88 and (S[j,o[0]]-S[j,o[1]]>=2 or cnt[ids[o[0]]]>3*cnt[ids[o[1]]]): mp[x]=ids[o[0]]
print('drużyn w FIFA',len(fn),'połączone',len(mp));q=['overall','attack','midfield','defence','worth','international_prestige','starting_xi_average_age'];R=collections.defaultdict(dict)
for r in A.itertuples():
    if r.t in mp: R[mp[r.t]][r.rok]=[getattr(r,x) for x in q]
json.dump({k:{str(a):[None if v!=v else round(float(v),3) for v in b] for a,b in x.items()} for k,x in R.items()},open('fifa/oceny.json','w'))
Z=np.load('mac3.npz');Z=type('S',(dict,),{'files':property(lambda s:list(s))})({k:Z[k] for k in Z.files});t=Z['t'];n_=len(t);V=np.full((n_,17),np.nan,'float32');geo=json.load(open('geo/druzyny.json'))
for i in range(n_):
    d=str(Z['d'][i]);y=int(d[2:4])+(1 if d[5:7]>='10' else 0);h,a=str(Z['hi'][i]),str(Z['ai'][i])          # FIFA „rok” wychodzi pod koniec września poprzedniego roku
    f=lambda k:next((R[k][z] for z in(y,y-1) if z in R.get(k,{})),None);u,v=f(h),f(a)
    if u: V[i,:7]=u
    if v: V[i,7:14]=v
    if u and v: V[i,14]=u[0]-v[0];V[i,15]=u[1]-v[3];V[i,16]=v[1]-u[3]
np.save('fifa/V.npy',V)
X=np.hstack([Z['X']]+[Z[x] for x in Z.files if x[:2]=='g_']);nx=Z['X'][:,P.NAZWY.index('nx')];kon=t.max();ma=np.isfinite(V[:,14]);ok=nx>=5;te=ok&(t>=kon-450)&ma;tr=ok&(t<kon-450);dl=P.NAZWY.index('de');print('mecze z ocenami',(ma&ok).sum(),'sprawdzian',te.sum(),'zgodność z siłą z wyników',np.corrcoef(V[ma&ok,14],Z['X'][ma&ok,dl])[0,1])
ll=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p));ile={'1':300,'2':250,'BTTS':230,'O25':230};o={}
for c in ile:
    f=lambda A:np.mean([lgb.train(dict(N.PAR,objective='binary',seed=s,num_threads=2),lgb.Dataset(A[tr],Z['y_'+c][tr]),ile[c]).predict(A[te]) for s in range(3)],0)
    y=Z['y_'+c][te];b0=ll(f(X),y);d=b0-ll(f(np.hstack([X,V])),y);o[c]=(round(1e5*(ll(np.full(len(y),Z['y_'+c][tr].mean()),y)-b0).mean()),'+%.1f'%(1e5*d.mean()),'z=%.1f'%(d.mean()/d.std()*len(d)**.5))
print('oceny FIFA',o)
