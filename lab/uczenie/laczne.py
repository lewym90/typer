import pandas as pd,numpy as np
lg=lambda p:np.log(p/(1-p));sg=lambda x:1/(1+np.exp(-x));ll=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p))
A=pd.read_pickle('/home/claude/an/hist/A26.pkl');U=pd.read_pickle('/home/claude/an/hist/pinU.pkl');U=U[U.rynek=='BTTS Tak'].set_index(['data','pm']);A['mod']=[U.m.get(k,np.nan) if k in U.index else np.nan for k in zip(A.data,A.pm)]
B=A[A.rynek=='BTTS Tak'].copy();B['c']=(lg(B['mod'])-lg(B.p));B['h']=np.where(B.nm>=6,B.sg,np.nan)
E=B.sort_values('kurs',ascending=False).drop_duplicates('k');x=E[E.c.notna()&E.h.notna()];y=x.traf.values.astype(float);t=lg(x.t.values)
print('mecze z obiema wiedzami',len(x),'korelacja sygnałów',np.corrcoef(x.c,x.h)[0,1])
for a,b in((0,0),(0,.6),(.25,0),(.4,0),(.25,.3),(.4,.4)): d=ll(sg(t),y)-ll(sg(t+a*x.c.values+b*x.h.values),y);print('przebieg',a,'historia',b,'zysk %.0f z=%.1f'%(1e5*d.mean(),d.mean()/d.std()*len(d)**.5 if a+b else 0))
c,h=x.c.values,x.h.values
for n,m in(('obie wiedze za',(c>.05)&(h>.04)),('tylko przebieg za',(c>.05)&(h<=.04)),('tylko historia za',(c<=.05)&(h>.04)),('żadna',(c<=.05)&(h<=.04))): z=x[m];q=z[(z.kurs*z.t>=.96)&z.kurs.between(1.7,2.6)];print(f'{n:20s} {len(z)} weszło {z.traf.mean():.3f}, kursy {z.t.mean():.3f} | grywalne {len(q)}: {q.traf.mean():.3f} kurs {q.kurs.mean():.2f} zwrot {(q.kurs*q.traf).mean():.3f}±{(q.kurs*q.traf).std()/max(len(q),1)**.5:.3f}')
for a,b in(('0','2026-11-20'),('2026-11-20','9')): z=x[(c>.05)&(h>.04)&(x.data>=a)&(x.data<b)];print(a,len(z),z.traf.mean(),z.t.mean())
