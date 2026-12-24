import warnings;warnings.filterwarnings('ignore')
import pandas as pd,numpy as np,pickle,collections,sys
s=open('test26.py').read().split("# rynek 1X2 z archiwum")[0];exec(s)
B=pd.read_pickle('/home/claude/an/BIG.pkl');W=B[B.rynek.isin(['1','X','2'])].groupby(['data','pm','rynek']).p.mean().unstack();W['X']=W['X'].fillna(1-W['1']-W['2']);W=W.div(W.sum(axis=1),axis=0)
A0=pd.read_pickle('/home/claude/an/FIN.pkl');A0['k']=list(zip(A0.data,A0.pm));A0['i']=[mm.get(x,-1) for x in A0.k];A0=A0.join(W.rename(columns={'1':'q1','X':'qX','2':'q2'}),on=['data','pm'])
U=A0[(A0.i>=0)&A0.q1.notna()&A0.q2.notna()].drop_duplicates('k');M_=pickle.load(open('btts_mod.pkl','rb'))
X=H.iloc[U.i.values].reset_index(drop=True);X['pH'],X['pX'],X['pA']=[np.log(U[c].values) for c in('q1','qX','q2')]
X['sbt']=X.H_bt+X.A_bt;X['sbr']=X.H_bres+X.A_bres;X['x1']=X.H_gs+X.A_ga;X['x2']=X.A_gs+X.H_ga;X['m']=np.minimum(X.lh,X.la);X['sf']=X.H_fts+X.A_cs;X['sf2']=X.A_fts+X.H_cs
r={n:m.predict(X[c],raw_score=True) for n,c,m in M_['gbm']};Z=np.clip(np.nan_to_num((X[M_['kol']].values.astype('float32')-M_['mu'])/M_['sd']),-4,4)
sl=lambda x:x/(1+np.exp(-x));nnp=[]
for S in M_['siec']: h=sl(Z@S['0.weight'].T+S['0.bias']);h=sl(h@S['3.weight'].T+S['3.bias']);nnp.append((h@S['6.weight'].T+S['6.bias'])[:,0])
sig=np.mean([r['g12'],r['g5'],r['g31'],r['los'],np.mean(nnp,0)],0)-r['baza'];sig=np.where(X.nmin>=6,sig,0);SG=dict(zip(U.k,sig));NM=dict(zip(U.k,X.nmin))
A0['sg']=A0.k.map(SG).fillna(0);A0['nm']=A0.k.map(NM).fillna(0);A0['s']=np.where(A0.rynek=='BTTS Tak',A0.sg,np.where(A0.rynek=='BTTS Nie',-A0.sg,0));A0['liga2']=A0.liga
E=A0[(A0.rynek=='BTTS Tak')&(A0.nm>=6)].sort_values('kurs',ascending=False).drop_duplicates('k');y=E.traf.values.astype(float);t=lg(E.t.values);L=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p))
print('meczów BTTS z historią',len(E),'z',A0[A0.rynek=='BTTS Tak'].k.nunique());print('zysk przy sile',{c:round((L(sg(t+c*E.s.values),y)-L(E.t.values,y)).mean()*1e5) for c in(.25,.5,.75,1)})
g=E.t*(1-E.t);print('z=%.2f'%(((y-E.t)*E.s).sum()/np.sqrt((g*E.s**2).sum())));q=pd.qcut(E.s,6);print(E.groupby(q,observed=True).agg(n=('traf','size'),bylo=('traf','mean'),obecna=('t','mean'),sygnal=('s','mean')).round(3).to_string())
for a,b in((6,12),(12,20),(20,999)):
    e=E[(E.nm>=a)&(E.nm<b)];g=e.t*(1-e.t);print('historia',a,b,len(e),'z=%.2f siła %.2f'%(((e.traf-e.t)*e.s).sum()/np.sqrt((g*e.s**2).sum()),((e.traf-e.t)*e.s).sum()/(g*e.s**2).sum()))
# siła dobierana krocząco: co dzień tylko z wcześniejszych dni, ściągana do 0.5
dn=sorted(A0.data.unique());sil={}
for D_ in dn:
    e=E[E.data<D_];g=e.t*(1-e.t);n0=40;sil[D_]=float(np.clip((((e.traf-e.t)*e.s).sum()+.5*n0)/((g*e.s**2).sum()+n0),0,1.2))
print('siła krocząca',[round(sil[x],2) for x in dn[::8]])
A0['tn']=sg(lg(A0.t.values)+A0.data.map(sil).values*A0.s.values);A0.to_pickle('A26.pkl')
def gra(nm,p,lo,hi,th,ile=8,od='0',do='9'):
    z=A0.assign(e=A0.kurs*A0[p]);z=z[z.kurs.between(lo,hi)&(z.e>=th)&(z.kurs*z.p<1.5)&(z.data>=od)&(z.data<do)].sort_values('e',ascending=False).drop_duplicates('k').groupby('data').head(ile);v=z.kurs*z.traf
    o=[f'{nm:8s}{lo}-{hi} ≥{th} top{ile} n={len(z)} traf {z.traf.mean():.3f} ob {z[p].mean():.3f} kurs {z.kurs.mean():.2f} zwrot {v.mean():.3f}±{v.std()/max(len(v),1)**.5:.3f}']
    for m in(2,3):
        c=z.groupby('data').head(m).groupby('data').agg(n=('traf','size'),h=('traf','min'),o=('kurs','prod'));c=c[c.n==m];o.append(f'k{m} {c.h.sum()}/{len(c)} @{c.o.mean():.1f} zw {(c.h*c.o).mean():.2f}')
    print(' | '.join(o))
for lo,hi in((1.8,2.6),(1.5,1.9),(2.2,3.5)):
    for th,ile in((1.02,3),(1.02,8),(1.05,8),(1.08,8)):
        for n_,p in(('obecna','t'),('nowa','tn')): gra(n_,p,lo,hi,th,ile)
for od,do in(('2026-10-20','2026-11-15'),('2026-11-15','2026-12-03'),('2026-12-03','2026-12-30')):
    for n_,p in(('obecna','t'),('nowa','tn')): print(od,end=' ');gra(n_,p,1.8,2.6,1.02,8,od,do)
