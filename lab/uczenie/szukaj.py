# długie losowe szukanie: sieci, drzewa, sieci czytające historię drużyn; każdy model uczony krocząco sezon po sezonie
import torch,torch.nn as nn,numpy as np,pandas as pd,time,sys,os,json,collections,lightgbm as lgb,warnings; warnings.filterwarnings('ignore'); torch.set_num_threads(2)
M=pd.read_pickle('M.pkl');X=pd.read_pickle('X2.pkl');Z=np.load('kursy.npz');pop,pcl=Z['pop'].copy(),Z['pcl'];nowe=~np.isfinite(pop).all(1);pop[nowe]=pcl[nowe]
W=np.load('wyn.npz');Y=W['Y'];sez=W['sez'];ma=np.isfinite(pop).all(1);mk=np.where(np.isfinite(pcl),pcl,pop)
pil=[c for c in X if '_s_' not in c and c not in('D_oa','D_ao')];E=pd.DataFrame({'ah':M['AHh'].values})
q=1/M[['Avg>2.5','Avg<2.5']].values.astype(float);E['ov']=q[:,0]/q.sum(1)
for c in 'HDA':
    E['mx'+c]=(M['Max'+c]/M['Avg'+c]).values
    for k in('B365','BW','PS','WH'): E[k+c]=np.log((M[k+c]/M['Avg'+c]).where(lambda q:q>.2)).values
A=np.c_[X[pil].values,E.values].astype('float32');nz=pil+list(E);o=np.nan_to_num(np.log(np.clip(pop,1e-6,1)),nan=-1.1).astype('float32');dv=pd.factorize(M.Div)[0]
G=np.minimum(np.c_[M.FTHG,M.FTAG],6).astype('int64');T=torch.from_numpy;ll=lambda p,y:-np.log(np.clip(p[np.arange(len(y)),y],1e-9,1))
grup=[('H_r_','A_r_','D_r'),('H_st','H_sh','H_co','A_st','A_sh','A_co','lhs','las'),('H_mkt','A_mkt','H_mr','A_mr','dmr'),('B365','BW','PS','WH','mx'),('R','mies','dt'),('H_win','H_unb','H_lose','A_win','A_unb','A_lose','H_pts','A_pts')]
def sekw(n=12):
    if os.path.exists('S.npy'): return np.load('S.npy',mmap_mode='r')
    kr=[d.split('_')[0] if '_' in d else {'EC':'E'}.get(d,d.rstrip('0123456789')) for d in M.Div]; H=collections.defaultdict(lambda:collections.deque(maxlen=n));S=np.zeros((len(M),2,n,11),'float32')
    v=M[['HomeTeam','AwayTeam','FTHG','FTAG','HST','AST','HS','AS']].values;d=M.date.values.astype('datetime64[D]').astype(int);el=X[['H_elo','A_elo']].values
    for i in range(len(M)):
        for z in(0,1):
            h=H[(kr[i],v[i][z])]
            for t,(dd,r) in enumerate(reversed(h)): S[i,z,n-1-t,:10]=r;S[i,z,n-1-t,10]=min((d[i]-dd)/30,6)
        g=v[i]; p=mk[i] if np.isfinite(mk[i]).all() else np.array([.44,.27,.29])
        for z in(0,1):
            f=lambda a,b,s,m:(0 if a!=a else (a-m)/s)
            a,b=(2,3) if z==0 else (3,2);c,e=(4,5) if z==0 else (5,4);k,l=(6,7) if z==0 else (7,6); xp=3*p[0 if z==0 else 2]+p[1]; pt=3 if g[a]>g[b] else 1 if g[a]==g[b] else 0
            H[(kr[i],g[z])].append((d[i],(1,z*2-1,(g[a]-1.3)/1.2,(g[b]-1.3)/1.2,f(g[c],0,2.5,4.5),f(g[e],0,2.5,4.5),f(g[k],0,5,12),f(g[l],0,5,12),(pt-xp)/1.3,(el[i][1-z]-1500)/150)))
    np.save('S.npy',S);return S
class N(nn.Module):
    def __init__(s,d,h,k,p,g):
        super().__init__();s.e=nn.Embedding(dv.max()+1,6);s.g=nn.GRU(11,g,batch_first=True) if g else None;d=d+9+2*g;s.b=nn.Sequential(nn.Linear(d,h),nn.SiLU(),nn.Dropout(p),nn.Linear(h,k),nn.SiLU(),nn.Dropout(p*.7));s.w=nn.Linear(k,3);s.q=nn.Linear(k,14);nn.init.zeros_(s.w.weight);nn.init.zeros_(s.w.bias)
    def forward(s,x,o,d,S=None):
        z=[x,o,s.e(d)]
        if s.g is not None: z+=[s.g(S[:,0])[0][:,-1],s.g(S[:,1])[0][:,-1]]
        h=s.b(torch.cat(z,1));return o+s.w(h),s.q(h)
