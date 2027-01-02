import pickle,numpy as np,pandas as pd,re,time,math
import maski as Q
B=pickle.load(open('B.pkl','rb'));T=pickle.load(open('T.pkl','rb'));S,E,ME,F,MF=[B[k] for k in('S','E','ME','F','MF')]
h1,a1,h2,a2=Q.h1,Q.a1,Q.h2,Q.a2;st=Q.stan(h1,a1,h2,a2)
lf=np.array([math.lgamma(k+1) for k in range(6)]);LF=lf[h1]+lf[a1]+lf[h2]+lf[a2];H,A=h1+h2,a1+a2
d=lambda x,y:((x==0)&(y==0))*1.+((x==1)&(y==1))-((x==0)&(y==1))-((x==1)&(y==0))
D,D1=d(H,A),d(h1,a1)
t=T['T'];L=t[:,:4]@np.stack([h1,a1,h2,a2])-LF+t[:,4:5]*D+t[:,5:6]*D1;L-=L.max(1,keepdims=True);P=np.exp(L);P/=P.sum(1,keepdims=True);P=P.astype('float32')
kol=[];CM={}
def mask(n,o):
    k=(n,o)
    if k not in CM:
        try: m=Q.maska(n,o,st)
        except Exception: m=None
        CM[k]=m if m is None else np.asarray(m,bool)
    return CM[k]
R=[];nie={}
t0=time.time()
for j,i in enumerate(T['ids']):
    s=S[i];e=E.get(ME.get(i));f=F.get(MF.get(i))
    if e is not None:
        if 'FULL_TIME' not in str(e.get('st','STATUS_FULL_TIME')) and e.get('st') not in(None,''): 
            if f is None: continue
    if e is not None and f is not None and (e['gh'],e['ga'])!=(f['gh'],f['ga']): continue
    if e is None and (f is None or str(f.get('stan')) not in('3','FT')): continue
    gh,ga=(e['gh'],e['ga']) if e is not None else (f['gh'],f['ga']); pol=None
    if e is not None and e.get('p') is not None and sum(z>0 for _,z in e['p'])==gh and sum(z<0 for _,z in e['p'])==ga:
        x=sum(1 for m,z in e['p'] if z>0 and m<=45.99);y=sum(1 for m,z in e['p'] if z<0 and m<=45.99); pol=(x,y,gh-x,ga-y)
        # gole w doliczonym czasie 1. połowy mają u ESPN 45+ → 45; 46. minuta to druga połowa
    w=Q.stan(*[np.array([z]) for z in(pol or (gh,ga,0,0))])
    for n,o,l,k in s['r']:
        m=mask(n,o)
        if m is None: nie[n]=nie.get(n,0)+1; continue
        if not isinstance(k,(int,float)) or k<=1: continue
        if pol is None and Q.POLOWY.search(n): continue
        y=Q.maska(n,o,w)
        R.append((i,n,o,k,j,bool(np.asarray(y).ravel()[0])))
print(len(R),round(time.time()-t0),'nieobsłużone',sorted(nie.items(),key=lambda x:-x[1])[:25])
R=pd.DataFrame(R,columns=['id','n','o','k','j','y']);R['p']=0.
for (n,o),g in R.groupby(['n','o']).groups.items(): R.loc[g,'p']=P[R.j.values[g]]@CM[(n,o)].astype('float32')
R['d']=R.id.map({i:S[i]['t'] for i in T['ids']});R['ev']=R.k*R.p;R['z']=R.k*R.y
R.to_pickle('R.pkl');print(R.shape,R.id.nunique())
