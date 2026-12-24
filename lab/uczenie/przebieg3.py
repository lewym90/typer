import warnings;warnings.filterwarnings('ignore')
import pandas as pd,numpy as np,lightgbm as lgb,collections,time,swiat
E=pd.read_pickle('E.pkl');E=E.sort_values('date',kind='stable').reset_index(drop=True);E['gh']=E.homeTeamScore;E['ga']=E.awayTeamScore
D=E.assign(kraj='x',h=E.homeTeamId.astype(str),a=E.awayTeamId.astype(str));F0=pd.DataFrame(swiat.cechy(D[['liga','date','h','a','gh','ga','kraj']],None),columns=swiat.CN).drop(columns=['H_mr','A_mr','dmr','H_rm','H_rmf','A_rm','A_rmf'])
# oceny z przebiegu: każda cecha drużyny liczona jako odchyłka od tego, co rywale zwykle dopuszczają (atak i obrona), z zanikiem
sk=['xg','xop','pole','cel','duza','strz','x_rem','x_prow','x_przeg','x_p1','x_kon'];st=['possessionPct','wonCorners','totalShots','shotsOnTarget','foulsCommitted','yellowCards','totalPasses','totalCrosses','totalLongBalls','interceptions','saves']
C=[('H_'+c,'A_'+c) for c in sk]+[('Ht_'+c,'At_'+c) for c in st];V=E[[x for p in C for x in p]].values.astype(float).reshape(len(E),len(C),2)
prz=E.prz.values;N=len(C)
def minuty(p,gh,ga):
    if not isinstance(p,list): return None
    f=lambda z:[m for m,x in p if x==z];h,a=f(1),f(-1);s=0;mx=mn=0;pr=0
    for m,x in p: s+=x;mx=max(mx,s);mn=min(mn,s)
    return dict(p1h=sum(m<=46 for m in h),p1a=sum(m<=46 for m in a),k_h=sum(m>75 for m in h),k_a=sum(m>75 for m in a),pierw=p[0][1] if p else 0,odr_h=float(mn<0 and gh>=ga),odr_a=float(mx>0 and ga>=gh))
AT=collections.defaultdict(lambda:np.zeros(N));DF=collections.defaultdict(lambda:np.zeros(N));NN=collections.defaultdict(lambda:np.zeros(N));LG=collections.defaultdict(lambda:[None,0]);W=collections.defaultdict(lambda:[0,0,0,0,0,0,0,0.])
gm=np.nanmean(V,0);O=np.full((len(E),4*N+N*2+14),np.nan,'float32')
for i,(l,h,a,gh,ga) in enumerate(zip(E.liga,E.homeTeamId,E.awayTeamId,E.gh,E.ga)):
    L=LG[l];L[0]=gm.copy() if L[0] is None else L[0]
    O[i,:N]=AT[h];O[i,N:2*N]=DF[h];O[i,2*N:3*N]=AT[a];O[i,3*N:4*N]=DF[a];O[i,4*N:5*N]=L[0][:,0]+(AT[h]+DF[a])*1.;O[i,5*N:6*N]=L[0][:,1]+(AT[a]+DF[h])*1.
    wh,wa=W[h],W[a];O[i,6*N:]=[*wh[:7],*wa[:7]] ;O[i,6*N+13]=min(NN[h][0],NN[a][0])
    v=V[i];k=np.isfinite(v).all(1)
    if k.any():
        r1=np.where(k,v[:,0]-L[0][:,0]-AT[h]-DF[a],0);r2=np.where(k,v[:,1]-L[0][:,1]-AT[a]-DF[h],0)
        lr=lambda t:np.maximum(.06,.3/(1+NN[t]/3))
        ah,aa=lr(h)*k,lr(a)*k;AT[h]=AT[h]+ah*r1*.6;DF[h]=DF[h]+ah*r2*.6;AT[a]=AT[a]+aa*r2*.6;DF[a]=DF[a]+aa*r1*.6;NN[h]=NN[h]+k;NN[a]=NN[a]+k
        L[1]+=1;L[0]=L[0]+np.where(k[:,None],(v-L[0])*max(.01,1/(L[1]+15)),0)
    m=minuty(prz[i],gh,ga)
    if m:
        for w,z in((wh,(m['p1h'],m['p1a'],m['k_h'],m['k_a'],m['pierw'],m['odr_h'],m['odr_a'])),(wa,(m['p1a'],m['p1h'],m['k_a'],m['k_h'],-m['pierw'],m['odr_a'],m['odr_h']))):
            for q,x in enumerate(z): w[q]+=.1*(x-w[q])
nk=[c for c,_ in C];cn=[f'{p}{c}' for p in('ha_','hd_','aa_','ad_') for c in nk]+['oh_'+c for c in nk]+['oa_'+c for c in nk]+[f'{s}{x}' for s in('hm_','am_') for x in('p1','p1s','k','ks','pierw','odr','strata')];cn[-1]='nx'
F1=pd.DataFrame(O,columns=cn);X=pd.concat([F0,F1],axis=1);pd.concat([E[['eventId','date','liga','h','a','gh','ga']],X],axis=1).to_pickle('EX.pkl')
gh,ga=E.gh.values,E.ga.values;bw=(E.statusId==28).values;ma=(F1.nx>=5).values&bw;y={'obie strzelą':(gh>0)&(ga>0),'ponad 2,5':gh+ga>2.5,'gospodarz wygra':gh>ga,'gość wygra':gh<ga,'gosp. strzeli':gh>0,'gość strzeli':ga>0}
yr=E.date.values;tr=ma&(yr<np.datetime64('2025-12-01'));va=ma&(yr>=np.datetime64('2025-12-01'))&(yr<np.datetime64('2026-04-01'));te=ma&(yr>=np.datetime64('2026-04-01'));print('nauka',tr.sum(),'dobór',va.sum(),'sprawdzian',te.sum())
Q=dict(objective='binary',learning_rate=.02,num_leaves=6,min_child_samples=300,feature_fraction=.25,bagging_fraction=.7,bagging_freq=1,lambda_l2=30,verbose=-1,num_threads=2);ll=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p))
for n,t in y.items():
    t=t.astype(float);R={}
    for nm,c in(('wyniki',list(F0)),('przebieg',cn+['Lg','Lbt','Lx','Lh']),('razem',list(X))):
        o=0
        for s in range(4): m=lgb.train(dict(Q,seed=s),lgb.Dataset(X[c][tr],t[tr]),2000,valid_sets=[lgb.Dataset(X[c][va],t[va])],callbacks=[lgb.early_stopping(80,verbose=False)]);o=o+m.predict(X[c][te])/4
        R[nm]=o
    b=ll(np.full(te.sum(),t[tr].mean()),t[te]);d=ll(R['razem'],t[te])-ll(R['wyniki'],t[te])
    print(f'{n:16s} wiedza ponad zgadywanie: same wyniki {1e5*(b-ll(R["wyniki"],t[te])).mean():.0f} | sam przebieg {1e5*(b-ll(R["przebieg"],t[te])).mean():.0f} | razem {1e5*(b-ll(R["razem"],t[te])).mean():.0f} | zysk pewność z={-d.mean()/d.std()*len(d)**.5:.1f}',flush=True)
