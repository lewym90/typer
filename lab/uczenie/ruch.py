import warnings;warnings.filterwarnings('ignore')
exec(open('dni.py').read().split("for zak in")[0])
import lightgbm as lgb,time
X=pd.read_pickle('X2.pkl');pcl=Z['pcl'];psc=moc2(g(['PSCH','PSCD','PSCA']));cel=np.where(np.isfinite(psc),psc,pcl);tc=[c for c in X if '_s_' not in c and c not in('D_oa','D_ao')]
lr=lambda p:np.c_[np.log(p[:,0]/p[:,1]),np.log(p[:,2]/p[:,1])]
E=pd.DataFrame({'s0':lr(sh)[:,0],'s1':lr(sh)[:,1],'g':po[:,0],'ah':M['AHh'].values,'ahr':M['AvgAHH'].values/M['AvgAHA'].values})
R0=lr(pop)
for k in('B365','BW','PS','WH','Avg','Max','BFE'):
    q=moc2(g([k+x for x in 'HDA']));q=lr(q)-lr(sh);E[k+'a'],E[k+'b']=q[:,0],q[:,1];E[k+'m']=(1/g([k+x for x in 'HDA'])).sum(1)
for i,n in enumerate(('nnH','nnD','nnA')): E[n]=np.log(nn[:,i])-np.log(sh[:,i])
E['dv']=pd.factorize(M.Div)[0]
D=pd.concat([E,X[tc]],axis=1).astype('float32');T_=lr(cel)-lr(sh);u=np.isfinite(T_).all(1)&(abs(T_)<1.5).all(1)&np.isfinite(sh).all(1)
print('mecze z ruchem kursu',pd.Series(sez[u]).value_counts().sort_index().to_dict())
P=dict(objective='regression',learning_rate=.03,num_leaves=31,min_child_samples=200,feature_fraction=.3,bagging_fraction=.7,bagging_freq=1,lambda_l2=20,verbose=-1,num_threads=2,max_bin=127)
pr=np.full((len(M),2),np.nan);t0=time.time();ll=lambda p,y:-np.log(np.clip(p[np.arange(len(y)),y],1e-9,1))
ses=sorted(set(sez[u]))
def softm(l): z=np.c_[l[:,0],np.zeros(len(l)),l[:,1]];q=np.exp(z);return q/q.sum(1,keepdims=True)
for s in ses[2:]:
    te=(sez==s)&np.isfinite(sh).all(1)&ok
    if te.sum()<100: continue
    r=[]
    for c in(0,1):
        a=u&(sez<s-1);v=u&(sez==s-1);m=lgb.train(P,lgb.Dataset(D[a],T_[a,c]),2000,valid_sets=[lgb.Dataset(D[v],T_[v,c])],callbacks=[lgb.early_stopping(80,verbose=False)]);a=u&(sez<s);m=lgb.train(P,lgb.Dataset(D[a],T_[a,c]),max(m.best_iteration,5));pr[te,c]=m.predict(D[te]);k=te&u
        r.append(1-((T_[k,c]-pr[k,c])**2).mean()/(T_[k,c]**2).mean() if k.any() else 0)
    q=softm(lr(sh[te])+pr[te]);b0=ll(sh[te],Y[te]).mean();print(s,te.sum(),'wyjaśniony ruch %.3f %.3f'%tuple(r),'względem kursów rano: ruch %.0f, model wyniku %.0f, zamknięcie %.0f'%tuple(1e5*(np.nanmean(ll(x[te],Y[te]))-b0) for x in(softm(lr(sh)+np.nan_to_num(pr)),nn,cel)),int(time.time()-t0),flush=True)
print(pd.Series(m.feature_importance('gain'),D.columns).sort_values(ascending=False).head(14).round(1).to_dict())
rc=softm(lr(sh)+pr);np.save('ruch.npy',rc)
ok&=np.isfinite(rc).all(1);A=lambda p:np.c_[p,np.full((len(M),2),np.nan)]
V=(('obecna',sh),('model wyniku',gm(nn,sh)),('ruch kursu',rc),('ruch+wynik',gm(rc,nn)),('ruch+wynik x1.5',gm(rc,rc,nn,nn,nn,sh)))
print('typy z zamkn.: o ile kurs brany rano wyższy od końcowego sprawiedliwego')
for zak in((1.8,2.6),(2.0,3.5)):
    print(zak)
    for on,o in(('b365',b),('najlep',mx)):
        for n,p in V:
            d=dzien(A(p),o,*zak,False);rap(d,n,on);z=cel[d.i.values,d.j.values]*d.o.values;print(f'      prawdziwa wartość wg kursu końcowego {np.nanmean(z):.3f}')
