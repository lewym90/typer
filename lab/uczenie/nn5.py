import numpy as np,torch,torch.nn as nn,lightgbm as lgb,sys;sys.path.insert(0,'/home/claude/typer/typer');import nauka_przebieg as N,przebieg as P;torch.set_num_threads(2)
Z=np.load('/home/claude/an/hist/mac2.npz');X=np.hstack([Z['X']]+[Z[k] for k in Z.files if k[:2]=='g_']);t=Z['t'];nx=Z['X'][:,P.NAZWY.index('nx')];ok=nx>=5;kon=t.max();te=ok&(t>=kon-300);va=ok&(t>=kon-480)&(t<kon-300);tr=ok&(t<kon-480);C=['1','2','BTTS','O25'];Y=np.stack([Z['y_'+c] for c in C],1).astype('float32');G=np.minimum(np.stack([Z['y_gh'],Z['y_ga']],1),6).astype(int)
mu,sd=np.nanmean(X[tr],0),np.nanstd(X[tr],0)+1e-6;Q=np.clip(np.nan_to_num((X-mu)/sd),-4,4).astype('float32');T=torch.from_numpy;ll=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p));wag=.94**((kon-t)/365)
class M(nn.Module):
    def __init__(s,h,k,p): super().__init__();s.b=nn.Sequential(nn.Linear(Q.shape[1],h),nn.SiLU(),nn.Dropout(p),nn.Linear(h,k),nn.SiLU(),nn.Dropout(p*.7));s.a=nn.Linear(k,4);s.g=nn.Linear(k,14)
    def forward(s,x): h=s.b(x);return s.a(h),s.g(h)
O=[]
for s,(h,k,p,wd) in enumerate([(192,64,.45,.1),(128,48,.4,.2),(256,64,.55,.1),(96,32,.35,.3),(192,64,.5,.3),(256,96,.6,.2)]):
    torch.manual_seed(s);m=M(h,k,p);o=torch.optim.AdamW(m.parameters(),1e-3,weight_decay=wd);I=np.where(tr)[0];best=9;bad=0
    for e in range(25):
        m.train()
        for i in np.array_split(np.random.RandomState(e+s).permutation(I),len(I)//1024):
            a,g=m(T(Q[i]));w=T(wag[i].astype('float32'));l=(nn.functional.binary_cross_entropy_with_logits(a,T(Y[i]),reduction='none').sum(1)*w).mean()+.3*((nn.functional.cross_entropy(g[:,:7],T(G[i,0]),reduction='none')+nn.functional.cross_entropy(g[:,7:],T(G[i,1]),reduction='none'))*w).mean();o.zero_grad();l.backward();o.step()
        m.eval()
        with torch.no_grad(): v=ll(np.clip(torch.sigmoid(m(T(Q[va]))[0]).numpy().astype(float),1e-4,1-1e-4),Y[va]).mean()
        if v<best-1e-5: best=v;bad=0;r=torch.sigmoid(m(T(Q[te]))[0]).detach().numpy()
        else:
            bad+=1
            if bad>4: break
    O.append(r);print(s,e,round(best,5),flush=True)
sie=np.mean(O,0);ile={'1':300,'2':250,'BTTS':230,'O25':230};tv=tr|va;drz=np.stack([np.mean([lgb.train(dict(N.PAR,objective='binary',seed=s,num_threads=2),lgb.Dataset(X[tv],Z['y_'+c][tv]),ile[c]).predict(X[te]) for s in range(3)],0) for c in C],1)
z=ll(Y[tr].mean(0)[None],Y[te]);f=lambda p:{c:round(1e5*(z-ll(p,Y[te]))[:,i].mean()) for i,c in enumerate(C)};print('drzewa',f(drz));print('sieci',f(sie));mx=(drz+sie)/2;print('razem',f(mx));d=ll(drz,Y[te])-ll(mx,Y[te]);print('pewność zysku z',dict(zip(C,(d.mean(0)/d.std(0)*len(d)**.5).round(1))))
