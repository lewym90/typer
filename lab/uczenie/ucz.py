import pandas as pd,numpy as np,lightgbm as lgb,sys,time
M=pd.read_pickle('M.pkl');X=pd.read_pickle('X2.pkl');Z=np.load('kursy.npz');op,cl,pop,pcl=[Z[k] for k in('op','cl','pop','pcl')]
Y=np.where(M.FTHG>M.FTAG,0,np.where(M.FTHG==M.FTAG,1,2)); sez=np.where(M.date.dt.month<7,M.date.dt.year,M.date.dt.year+1)
sq=[c for c in X if '_s_' in c or c in('D_oa','D_ao')]; pil=[c for c in X if c not in sq]
O=pd.DataFrame(np.log(pop),columns=['oH','oD','oA']);
o25=1/M['Avg>2.5'].values;u25=1/M['Avg<2.5'].values;O['ov']=o25/(o25+u25);O['ah']=M['AHh'].values
nk=M[['MaxH','MaxD','MaxA']].values/M[['AvgH','AvgD','AvgA']].values
for i,c in enumerate('HDA'): O['mx'+c]=nk[:,i]
for c in 'HDA':
    for b in('B365','BW','PS','WH'): O[b+c]=np.log(M[b+c].values/M['Avg'+c].values)
ma=np.isfinite(pop).all(1)
P=dict(objective='multiclass',num_class=3,learning_rate=.025,num_leaves=15,min_child_samples=600,feature_fraction=.35,bagging_fraction=.7,bagging_freq=1,lambda_l2=30,verbose=-1,num_threads=2,max_bin=127)
def ll(p,y): return -np.log(np.clip(p[np.arange(len(y)),y],1e-9,1))
ks=[('pilka',pil,False,None),('kursy',[],True,None),('kursy+pilka',pil,True,None),('kursy+pilka+sklady',pil+sq,True,'gid')]
out={k[0]:np.full((len(M),3),np.nan) for k in ks}; t0=time.time()
for s in range(2016,2028):
    te=(sez==s)&ma; tr=(sez<s)&(sez>=2007)&ma; 
    w=.9**(s-sez)
    for n,c,o,g in ks:
        a=tr&(M.gid.values>0) if g else tr; b=te&(M.gid.values>0) if g else te
        if b.sum()<50: continue
        D=pd.concat(([O] if o else [])+([X[c]] if c else []),axis=1).astype('float32')
        ini=np.log(pop) if o else np.zeros((len(M),3))
        va=a&(sez==s-1); tt=a&(sez<s-1)
        m=lgb.train(P,lgb.Dataset(D[tt],Y[tt],weight=w[tt],init_score=ini[tt].ravel('F')),1500,valid_sets=[lgb.Dataset(D[va],Y[va],init_score=ini[va].ravel('F'))],callbacks=[lgb.early_stopping(80,verbose=False)])
        it=max(m.best_iteration,5); m=lgb.train(P,lgb.Dataset(D[a],Y[a],weight=w[a],init_score=ini[a].ravel('F')),int(it*1.1))
        r=ini[b]+m.predict(D[b],raw_score=True); r=np.exp(r-r.max(1,keepdims=True)); out[n][b]=r/r.sum(1,keepdims=True)
        print(s,n,b.sum(),it,'model %.5f rynek %.5f zamk %.5f'%(ll(out[n][b],Y[b]).mean(),ll(pop[b],Y[b]).mean(),np.nanmean(ll(pcl[b],Y[b]))),int(time.time()-t0),flush=True)
    np.savez('wyn.npz',Y=Y,sez=sez,**out)
print('KONIEC')
