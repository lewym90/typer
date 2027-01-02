# Siatka wyniku (połowa 1 × połowa 2) dopasowana do cen Pinnacle bez marży
import pickle,numpy as np,torch,time,sys
import maski as Q
torch.set_num_threads(2)
if 1: B=pickle.load(open('B.pkl','rb'));PI=B['PI'];MP=B['MP']
def bez(*k):
    """usunięcie marży metodą potęgową"""
    q=np.array([1/x for x in k]);lo,hi=.5,3.
    if q.sum()<=1.0005: return q/q.sum()
    for _ in range(40):
        m=(lo+hi)/2
        if (q**m).sum()>1: lo=m
        else: hi=m
    q=q**lo; return q/q.sum()
S=Q.stan(Q.h1,Q.a1,Q.h2,Q.a2)
NC=[('ml|0','home'),('ml|0','draw'),('ml|0','away')]+[(f'tot|0|{l}','over') for l in(.5,1.5,2.5,3.5,4.5)]+[('ml|1','home'),('ml|1','draw'),('ml|1','away')]+[(f'tot|1|{l}','over') for l in(.5,1.5,2.5)]+[(f'tt|0|{s}|{l}','over') for s in('home','away') for l in(.5,1.5,2.5)]+[(f'tt|1|{s}|{l}','over') for s in('home','away') for l in(.5,1.5)]+[(f'spr|0|{l}','home') for l in(-2.5,-1.5,-.5,.5,1.5,2.5)]
def mk(c):
    a,o=c;t=a.split('|')
    h,aa,g=(S['h'],S['a'],S['g']) if t[1]=='0' else (S['h1'],S['a1'],S['g1'])
    if t[0]=='ml': return {'home':h>aa,'draw':h==aa,'away':h<aa}[o]
    if t[0]=='tot': return g>float(t[2])
    if t[0]=='tt': return (h if t[2]=='home' else aa)>float(t[3])
    return h-aa+float(t[2])>0
MM=np.array([mk(c) for c in NC],'float32')
def cele(r):
    v=np.full(len(NC),np.nan)
    for j,(a,o) in enumerate(NC):
        q=r.get(a)
        if not q: continue
        try:
            if a.startswith('ml'): v[j]=bez(q['home'],q['draw'],q['away'])[('home','draw','away').index(o)]
            elif a.startswith('spr'): v[j]=bez(q['home'],q['away'])[0]
            else: v[j]=bez(q['over'],q['under'])[0]
        except Exception: pass
    return v
ids=[i for i in MP if 'rano' in PI[MP[i]]];V=np.array([cele(PI[MP[i]]['rano'][1]) for i in ids]);ok=np.isfinite(V[:,0])&np.isfinite(V[:,3:8]).any(1);ids=[i for i,o in zip(ids,ok) if o];V=V[ok]
print('do dopasowania',len(ids),'z połową',np.isfinite(V[:,8]).mean())
h1,a1,h2,a2=[torch.tensor(x,dtype=torch.float32) for x in(Q.h1,Q.a1,Q.h2,Q.a2)];lf=torch.lgamma(torch.arange(6.)+1);LF=sum(lf[x.long()] for x in(h1,a1,h2,a2))
H,A=h1+h2,a1+a2;dc=torch.stack([(H==0)&(A==0),(H==1)&(A==1),(H==0)&(A==1),(H==1)&(A==0)]).float(); dcs=torch.tensor([1.,1.,-1.,-1.])@dc
dc1=torch.tensor([1.,1.,-1.,-1.])@torch.stack([(h1==0)&(a1==0),(h1==1)&(a1==1),(h1==0)&(a1==1),(h1==1)&(a1==0)]).float()
def siatka(t):
    l=torch.exp(t[:,:4]); lp=t[:,:1]*h1+t[:,1:2]*a1+t[:,2:3]*h2+t[:,3:4]*a2-l.sum(1,keepdim=True)-LF+t[:,4:5]*dcs+t[:,5:6]*dc1
    return torch.softmax(lp,1)
M=torch.tensor(MM);T=torch.tensor(V,dtype=torch.float32);ma=torch.isfinite(T);T0=torch.where(ma,T,torch.tensor(.5)).clamp(.005,.995)
wag=torch.ones(len(NC));wag[:3]=3;wag[3:8]=2
out=[];err=[]
lg=lambda p:torch.log(p/(1-p))
for s in range(0,len(ids),3000):
    t=torch.tensor([-.55,-.75,-.35,-.55,.06,.03]).repeat(len(T0[s:s+3000]),1).requires_grad_(True);o=torch.optim.Adam([t],.06)
    for e in range(260):
        if e==180:
            for g in o.param_groups: g['lr']=.015
        P=siatka(t);p=(P@M.T).clamp(1e-4,1-1e-4);d=(lg(p)-lg(T0[s:s+3000]))*ma[s:s+3000];L=(d**2*wag).sum()+((t[:,2]-t[:,0]-.2)**2+(t[:,3]-t[:,1]-.2)**2).sum()*.15+((t[:,4]-.06)**2+(t[:,5]-.03)**2).sum()*2
        o.zero_grad();L.backward();o.step()
    out.append(t.detach().numpy());err.append(((p.detach()-T0[s:s+3000])*ma[s:s+3000]).abs().numpy())
T_=np.concatenate(out);E_=np.concatenate(err);print('średni błąd dopasowania (pkt proc.) wg celu');cnt=np.isfinite(V).sum(0)
print({f'{a}:{o}':round(100*E_[:,j].sum()/max(1,cnt[j]),2) for j,(a,o) in enumerate(NC)})
pickle.dump(dict(ids=ids,T=T_,V=V),open('T.pkl','wb'));print('średnie gole',np.exp(T_[:,:4]).mean(0))
