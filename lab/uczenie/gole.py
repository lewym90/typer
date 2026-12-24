import warnings;warnings.filterwarnings('ignore')
exec(open('dni.py').read().split("def dzien")[0])
import lightgbm as lgb
from math import lgamma
X=pd.read_pickle('X2.pkl');sg=lambda x:1/(1+np.exp(-x));lg=lambda p:np.log(p/(1-p));L=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p))
ok&=np.isfinite(po).all(1); I=np.where((sez>=2008)&np.isfinite(sh).all(1)&np.isfinite(po).all(1))[0]; print(len(I))
# z kursów -> siła strzelecka obu drużyn (Poisson dopasowany do 1X2 i powyżej 2,5)
lf=np.array([lgamma(k+1) for k in range(9)]);k=np.arange(9)
def siatka(lh,la):
    a=np.exp(k*np.log(lh)[:,None]-lh[:,None]-lf);b=np.exp(k*np.log(la)[:,None]-la[:,None]-lf);return a[:,:,None]*b[:,None,:]
S2=k[:,None]+k[None];up=k[:,None]>k[None]
def dopas(p1,p2,ov):
    n=len(p1);t=np.full(n,2.6);d=np.zeros(n)
    for _ in range(25):
        f=lambda t,d:(lambda g:((g*(S2>2.5)).sum((1,2)),(g*up).sum((1,2))-(g*up.T).sum((1,2))))(siatka(np.maximum((t+d)/2,.05),np.maximum((t-d)/2,.05)))
        a,b=f(t,d);a1,_=f(t+.01,d);_,b1=f(t,d+.01);t=np.clip(t+np.clip((ov-a)/((a1-a)/.01+1e-6),-.5,.5),.6,7);d=np.clip(d+np.clip((p1-p2-b)/((b1-b)/.01+1e-6),-.5,.5),-t+.12,t-.12)
    return np.maximum((t+d)/2,.05),np.maximum((t-d)/2,.05)
lh,la=dopas(sh[I,0],sh[I,2],po[I,0])
gh,ga=M.FTHG.values[I],M.FTAG.values[I]
C={'BTTS Tak':((1-np.exp(-lh))*(1-np.exp(-la)),(gh>0)&(ga>0)),'H o0.5':(1-np.exp(-lh),gh>0),'A o0.5':(1-np.exp(-la),ga>0),'H o1.5':(1-np.exp(-lh)*(1+lh),gh>1),'A o1.5':(1-np.exp(-la)*(1+la),ga>1)}
F1=pd.DataFrame(dict(lh=lh,la=la,t=lh+la,d=lh-la,ad=abs(lh-la),pd=sh[I,1],p1=sh[I,0],p2=sh[I,2],ov=po[I,0],mn=np.minimum(lh,la)))
tc=[c for c in X if c not in ('lh','la') and '_s_' not in c and c not in('D_oa','D_ao')]; F2=pd.concat([F1,X[tc].iloc[I].reset_index(drop=True)],axis=1).astype('float32')
P=dict(objective='binary',learning_rate=.03,num_leaves=6,min_child_samples=1000,feature_fraction=.3,bagging_fraction=.6,bagging_freq=1,lambda_l2=50,verbose=-1,num_threads=1,max_bin=63); s=sez[I]
for n,(p,y) in C.items():
    y=y.astype(float);p=np.clip(p,.02,.98);o1=np.full(len(I),np.nan);o2=o1.copy();b0=o1.copy()
    for z in range(2017,2028,2):
        a=s<z-1;v=s==z-1;t=(s==z)|(s==z+1)
        for F,o in((F1,o1),(F2,o2)):
            m=lgb.train(P,lgb.Dataset(F[a],y[a],init_score=lg(p[a])),1500,valid_sets=[lgb.Dataset(F[v],y[v],init_score=lg(p[v]))],callbacks=[lgb.early_stopping(60,verbose=False)]);o[t]=sg(lg(p[t])+m.predict(F[t],raw_score=True))
        b0[t]=sg(lg(p[t])+lg(y[a].mean())-lg(p[a].mean()))
    t=s>=2017;e=[]
    for z in range(2017,2028): e.append(round((L(o2,y)-L(o1,y))[s==z].mean()*1e5))
    print(f'{n:9s} Poisson {L(p,y)[t].mean():.5f} przesunięty {L(b0,y)[t].mean():.5f} kursy uczone {L(o1,y)[t].mean():.5f} +drużyny {L(o2,y)[t].mean():.5f} | sezony {e}')
    for q in(0,.25,.5,.75,1)[:-1]:
        r=(o2-o1);lo,hi=np.nanquantile(r[t],[q,q+.25]);c=t&(r>=lo)&(r<=hi);print(f'    ćwiartka {q}: bez {o1[c].mean():.3f} z {o2[c].mean():.3f} było {y[c].mean():.3f}')
    lgb.train(P,lgb.Dataset(F1,y,init_score=lg(p)),200).save_model(f'g_{n.replace(" ","_")}.txt')
