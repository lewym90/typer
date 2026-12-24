import warnings;warnings.filterwarnings('ignore')
import pandas as pd,numpy as np,lightgbm as lgb
X=pd.read_pickle('EX.pkl');E=pd.read_pickle('E.pkl').set_index('eventId');c=list(X.columns[7:]);X['prz']=X.eventId.map(E.prz);X['st']=X.eventId.map(E.statusId)
ok=(X.nx>=5)&(X.st==28);tr=ok&(X.date<'2026-04-01');te=ok&(X.date>='2026-04-01')&X.prz.notna()
Q=dict(objective='poisson',learning_rate=.02,num_leaves=6,min_child_samples=300,feature_fraction=.25,bagging_fraction=.7,bagging_freq=1,lambda_l2=30,verbose=-1,num_threads=2);L=[]
for y in(X.gh,X.ga): L.append(np.mean([lgb.train(dict(Q,seed=s),lgb.Dataset(X[c][tr],y[tr]),400).predict(X[c][te]) for s in range(4)],0))
L=np.array(L).T
# tempo wg minuty i wyniku – tylko z meczów sprzed sprawdzianu
bins=[0,15,30,46,60,75,95];N=np.zeros((6,5));G=np.zeros((6,5,2))
for p in X.prz[(X.st==28)&(X.date<'2026-04-01')&X.prz.notna()]:
    t=s=0
    for m,x in sorted(p)+[(95,0)]:
        m=min(m,95)
        for b in range(6): N[b,np.clip(s,-2,2)+2]+=max(0,min(m,bins[b+1])-max(t,bins[b]))
        if x: G[min(np.searchsorted(bins,m,side='right')-1,5),np.clip(s,-2,2)+2,0 if x>0 else 1]+=1;s+=x
        t=m
czas=G.sum(1)/N.sum(1)[:,None];czas/=czas.mean(0)
# wpływ wyniku oczyszczony z tego, że faworyci częściej prowadzą: oczekiwane gole wg λ meczu nie są znane dla wszystkich – liczymy na podzbiorze z λ
LT=np.array([np.mean([lgb.train(dict(Q,seed=s),lgb.Dataset(X[c][tr],y[tr]),400).predict(X[c][tr]) for s in range(2)],0) for y in(X.gh,X.ga)]).T
g=np.zeros((5,2));e=np.zeros((5,2))
for (a,b),p in zip(LT,X.prz[tr]):
    if not isinstance(p,list): continue
    t=s=0
    for m,x in sorted(p)+[(95,0)]:
        m=min(m,95);w=np.clip(s,-2,2)+2
        for q in range(6):
            dt=max(0,min(m,bins[q+1])-max(t,bins[q]))
            if dt: e[w]+=dt/95*np.array([a,b])*czas[q]
        if x: g[w,0 if x>0 else 1]+=1;s+=x
        t=m
stan=g/e;print('tempo wg wyniku po odjęciu siły drużyn (gosp./gość; −2,−1,0,+1,+2):',stan.round(2).tolist())
mi=np.array([czas[np.searchsorted(bins,m+.5,side='right')-1] for m in range(95)])/95
def sym(L,stan):
    n=len(L);K=7;P=np.zeros((n,K,K));P[:,0,0]=1;D=np.clip(np.arange(K)[:,None]-np.arange(K)[None],-2,2)+2;R={};pf=np.zeros((n,2));W=np.zeros(n)
    skal=np.ones((n,2))
    sh,sa=stan[:,0][D],stan[:,1][D];kon=np.zeros((n,2))
    for m in range(95):
        a=np.clip(L[:,0]*skal[:,0]*mi[m,0],0,.5)[:,None,None]*sh;b=np.clip(L[:,1]*skal[:,1]*mi[m,1],0,.5)[:,None,None]*sa
        pf[:,0]+=P[:,0,0]*a[:,0,0];pf[:,1]+=P[:,0,0]*b[:,0,0]
        U=P*a;V=P*b;P=P-U-V;P[:,1:]+=U[:,:-1];P[:,-1]+=U[:,-1];P[:,:,1:]+=V[:,:,:-1];P[:,:,-1]+=V[:,:,-1]
        if m==45: R['HT']=P.copy()
        if m==74: R['75']=P.copy()
    R['FT']=P;R['pierw']=pf;return R
S=sym(L,stan);S0=sym(L,np.ones((5,2)));T=X[te];i,j=np.meshgrid(range(7),range(7),indexing='ij');gh,ga=T.gh.values,T.ga.values
ht=np.array([[sum(m<=46 and x>0 for m,x in p),sum(m<=46 and x<0 for m,x in p)] for p in T.prz]);g75=np.array([[sum(m<=75 and x>0 for m,x in p),sum(m<=75 and x<0 for m,x in p)] for p in T.prz]);pg=np.array([sorted(p)[0][1] if p else 0 for p in T.prz])
q=lambda R,k,m:(R[k]*m).sum((1,2));ll=lambda p,y:-(y*np.log(np.clip(p,.001,.999))+(1-y)*np.log(np.clip(1-p,.001,.999)))
Z={'gospodarz strzela pierwszy':(lambda R:R['pierw'][:,0],pg==1),'gość strzela pierwszy':(lambda R:R['pierw'][:,1],pg==-1),'gosp. prowadzi do przerwy':(lambda R:q(R,'HT',i>j),ht[:,0]>ht[:,1]),'remis do przerwy':(lambda R:q(R,'HT',i==j),ht[:,0]==ht[:,1]),'gość prowadzi do przerwy':(lambda R:q(R,'HT',i<j),ht[:,0]<ht[:,1]),'gol do przerwy':(lambda R:q(R,'HT',i+j>0),ht.sum(1)>0),'obie strzelą':(lambda R:q(R,'FT',(i>0)&(j>0)),(gh>0)&(ga>0)),'ponad 2,5':(lambda R:q(R,'FT',i+j>2),gh+ga>2),'gosp. wygra':(lambda R:q(R,'FT',i>j),gh>ga),'remis':(lambda R:q(R,'FT',i==j),gh==ga),'gość wygra':(lambda R:q(R,'FT',i<j),gh<ga)}
print('sprawdzian',len(T),'meczów od 1.04.2026')
for n,(f,y) in Z.items():
    y=y.astype(float);p=f(S);p0=f(S0);b=ll(np.full(len(y),y.mean()),y);k=np.argsort(-p)[:len(p)//5];z=np.argsort(p)[:len(p)//5]
    print(f'{n:28s} średnio {y.mean():.3f} (model {p.mean():.3f}) | wiedza {1e5*(b-ll(p,y)).mean():.0f}, bez wpływu wyniku {1e5*(b-ll(p0,y)).mean():.0f} | najmocniejsze 20%: obiecuje {p[k].mean():.3f}, było {y[k].mean():.3f} | najsłabsze 20%: {p[z].mean():.3f} / {y[z].mean():.3f}')
F=S['FT'];w=F.reshape(len(F),-1).argmax(1);print('dokładny wynik trafiony',np.mean((w//7==np.minimum(gh,6))&(w%7==np.minimum(ga,6))),'zawsze 1:1',np.mean((gh==1)&(ga==1)))
sc=np.stack([q(S,'FT',i>j),q(S,'FT',i==j),q(S,'FT',i<j)],1);print('zwycięzca trafiony',np.mean(sc.argmax(1)==np.where(gh>ga,0,np.where(gh==ga,1,2))))
np.savez('symul.npz',mi=mi,stan=stan)
