# wersja 3: wspólna sieć 1X2 + gole, 38 lig, z różnicami między bukmacherami; ost. krok: zespół z drzewami
import torch,torch.nn as nn,numpy as np,pandas as pd,time,sys; torch.set_num_threads(2); NS=int(sys.argv[1])
M=pd.read_pickle('M.pkl');X=pd.read_pickle('X2.pkl');Z=np.load('kursy.npz');pop,pcl=Z['pop'].copy(),Z['pcl']
nowe=~np.isfinite(pop).all(1); pop[nowe]=pcl[nowe]
W=np.load('wyn.npz');Y=W['Y'];sez=W['sez'];ma=np.isfinite(pop).all(1)
a,b=1/M['Avg>2.5'].values.astype(float),1/M['Avg<2.5'].values.astype(float);po=a/(a+b);mo=np.isfinite(po);lo_=np.nan_to_num(np.log(po/(1-po))).astype('float32');yo=((M.FTHG+M.FTAG)>2.5).values.astype('float32')
pil=[c for c in X if '_s_' not in c and c not in('D_oa','D_ao')]
E=pd.DataFrame({'ov':lo_,'mo':mo*1.,'ah':M['AHh'].fillna(0).values,'nowe':nowe*1.})
for c in 'HDA':
    E['mx'+c]=(M['Max'+c]/M['Avg'+c]).values
    for k in('B365','BW','PS','WH'): E[k+c]=np.log((M[k+c]/M['Avg'+c]).where(lambda q:q>.2)).values
A=np.c_[X[pil].values,E.values].astype('float32'); o=np.nan_to_num(np.log(np.clip(pop,1e-6,1)),nan=-1.1).astype('float32')
dv=pd.factorize(M.Div)[0]; G=np.minimum(np.c_[M.FTHG,M.FTAG],6).astype('int64')
class N(nn.Module):
    def __init__(s,d,nd):
        super().__init__(); s.e=nn.Embedding(nd,6); s.b=nn.Sequential(nn.Linear(d+9,192),nn.SiLU(),nn.Dropout(.45),nn.Linear(192,64),nn.SiLU(),nn.Dropout(.3)); s.w=nn.Linear(64,4); s.g=nn.Linear(64,14); nn.init.zeros_(s.w.weight);nn.init.zeros_(s.w.bias)
    def forward(s,x,o,d,l): h=s.b(torch.cat([x,o,s.e(d)],1));w=s.w(h); return o+w[:,:3],l+w[:,3],s.g(h)
out=np.full((len(M),4),np.nan);t0=time.time();ll=lambda p,y:-np.log(p[np.arange(len(y)),y]);T=torch.from_numpy;ce=nn.functional.cross_entropy;bc=nn.functional.binary_cross_entropy_with_logits
lb=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p)); mof=T(mo.astype('float32'))
for s in range(2016,2028):
    tr=np.where((sez<s-1)&(sez>=2007)&ma)[0];va=np.where((sez==s-1)&ma)[0];te=np.where((sez==s)&ma)[0]
    mu=np.nanmean(A[tr],0);sd=np.nanstd(A[tr],0)+1e-6; B=np.clip(np.nan_to_num((A-mu)/sd),-4,4).astype('float32');P=[]
    for z in range(NS):
        torch.manual_seed(z+50); n=N(B.shape[1],dv.max()+1); op=torch.optim.AdamW(n.parameters(),1e-3,weight_decay=.05); best=9;bad=0
        def fw(ix):
            with torch.no_grad(): r=[n(T(B[i]),T(o[i]),T(dv[i]),T(lo_[i])) for i in np.array_split(ix,8)]
            return np.c_[torch.cat([torch.softmax(q,1) for q,_,_ in r]).numpy(),torch.cat([torch.sigmoid(q) for _,q,_ in r]).numpy()]
        for ep in range(15):
            n.train(); per=np.random.RandomState(ep*9+z).permutation(tr)
            for i in np.array_split(per,len(per)//2048):
                w=T((.92**(s-sez[i])).astype('float32')); q,u,g=n(T(B[i]),T(o[i]),T(dv[i]),T(lo_[i]))
                l=(ce(q,T(Y[i].astype('int64')),reduction='none')*w).mean()+(bc(u,T(yo[i]),reduction='none')*w*mof[i]).mean()+.15*((ce(g[:,:7],T(G[i,0]),reduction='none')+ce(g[:,7:],T(G[i,1]),reduction='none'))*w).mean()
                op.zero_grad();l.backward();op.step()
            n.eval(); r=fw(va);v=ll(r[:,:3],Y[va]).mean()+.7*lb(r[:,3],yo[va])[mo[va]].mean()
            if v<best-1e-6: best=v;bad=0;pb=fw(te)
            else:
                bad+=1
                if bad>=3: break
        P.append(pb)
    out[te]=np.mean(P,0);q=out[te];n0=nowe[te];m2=mo[te]
    print(s,len(te),'1X2: siec %.5f rynek %.5f | nowe ligi %.5f / %.5f | gole %.5f / %.5f'%(ll(q[~n0,:3],Y[te][~n0]).mean(),ll(pop[te][~n0],Y[te][~n0]).mean(),ll(q[n0,:3],Y[te][n0]).mean() if n0.any() else 0,ll(pop[te][n0],Y[te][n0]).mean() if n0.any() else 0,lb(q[:,3],yo[te])[m2].mean(),lb(po[te][m2],yo[te][m2]).mean()),int(time.time()-t0),flush=True); np.save('n3.npy',out)
print('KONIEC')
