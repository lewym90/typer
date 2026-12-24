import sys,json,collections,glob;sys.path.insert(0,'/home/claude/typer/typer');import numpy as np,pandas as pd,nauka_przebieg as N,przebieg as P,lightgbm as lgb
B='opis/espn-soccer-data/';L=pd.concat([pd.read_csv(f,usecols=['eventId','teamId','starter','subbedIn','athleteId','formation'],low_memory=False) for f in glob.glob(B+'lineup_data/*.csv')]).drop_duplicates(['eventId','teamId','athleteId'])
SK={k:set(v) for k,v in L[L.starter==1].groupby(['eventId','teamId']).athleteId.apply(list).items()};GR={k:set(v) for k,v in L[(L.starter==1)|(L.subbedIn==1)].groupby(['eventId','teamId']).athleteId.apply(list).items()};FO=L.dropna(subset=['formation']).drop_duplicates(['eventId','teamId']).set_index(['eventId','teamId']).formation.to_dict()
S=pd.read_pickle('strzaly.pkl')
pl=pd.concat([pd.read_csv(f,usecols=['eventId','playId','athleteId'],low_memory=False) for f in glob.glob(B+'plays_data/*.csv')]).drop_duplicates(['eventId','playId']).set_index(['eventId','playId']).athleteId
S['ath']=[pl.get((a,b)) for a,b in zip(S.eventId,S.playId)] if len(S)<1 else pd.MultiIndex.from_frame(S[['eventId','playId']]).map(pl.to_dict());S['x']=np.nan
T=S.text.str.lower();X=np.column_stack([T.str.contains(v) for v in P.KAT.values()]).astype(float);P.xg(['a']);S['x']=P._XG.predict(X);SG=S.groupby(['eventId','teamId','ath']).x.sum();sg=collections.defaultdict(list)
for (e,t,a),x in SG.items(): sg[(e,t)].append((a,x))
Z=np.load('mac3.npz');Z={k:Z[k] for k in Z.files};m=len(Z['t']);V=np.full((m,14),np.nan,'float32');H=collections.defaultdict(lambda:collections.deque(maxlen=6));XG=collections.defaultdict(lambda:collections.defaultdict(float))
def f(t):
    h=[z for z in H[t] if z];
    if len(h)<4: return None
    z=[len(a&b) for a,b in zip(h,list(h)[1:])];u=len(set().union(*h));w=XG[t];su=sum(w.values());top=sorted(w.items(),key=lambda q:-q[1])[:3]
    return [z[-1],np.mean(z),u,(sum(v for _,v in top)/su if su>.5 else np.nan),np.mean([sum(a in q for a,_ in top) for q in list(h)[-2:]]) if su>.5 else np.nan]
fo={}
for i in range(m):
    e=int(Z['id'][i]);h,a=int(Z['hi'][i]),int(Z['ai'][i])
    if Z['t'][i]<5000: continue
    for j,t in enumerate((h,a)):
        q=f(t)
        if q: V[i,j*7:j*7+5]=q
        d=fo.get(t)
        if d: V[i,j*7+5]=d[0];V[i,j*7+6]=d[1]
    for t in(h,a):
        H[t].append(SK.get((e,t)));x=str(FO.get((e,t)) or '')
        if '-' in x:
            y=[int(c) for c in x.split('-') if c.isdigit()]
            if len(y)>=3: fo[t]=(y[0],y[-1])
        w=XG[t]
        for k in list(w): w[k]*=.9
        for k,v in sg.get((e,t),()): w[k]+=v
FV=np.load('fifa/V.npy');X=np.hstack([Z['X']]+[Z[k] for k in Z if k[:2]=='g_']+[FV]);ok=Z['X'][:,P.NAZWY.index('nx')]>=5;kon=Z['t'].max();ma=np.isfinite(V[:,0])&np.isfinite(V[:,7]);te=ok&ma&(Z['t']>=kon-260);tr=ok&(Z['t']<kon-260);print('mecze ze składami',(ok&ma).sum(),'sprawdzian',te.sum())
ll=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p));ile={'1':300,'2':300,'BTTS':250,'O25':240};BZ={}
for nz,c_ in(('stabilność składu',[0,1,2,7,8,9]),('strzelcy',[3,4,10,11]),('ustawienie',[5,6,12,13]),('wszystko',list(range(14)))):
    o={}
    for c in ile:
        g=lambda A:np.mean([lgb.train(dict(N.PAR,objective='binary',seed=s,num_threads=1),lgb.Dataset(A[tr],Z['y_'+c][tr]),ile[c]).predict(A[te]) for s in range(3)],0)
        if c not in BZ: BZ[c]=g(X)
        d=ll(BZ[c],Z['y_'+c][te])-ll(g(np.hstack([X,V[:,c_]])),Z['y_'+c][te]);o[c]=('%+.1f'%(1e5*d.mean()),'z=%.1f'%(d.mean()/d.std()*len(d)**.5))
    print(nz,o,flush=True)
