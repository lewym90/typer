# świat: 818 lig z kursami (2005–2016). Cechy tylko z przeszłości. Czy historia drużyn poprawia kursy w małych ligach?
import warnings;warnings.filterwarnings('ignore')
import pandas as pd,numpy as np,collections,re,lightgbm as lgb,time
d=pd.read_csv('btb/closing_odds.csv.gz').rename(columns=dict(match_date='date',home_team='h',away_team='a',home_score='gh',away_score='ga'))
d=d[['league','date','h','a','gh','ga']+[f'{x}_odds_{y}' for x in('avg','max') for y in('home_win','draw','away_win')]].dropna();d.columns=['liga','date','h','a','gh','ga','oh','od','oa','mh','md','ma']
d['date']=pd.to_datetime(d.date);d=d.sort_values('date',kind='stable').reset_index(drop=True);d['kraj']=d.liga.str.split(':').str[0]
O=d[['oh','od','oa']].values;ok=(O>1).all(1)&((1/O).sum(1)<1.35)&((1/O).sum(1)>.97);d=d[ok].reset_index(drop=True);O=d[['oh','od','oa']].values
def moc(o):
    q=1/o;lo=np.full(len(q),.7);hi=np.full(len(q),2.)
    for _ in range(40): m=(lo+hi)/2;z=(q**m[:,None]).sum(1)>1;lo=np.where(z,m,lo);hi=np.where(z,hi,m)
    p=q**lo[:,None];return p/p.sum(1,keepdims=True)
P=moc(O)
def new(): return [1500.,0,0,0,0,1.3,1.3,1.3,1.3,0.,0.,.5,.3,.3,0,None,0.,0.]
KN=['elo','at','df','at2','df2','gs','ga','gsf','gaf','rm','rmf','bt','cs','fts','n','rest','mr','bres']
def cechy(D,P):
    T={};L={};F=np.full((len(D),2*len(KN)+12),np.nan,'float32')
    for i,(lg_,k,dt,h,a,gh,ga) in enumerate(zip(D.liga,D.kraj,D.date.values,D.h,D.a,D.gh,D.ga)):
        H=T.setdefault((k,h),new());A=T.setdefault((k,a),new());l=L.setdefault(re.sub(r'[\d/]+','',lg_),[2.6,.5,.27,.44,.3,0,0.])
        for j,q in((0,H),(len(KN),A)): F[i,j:j+len(KN)]=[*q[:15],min((dt-q[15])/np.timedelta64(1,'D'),60) if q[15] is not None else 60,*q[16:]]
        m=np.log(l[0]/2);lh=np.exp(np.clip(m+l[4]/2+H[1]-A[2],-2,1.6));la=np.exp(np.clip(m-l[4]/2+A[1]-H[2],-2,1.6))
        F[i,2*len(KN):]=[lh,la,(1-np.exp(-lh))*(1-np.exp(-la)),H[0]-A[0],l[0],l[1],l[2],l[3],l[5],H[16]-A[16],l[6],min(H[14],A[14])]
        r=1. if gh>ga else .5 if gh==ga else 0.;e=1/(1+10**(-(H[0]-A[0]+60)/400));x=22*(1+.5*np.log1p(abs(gh-ga)))*(r-e);H[0]+=x;A[0]-=x
        g1,g2=np.clip(gh-lh,-3,3),np.clip(ga-la,-3,3)
        for q,z,w in((H,g1,g2),(A,g2,g1)): v=max(.035,.15/(1+q[14]/3));q[1]+=v*z*.6;q[2]-=v*w*.6
        p=P[i] if P is not None else None
        if p is not None and p[0]==p[0]:
            ph=p[0]+.5*p[1];s=np.log(p[0]/p[2])-l[4]*1.2;er=s-(H[16]-A[16]);H[16]+=.15*er;A[16]-=.15*er
        else: ph=e
        b=float(gh>0 and ga>0)
        for q,f,g,z in((H,gh,ga,r-ph),(A,ga,gh,ph-r)):
            for c,vv,al in((5,f,.08),(6,g,.08),(7,f,.25),(8,g,.25),(9,z,.07),(10,z,.22),(11,b,.09),(12,float(g==0),.09),(13,float(f==0),.09),(17,b-l[1],.09)): q[c]+=al*(vv-q[c])
            q[14]+=1;q[15]=dt
        al=.01 if l[5]>100 else 1/(l[5]+12)
        for c,vv in((0,gh+ga),(1,b),(2,float(gh==ga)),(3,float(gh>ga)),(4,np.clip(gh-ga,-3,3)*.6)): l[c]+=al*(vv-l[c])
        l[5]+=1
    return F
