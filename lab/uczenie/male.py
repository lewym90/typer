import warnings;warnings.filterwarnings('ignore')
import pandas as pd,numpy as np,collections
import sys;sys.path.insert(0,'/home/claude/typer/typer');import przewaga as PR
F=pd.read_pickle('/home/claude/an/FIN.pkl');B=pd.read_pickle('/home/claude/an/BIG.pkl');print(len(B),B.rynek.unique()[:40],B.data.min())
lg=lambda p:np.log(np.clip(p,.01,.99)/(1-np.clip(p,.01,.99)))
R=['BTTS Tak','Over 2.5','H o0.5','A o0.5','1','2']
U=B[B.rynek.isin(R)].groupby(['data','pm','rynek']).agg(p=('p','mean'),y=('traf','max'),liga=('liga','first')).reset_index()
W=U.pivot_table(index=['data','pm','liga'],columns='rynek',values=['p','y'],aggfunc='first').sort_index();print(len(W))
H=collections.defaultdict(lambda:[0.,0.]);out={}
for d,G in W.groupby(level=0):
    for (dd,pm,l),r in G.iterrows():
        h,a=pm.split('|')[:2];e={}
        for k,(ks,n0) in dict(team=(None,6),liga=(None,25)).items(): pass
        for m in R:
            e[m]=tuple(H[x][0]/(H[x][1]+n0) for x,n0 in(((h,m),6),((a,m),6),((l,m),25)))
        out[(d,pm)]=e
    for (dd,pm,l),r in G.iterrows():
        h,a=pm.split('|')[:2]
        for m in R:
            p,y=r.get(('p',m)),r.get(('y',m))
            if p==p and y==y and p is not None:
                for x in((h,m),(a,m),(l,m)): H[x][0]+=y-p;H[x][1]+=1
D=F[F.rynek.isin(R)].sort_values('kurs',ascending=False).drop_duplicates(['data','pm','rynek']).copy()
E=np.array([out.get((a,b),{}).get(r,(0,0,0)) for a,b,r in zip(D.data,D.pm,D.rynek)]);D[['eh','ea','el']]=E
if 1:
    opp={'H o0.5':'A o0.5','A o0.5':'H o0.5'}
dn=sorted(D.data.unique());m0=dn[len(dn)//2];print('dni',len(dn),'podział',m0)
for r in R:
    x=D[D.rynek==r];tr=x.data<m0;te=~tr
    X0=np.column_stack([lg(x.t)]);X1=np.column_stack([lg(x.t),x.eh+x.ea,x.el])
    y=x.traf.values.astype(float);w=PR._logit(X1[tr],y[tr],l2=5)
    q=PR._s(w[0]+X1@w[1:]);L=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p)).mean()
    k=te.values;s=(x.eh+x.ea).values;hi=k&(s>np.quantile(s[k],.75));lo=k&(s<np.quantile(s[k],.25))
    print(f'{r:9s} n={k.sum()} obecna {L(x.t.values[k],y[k]):.5f} z historią {L(q[k],y[k]):.5f} wagi {np.round(w,2)} | drużyny częściej niż kursy: {y[hi].mean():.3f} vs {x.t.values[hi].mean():.3f}; rzadziej: {y[lo].mean():.3f} vs {x.t.values[lo].mean():.3f}')
    D.loc[x.index[k],'q']=q[k]
T=D[D.q.notna()&D.kurs.between(1.8,2.6)]
for c in('t','q'):
    for th in(1,1.02,1.04):
        z=T[T[c]*T.kurs>=th].copy();z['e']=z[c]*z.kurs;z=z.sort_values('e',ascending=False).drop_duplicates(['data','pm']).groupby('data').head(8);v=z.kurs*z.traf;print(c,th,len(z),'traf %.3f kurs %.2f zwrot %.3f±%.3f'%(z.traf.mean(),z.kurs.mean(),v.mean(),v.std()/len(v)**.5))
