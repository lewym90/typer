import sys,json,os,datetime as dt;sys.path.insert(0,'/home/claude/typer/typer');import numpy as np,nauka_przebieg as N,przebieg as P,lightgbm as lgb
Z=np.load('mac3.npz');t=Z['t'];Dz=json.load(open('geo/druzyny.json'));
# macierz była liczona na tych samych plikach; dopasuj po długości, a nowe (starsze) dni pomiń
PG={f[:-5]:json.load(open('geo/p/'+f)) for f in os.listdir('geo/p')};d0=dt.date(2013,1,1)
gh,ga=Z['y_gh'],Z['y_ga'];hi_,ai_,d_=Z['hi'],Z['ai'],Z['d'];n=len(t);V=np.full((n,11),np.nan,'float32');zn=0
for i in range(n):
    b=dict(hi=str(hi_[i]),ai=str(ai_[i]),d=str(d_[i]));h=Dz.get(b['hi']);a=Dz.get(b['ai'])
    if not h: continue
    q=PG.get(f'{round(h[0]*2)/2}_{round(h[1]*2)/2}');j=(dt.date.fromisoformat(b['d'][:10])-d0).days
    if q and 0<=j<len(q['T2M']):
        w=[q[x][j] for x in('PRECTOTCORR','WS10M_MAX','T2M','RH2M')];w=[np.nan if x<-900 else x for x in w]
        nrm=np.nanmean([x for x in q['T2M'][max(j-365,0):j:7] if x>-900] or [np.nan]);V[i,:4]=w;V[i,4]=w[2]-nrm;zn+=1
        if a:
            r=PG.get(f'{round(a[0]*2)/2}_{round(a[1]*2)/2}')
            if r: V[i,5]=w[2]-r['T2M'][j]
    if a:
        p1,p2=np.radians(h[0]),np.radians(a[0]);x=np.sin((p2-p1)/2)**2+np.cos(p1)*np.cos(p2)*np.sin(np.radians(a[1]-h[1])/2)**2;V[i,6]=12742*np.arcsin(np.sqrt(x));V[i,7]=a[1]-h[1];V[i,8]=abs(h[0])
print('mecze z pogodą',zn,'z podróżą',np.isfinite(V[:,6]).sum())
X=np.hstack([Z['X']]+[Z[x] for x in Z.files if x[:2]=='g_']);nx=Z['X'][:,P.NAZWY.index('nx')];kon=t.max();ma=np.isfinite(V[:,0])|np.isfinite(V[:,6]);ok=nx>=5;te=ok&(t>=kon-600)&ma;tr=ok&(t<kon-600);print(tr.sum(),te.sum(),'średnio goli',(gh+ga)[ok].mean(),'z pogodą',(gh+ga)[ok&ma].mean())
g=gh+ga;u=ok&np.isfinite(V[:,1]);print('gole wg wiatru',[(lo,round(g[u&(V[:,1]>=lo)&(V[:,1]<hi)].mean(),2),int((u&(V[:,1]>=lo)&(V[:,1]<hi)).sum())) for lo,hi in((0,3),(3,5),(5,8),(8,11),(11,40))]);print('gole wg deszczu mm',[(lo,round(g[u&(V[:,0]>=lo)&(V[:,0]<hi)].mean(),2)) for lo,hi in((0,.2),(.2,2),(2,8),(8,20),(20,200))]);y1=(gh>ga);s=ok&np.isfinite(V[:,6]);print('wygrana gosp. wg podróży gości km',[(lo,round(y1[s&(V[:,6]>=lo)&(V[:,6]<hi)].mean(),3)) for lo,hi in((0,50),(50,200),(200,500),(500,1500),(1500,20000))])
ll=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p));ile={'1':300,'2':250,'BTTS':230,'O25':230}
for nz,v in(('pogoda',V[:,:6]),('podróż',V[:,6:9]),('oba',V[:,:9])):
    o={}
    for c in ile:
        f=lambda A:np.mean([lgb.train(dict(N.PAR,objective='binary',seed=s,num_threads=2),lgb.Dataset(A[tr],Z['y_'+c][tr]),ile[c]).predict(A[te]) for s in range(3)],0)
        if c not in globals().get('BZ',{}): globals().setdefault('BZ',{})[c]=f(X)
        d=ll(BZ[c],Z['y_'+c][te])-ll(f(np.hstack([X,v])),Z['y_'+c][te]);o[c]=(round(1e5*d.mean(),1),'z=%.1f'%(d.mean()/d.std()*len(d)**.5))
    print(nz,o,flush=True)
