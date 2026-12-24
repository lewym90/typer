import warnings;warnings.filterwarnings('ignore')
import numpy as np,pandas as pd,lightgbm as lgb,pickle
from swiat import *
F=pd.DataFrame(cechy(d,None),columns=CN).drop(columns=[c for c in CN if c.endswith('_mr') or c=='dmr']);p3=np.log(P);F['pH'],F['pX'],F['pA']=p3.T
rk=d.date.dt.year.values;gh,ga=d.gh.values,d.ga.values;Y=np.where(gh>ga,0,np.where(gh==ga,1,2));lg=lambda p:np.log(p/(1-p));sg=lambda x:1/(1+np.exp(-x))
bas=['pH','pX','pA','Lg','Lbt','Lx','Lh','Ln'];CEL={'BTTS Tak':(gh>0)&(ga>0),'H o0.5':gh>0,'A o0.5':ga>0,'Over 2.5':gh+ga>2.5,'H o1.5':gh>1,'A o1.5':ga>1,'1':Y==0,'2':Y==2}
Q=dict(objective='binary',learning_rate=.03,num_leaves=12,min_child_samples=500,feature_fraction=.35,bagging_fraction=.7,bagging_freq=1,lambda_l2=30,verbose=-1,num_threads=2,max_bin=127)
ll=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p));mod={}
hi=(F.nmin>=8).values
for n,y in CEL.items():
    y=y.astype(float);ini=p3[:,0 if n=='1' else 2] if n in('1','2') else None
    if ini is not None: ini=lg(np.exp(ini))
    A=np.full(len(d),np.nan);B=A.copy();it=[]
    for a,v,t in((rk<2011,rk==2011,(rk==2012)|(rk==2013)),(rk<2013,rk==2013,rk>=2014)):
        for c,o in((bas,A),(list(F),B)):
            I=lambda k:None if ini is None else ini[k]
            m=lgb.train(Q,lgb.Dataset(F[c][a],y[a],init_score=I(a)),2000,valid_sets=[lgb.Dataset(F[c][v],y[v],init_score=I(v))],callbacks=[lgb.early_stopping(60,verbose=False)]);r=m.predict(F[c][t],raw_score=True);o[t]=sg(r+(0 if ini is None else ini[t]));it.append(m.best_iteration)
    k=np.isfinite(B)&hi;r=lg(B)-lg(A);s=[round(1e5*(ll(B,y)-ll(A,y))[k&(rk==z)].mean()) for z in range(2012,2016)];q=np.quantile(r[k],[.1,.9]);u=k&(r>q[1]);w=k&(r<q[0])
    print(f'{n:9s} zysk z historii po latach {s} | mocno za: było {y[u].mean():.3f} model {B[u].mean():.3f} same kursy {A[u].mean():.3f} | mocno przeciw: {y[w].mean():.3f} / {B[w].mean():.3f} / {A[w].mean():.3f}',flush=True)
    for nm,c,i in(('A',bas,it[2]),('B',list(F),it[3])): mod[n,nm]=(c,lgb.train(Q,lgb.Dataset(F[c],y,init_score=ini),max(i,20)))
pickle.dump(mod,open('swiat_mod.pkl','wb'))
