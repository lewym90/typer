# druga rodzina: sieci neuronowe uczone na przeszłości, kilka sztuk uśrednianych; poprawka do kursów
import torch,torch.nn as nn,numpy as np,pandas as pd,time; torch.set_num_threads(2); import sys; TR,NS,OUT=sys.argv[1],int(sys.argv[2]),sys.argv[3]
M=pd.read_pickle('M.pkl');X=pd.read_pickle('X2.pkl');Z=np.load('kursy.npz');pop,pcl=Z['pop'],Z['pcl']
W=np.load('wyn.npz');Y=W['Y'];sez=W['sez'];
if TR in('zamk','zamk0'): pop=pcl
ma=np.isfinite(pop).all(1)
if TR in('zamk','ranog','zamk0'): ma&=M.gid.values>0
pil=list(X) if TR=='zamk' else [c for c in X if '_s_' not in c and c not in('D_oa','D_ao')]
A=X[pil].values.astype('float32'); o=np.nan_to_num(np.log(np.clip(pop,1e-6,1)),nan=-1.1).astype('float32')
dv=pd.factorize(M.Div)[0]; G=np.minimum(np.c_[M.FTHG,M.FTAG],6).astype('int64')
class N(nn.Module):
    def __init__(s,d,nd):
        super().__init__(); s.e=nn.Embedding(nd,6); s.b=nn.Sequential(nn.Linear(d+3+6,128),nn.SiLU(),nn.Dropout(.4),nn.Linear(128,48),nn.SiLU(),nn.Dropout(.3)); s.w=nn.Linear(48,3); s.g=nn.Linear(48,14); nn.init.zeros_(s.w.weight);nn.init.zeros_(s.w.bias)
    def forward(s,x,o,d): h=s.b(torch.cat([x,o,s.e(d)],1)); return o+s.w(h),s.g(h)
out=np.full((len(M),3),np.nan);t0=time.time();ll=lambda p,y:-np.log(p[np.arange(len(y)),y])
T=torch.from_numpy
for s in range(2016 if TR=='rano' else 2017,2028):
    tr=np.where((sez<s-1)&(sez>=(2013 if TR in('zamk','ranog','zamk0') else 2007))&ma)[0];va=np.where((sez==s-1)&ma)[0];te=np.where((sez==s)&ma)[0]
    mu=np.nanmean(A[tr],0);sd=np.nanstd(A[tr],0)+1e-6; B=np.clip(np.nan_to_num((A-mu)/sd),-4,4)
    P=[]
    for sd_ in range(NS):
        torch.manual_seed(sd_); n=N(B.shape[1],dv.max()+1); op=torch.optim.AdamW(n.parameters(),1e-3,weight_decay=.05); best=9;bad=0
        fw=lambda ix:torch.cat([torch.softmax(n(T(B[i]),T(o[i]),T(dv[i]))[0],1) for i in np.array_split(ix,8)]).detach().numpy()
        for ep in range(15):
            n.train(); per=np.random.RandomState(ep*9+sd_).permutation(tr)
            for i in np.array_split(per,max(len(per)//(1024 if TR[:4] in('zamk','rano') and TR!='rano' else 2048),1)):
                w=T((.9**(s-sez[i])).astype('float32')); q,g=n(T(B[i]),T(o[i]),T(dv[i])); ce=nn.functional.cross_entropy
                l=(ce(q,T(Y[i].astype('int64')),reduction='none')*w).mean()+.15*((ce(g[:,:7],T(G[i,0]),reduction='none')+ce(g[:,7:],T(G[i,1]),reduction='none'))*w).mean()
                op.zero_grad();l.backward();op.step()
            n.eval(); v=ll(fw(va),Y[va]).mean()
            if v<best-1e-6: best=v;bad=0;pb=fw(te);be=ep
            else:
                bad+=1
                if bad>=3: break
        P.append(pb)
    out[te]=np.mean(P,0); print(s,len(te),be,'siec %.5f rynek %.5f'%(ll(out[te],Y[te]).mean(),ll(pop[te],Y[te]).mean()),int(time.time()-t0),flush=True); np.save(OUT,out)
print('KONIEC')
