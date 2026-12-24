# model wyboru: uczy się wprost, które z możliwych typów wchodzą częściej, niż mówi kurs
exec(open('dni.py').read().split("for zak in")[0])
import lightgbm as lgb
X=pd.read_pickle('X2.pkl'); base=[c for c in X if '_s_' not in c and c not in('D_oa','D_ao')]; hc=[c for c in base if c[:2]=='H_'];rest=[c for c in base if c[:2] not in('H_','A_')]
R=[]
for j in(0,2,3,4):
    k=np.where(ok&(mx[:,j]>=1.6)&(mx[:,j]<=4.5)&np.isfinite(pN[:,j])&np.isfinite(pS[:,j]))[0]; own,opp=('H_','A_') if j!=2 else ('A_','H_')
    F={}
    for c in hc: F['w_'+c[2:]]=X[own+c[2:]].values[k];F['r_'+c[2:]]=X[opp+c[2:]].values[k]
    s=-1 if j==2 else 1
    for c in rest: F[c]=X[c].values[k]*(s if c in('de','des','dmr') else 1)
    lg=lambda p:np.log(p/(1-p))
    F.update(j=np.full(len(k),j),lS=lg(pS[k,j]),lN=lg(pN[k,j]),rN=lg(pN[k,j])-lg(pS[k,j]),rP=lg(pS[k,j])-(lg(pop[k,j]) if j<3 else lg(po[k,j-3])),rG=(lg(np.clip(W['kursy+pilka'][k,j],.01,.99))-lg(pS[k,j])) if j<3 else 0*k,rF=(lg(np.clip(W['pilka'][k,j],.01,.99))-lg(pS[k,j])) if j<3 else 0*k,evm=pS[k,j]*mx[k,j],eva=pS[k,j]*av[k,j],evb=pS[k,j]*b[k,j],disp=mx[k,j]/av[k,j])
    F=pd.DataFrame(F).astype('float32');F['_i']=k;F['_h']=H[k,j].astype(int);R.append(F)
R=pd.concat(R,ignore_index=True); i=R._i.values;s=sez[i];ini=(R.lS.values.astype(float));fe=[c for c in R if c[0]!='_']; print(R.shape)
P=dict(objective='binary',learning_rate=.02,num_leaves=8,min_child_samples=1500,feature_fraction=.3,bagging_fraction=.6,bagging_freq=1,lambda_l2=50,verbose=-1,num_threads=2,max_bin=63)
pm=np.full(len(R),np.nan)
L=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p)).mean()
for z in range(2018,2028):
    a=s<z-1;v=s==z-1;t=s==z; m=lgb.train(P,lgb.Dataset(R[fe][a],R._h[a],init_score=ini[a]),1200,valid_sets=[lgb.Dataset(R[fe][v],R._h[v],init_score=ini[v])],callbacks=[lgb.early_stopping(100,verbose=False)]); it=max(m.best_iteration,3)
    a=s<z; ps_=0
    for q in range(3): ps_=ps_+lgb.train(dict(P,seed=q),lgb.Dataset(R[fe][a],R._h[a],init_score=ini[a]),it).predict(R[fe][t],raw_score=True)/3
    pm[t]=1/(1+np.exp(-ini[t]-ps_)); print(z,it,'wybór %.5f kursy %.5f model %.5f'%(L(pm[t],R._h[t].values),L(1/(1+np.exp(-ini[t])),R._h[t].values),L(1/(1+np.exp(-R.lN[t].values.astype(float))),R._h[t].values)),flush=True)
print(pd.Series(m.feature_importance('gain'),fe).sort_values(ascending=False).head(15).round(0).to_dict())
pX=np.full(pS.shape,np.nan); pX[i,R.j.values.astype(int)]=pm; np.save('pX.npy',pX); ok&=sez>=2018
def rap(D,n,pr):
    for a,z,t in((2018,2022,'18-22'),(2023,2027,'23-27')):
        x=D[D.s.between(a,z)]; r=[f'typy {len(x)} traf {x.h.mean():.3f} (kursy {x.q.mean():.3f}) kurs {x.o.mean():.2f} zwrot {(x.h*x.o).mean():.3f}']
        for m in(2,3):
            c=x.groupby('d').head(m).groupby('d').agg(n=('h','size'),h=('h','min'),o=('o','prod')); c=c[c.n==m]; r.append(f'kupon{m}: {len(c)} traf {c.h.mean():.3f} kurs {c.o.mean():.2f} zwrot {(c.h*c.o).mean():.3f}')
        print(f'{n:14s}{pr:7s}{t} | '+' | '.join(r))
pZ=(pN+pX)/2
for zak in((1.8,2.6),(2.0,3.5)):
    print(zak)
    for on,o in(('b365',b),('najlep',mx)):
        for n,p in(('obecna',pS),('model',pN),('wybór',pX),('wybór+model',pZ)): 
            q=np.where(np.isfinite(pX),p,np.nan); rap(dzien(q,o,*zak,False),n,on)
