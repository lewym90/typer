# mocniejszy model „obie strzelą”: drzewa różnych typów + sieci; dobór tylko na danych 2012–2015
import warnings;warnings.filterwarnings('ignore')
import numpy as np,pandas as pd,lightgbm as lgb,torch,torch.nn as nn,pickle,time;torch.set_num_threads(2)
from swiat import *
F=pd.DataFrame(cechy(d,None),columns=CN).drop(columns=[c for c in CN if c.endswith('_mr') or c=='dmr']);p3=np.log(P);F['pH'],F['pX'],F['pA']=p3.T
F['sbt']=F.H_bt+F.A_bt;F['sbr']=F.H_bres+F.A_bres;F['x1']=F.H_gs+F.A_ga;F['x2']=F.A_gs+F.H_ga;F['m']=np.minimum(F.lh,F.la);F['sf']=F.H_fts+F.A_cs;F['sf2']=F.A_fts+F.H_cs
rk=d.date.dt.year.values;y=((d.gh>0)&(d.ga>0)).values.astype(float);lg=lambda p:np.log(p/(1-p));sg=lambda x:1/(1+np.exp(-x));ll=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p))
bas=['pH','pX','pA','Lg','Lbt','Lx','Lh','Ln'];Q=dict(objective='binary',learning_rate=.03,num_leaves=12,min_child_samples=500,feature_fraction=.35,bagging_fraction=.7,bagging_freq=1,lambda_l2=30,verbose=-1,num_threads=2,max_bin=127)
V={'baza':(bas,{}),'g12':(list(F),{}),'g5':(list(F),dict(num_leaves=5)),'g31':(list(F),dict(num_leaves=31,min_child_samples=2000,feature_fraction=.2)),'los':(list(F),dict(extra_trees=True,num_leaves=16))}
R={k:np.full(len(d),np.nan) for k in V}|{'siec':np.full(len(d),np.nan)};it={};t0=time.time()
Z=F.values.astype('float32');mu,sd=np.nanmean(Z[rk<2012],0),np.nanstd(Z[rk<2012],0)+1e-6;Z=np.clip(np.nan_to_num((Z-mu)/sd),-4,4)
def siec(a,v,t,seeds=3,ep=None):
    O=[];ME=[]
    for s in range(seeds):
        torch.manual_seed(s);n=nn.Sequential(nn.Linear(Z.shape[1],128),nn.SiLU(),nn.Dropout(.3),nn.Linear(128,48),nn.SiLU(),nn.Dropout(.2),nn.Linear(48,1));o=torch.optim.AdamW(n.parameters(),1e-3,weight_decay=.05);b=9;bad=0
        ia=np.where(a)[0]
        for e in range(ep or 12):
            n.train()
            for i in np.array_split(np.random.RandomState(e+s).permutation(ia),len(ia)//2048): l=nn.functional.binary_cross_entropy_with_logits(n(torch.from_numpy(Z[i]))[:,0],torch.from_numpy(y[i].astype('float32')));o.zero_grad();l.backward();o.step()
            n.eval()
            if ep: continue
            with torch.no_grad(): vv=ll(sg(n(torch.from_numpy(Z[v]))[:,0].numpy().astype(float)),y[v]).mean()
            if vv<b: b=vv;bad=0;be=e+1;out=n(torch.from_numpy(Z[t]))[:,0].detach().numpy()
            else:
                bad+=1
                if bad>2: break
        if not ep: O.append(out);ME.append(be)
        else: O.append({k:v_.numpy() for k,v_ in n.state_dict().items()})
    return O,ME
for a,v,t in((rk<2011,rk==2011,(rk==2012)|(rk==2013)),(rk<2013,rk==2013,rk>=2014)):
    for k,(c,q) in V.items():
        m=lgb.train(dict(Q,**q),lgb.Dataset(F[c][a],y[a]),2500,valid_sets=[lgb.Dataset(F[c][v],y[v])],callbacks=[lgb.early_stopping(80,verbose=False)]);it[k]=m.best_iteration;R[k][t]=m.predict(F[c][t],raw_score=True)
    O,ME=siec(a,v,t);R['siec'][t]=np.mean(O,0);print(int(time.time()-t0),it,ME,flush=True)
k=(rk>=2012)&(F.nmin>=8).values;b=ll(sg(R['baza'][k]),y[k])
R['zesp']=np.mean([R[x] for x in('g12','g5','g31','los','siec')],0)
for n,r in R.items(): print(n,round((ll(sg(r[k]),y[k])-b).mean()*1e5,1),[round((ll(sg(r[k]),y[k])-b)[rk[k]==z].mean()*1e5) for z in range(2012,2016)])
W=[]
for n,(c,q) in V.items(): W.append((n,c,lgb.train(dict(Q,**q),lgb.Dataset(F[c],y),it[n])))
S,_=siec(np.ones(len(d),bool),None,None,3,max(ME[0],2));pickle.dump(dict(gbm=W,siec=S,mu=mu,sd=sd,kol=list(F)),open('btts_mod.pkl','wb'));print('zapis',int(time.time()-t0))