R=np.random.RandomState(int(sys.argv[1]));kon=time.time()+float(sys.argv[2])*60
while time.time()<kon:
    t0=time.time();kind=R.choice(['mlp','mlp','gbm','gru']);wyk=[i for i in range(len(grup)) if R.rand()<.25];ix=[i for i,c in enumerate(nz) if not any(c.startswith(p) for g in wyk for p in grup[g])]
    c=dict(kind=str(kind),wyk=wyk,dec=float(R.choice([.85,.92,.97])),od=int(R.choice([2007,2010,2013])))
    if kind=='gbm': c.update(lr=float(R.choice([.02,.03])),nl=int(R.choice([4,8,15,31])),mc=int(R.choice([300,800,2000])),ff=float(R.choice([.15,.3,.5])),l2=float(R.choice([5,30,150])),xt=bool(R.rand()<.5))
    else: c.update(h=int(R.choice([96,192,320])),k=int(R.choice([32,64])),p=float(R.choice([.3,.45,.6])),lr=float(R.choice([5e-4,1e-3,2e-3])),wd=float(R.choice([.02,.1,.3])),bs=int(R.choice([1024,2048])),gl=float(R.choice([0,.15,.4])),g=int(R.choice([16,24])) if kind=='gru' else 0,seed=int(R.randint(1e6)))
    if kind=='gru': c['bs']=2048;c['od']=2013
    S=sekw() if kind=='gru' else None
    out=np.full((len(M),3),np.nan,'float32')
    for s in range(2016,2028):
        w=c['dec']**(s-sez);tr=np.where((sez<s-1)&(sez>=c['od'])&ma)[0];va=np.where((sez==s-1)&ma)[0];te=np.where((sez==s)&ma)[0]
        if kind=='gbm':
            P=dict(objective='multiclass',num_class=3,learning_rate=c['lr'],num_leaves=c['nl'],min_child_samples=c['mc'],feature_fraction=c['ff'],bagging_fraction=.6,bagging_freq=1,lambda_l2=c['l2'],extra_trees=c['xt'],verbose=-1,num_threads=2,max_bin=63)
            D=lambda i:lgb.Dataset(A[np.ix_(i,ix)],Y[i],weight=w[i],init_score=o[i].astype(float).ravel('F'))
            d1=D(tr);m=lgb.train(P,d1,400,valid_sets=[D(va)],callbacks=[lgb.early_stopping(40,verbose=False)]);r=o[te]+m.predict(A[np.ix_(te,ix)],raw_score=True);r=np.exp(r);out[te]=r/r.sum(1,keepdims=True)
        else:
            a=A[:,ix];mu=np.nanmean(a[tr],0);sd=np.nanstd(a[tr],0)+1e-6;B=np.clip(np.nan_to_num((a-mu)/sd),-4,4).astype('float32');torch.manual_seed(c['seed']+s);n=N(len(ix),c['h'],c['k'],c['p'],c['g']);op=torch.optim.AdamW(n.parameters(),c['lr'],weight_decay=c['wd']);best=9;bad=0;ce=nn.functional.cross_entropy
            I=lambda i:(T(B[i]),T(o[i]),T(dv[i]),T(np.asarray(S[np.sort(i)])[np.argsort(np.argsort(i))]) if S is not None else None)
            def fw(j):
                with torch.no_grad(): return torch.cat([torch.softmax(n(*I(i))[0],1) for i in np.array_split(j,8)]).numpy()
            for ep in range(12):
                n.train()
                for i in np.array_split(np.random.RandomState(ep+s).permutation(tr),max(len(tr)//c['bs'],1)):
                    ww=T(w[i].astype('float32'));q,g=n(*I(i));l=(ce(q,T(Y[i].astype('int64')),reduction='none')*ww).mean()
                    if c['gl']: l=l+c['gl']*((ce(g[:,:7],T(G[i,0]),reduction='none')+ce(g[:,7:],T(G[i,1]),reduction='none'))*ww).mean()
                    op.zero_grad();l.backward();op.step()
                n.eval();v=ll(fw(va),Y[va]).mean()
                if v<best-1e-6: best=v;bad=0;out[te]=fw(te)
                else:
                    bad+=1
                    if bad>=2: break
    f=lambda a,b:(ll(out[k:=ma&~nowe&(sez>=a)&(sez<=b)],Y[k])-ll(pop[k],Y[k])).mean()*1e5
    n_=len(os.listdir('szuk'));fn=f'szuk/{int(time.time())}_{sys.argv[1]}.npy';np.save(fn,out);c.update(wyb=round(f(2016,2021),1),plik=fn,t=int(time.time()-t0));open('szuk.jsonl','a').write(json.dumps(c)+'\n')