CN=['H_'+k for k in KN]+['A_'+k for k in KN]+['lh','la','pbt','de','Lg','Lbt','Lx','Lh','Ln','dmr','L6','nmin']
if __name__=='__main__':
    t0=time.time();F=pd.DataFrame(cechy(d,P),columns=CN);print(F.shape,int(time.time()-t0))
    F['pH'],F['pX'],F['pA']=np.log(P).T;F['disp']=d.mh/d.oh;F['dispa']=d.ma/d.oa;F['marza']=(1/O).sum(1)
    rk=d.date.dt.year.values;Y=np.where(d.gh>d.ga,0,np.where(d.gh==d.ga,1,2));n=d.groupby('liga').h.transform('size').values
    duze=d.liga.str.contains(r'^(?:England: (?:Premier|Champ|League)|Spain: (?:Primera|Segunda D|La)|Germany: (?:Bund|2)|Italy: Serie [AB]|France: Ligue|Netherlands: Ere|Portugal: Prim|Belgium: Jup|Turkey: Super|Greece: Super|Scotland: Prem)').values;afr=d.kraj.isin(['Algeria','Kenya','Uganda','Egypt','Morocco','Tunisia','South Africa','Ghana','Nigeria','Zambia','Angola','Cameroon','Ivory Coast','Senegal','Africa']).values
    ll=lambda p,y:-np.log(np.clip(p[np.arange(len(y)),y],1e-9,1));Q=dict(learning_rate=.03,num_leaves=12,min_child_samples=500,feature_fraction=.35,bagging_fraction=.7,bagging_freq=1,lambda_l2=30,verbose=-1,num_threads=2,max_bin=127)
    R=np.full((len(d),3),np.nan);bt=((d.gh>0)&(d.ga>0)).values.astype(float);bA=np.full(len(d),np.nan);bB=bA.copy();price=['pH','pX','pA','Lg','Lbt','Lx','Lh','Ln']
    for z in range(2010,2016):
        a=rk<z-1;v=rk==z-1;t=rk==z;ini=np.log(P)
        m=lgb.train(dict(Q,objective='multiclass',num_class=3),lgb.Dataset(F[a],Y[a],init_score=ini[a].ravel('F')),1500,valid_sets=[lgb.Dataset(F[v],Y[v],init_score=ini[v].ravel('F'))],callbacks=[lgb.early_stopping(60,verbose=False)])
        r=np.exp(ini[t]+m.predict(F[t],raw_score=True));R[t]=r/r.sum(1,keepdims=True)
        for c,o in((price,bA),(list(F),bB)):
            b=lgb.train(dict(Q,objective='binary'),lgb.Dataset(F[c][a],bt[a]),1500,valid_sets=[lgb.Dataset(F[c][v],bt[v])],callbacks=[lgb.early_stopping(60,verbose=False)]);o[t]=b.predict(F[c][t])
        L=lambda p,k:-(bt*np.log(p)+(1-bt)*np.log(1-p))[k].mean()
        w=[]
        for nm,k in(('duże',duze),('małe',~duze),('Afryka',afr)):
            k=k&t;w.append(f'{nm} {k.sum()}: 1X2 {1e5*(ll(R[k],Y[k])-ll(P[k],Y[k])).mean():.0f}  obie strzelą {1e5*(L(bB,k)-L(bA,k)):.0f}')
        print(z,m.best_iteration,' | '.join(w),int(time.time()-t0),flush=True)
    np.savez('swiat.npz',R=R,P=P,bA=bA,bB=bB,Y=Y,bt=bt,rk=rk,duze=duze,afr=afr);F.to_pickle('swF.pkl');d.to_pickle('swd.pkl')
    mx=d[['mh','md','ma']].values
    for nm,k0 in(('duże',duze),('małe',~duze),('Afryka',afr)):
        for lo,hi in((1.8,2.6),(2.6,4)):
            for th in(.03,.06,.1):
                k=k0[:,None]&(R/P-1>=th)&(O>=lo)&(O<hi);k[:,1]=False;i,j=np.where(k)
                if len(i)>80: h=Y[i]==j;print(f'{nm} {lo}-{hi} >{th}: {len(i)} traf {h.mean():.3f} kursy {P[i,j].mean():.3f} model {R[i,j].mean():.3f} zwrot śr {(h*O[i,j]).mean():.3f} najl {(h*mx[i,j]).mean():.3f}')
        k=k0&np.isfinite(bB);r=bB-bA;q=np.nanquantile(r[k],[.1,.25,.75,.9]);print(nm,'obie strzelą: model dużo wyżej',f'{k[k&(r>q[3])].sum()} było {bt[k&(r>q[3])].mean():.3f} model {bB[k&(r>q[3])].mean():.3f} z samych kursów {bA[k&(r>q[3])].mean():.3f} | niżej było {bt[k&(r<q[0])].mean():.3f} z kursów {bA[k&(r<q[0])].mean():.3f}')
