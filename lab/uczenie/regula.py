import pandas as pd,numpy as np
A=pd.read_pickle('A26.pkl');sg=lambda x:1/(1+np.exp(-x));lg=lambda p:np.log(p/(1-p));A['tn']=sg(lg(A.t)+.6*A.s);bt=(A.rynek=='BTTS Tak')&(A.nm>=6)
rng=np.random.default_rng(1)
def gra(nm,p,ma,lo=1.8,hi=2.6,th=1.02,ile=8,od='0',do='9'):
    z=A[ma].assign(e=lambda x:x.kurs*x[p]);z=z[z.kurs.between(lo,hi)&(z.e>=th)&(z.kurs*z.p<1.5)&(z.data>=od)&(z.data<do)].sort_values('e',ascending=False).drop_duplicates('k').groupby('data').head(ile);v=z.kurs*z.traf
    o=[f'{nm:26s} ≥{th} n={len(z)} traf {z.traf.mean():.3f} kurs {z.kurs.mean():.2f} zwrot {v.mean():.3f}±{v.std()/max(len(v),1)**.5:.3f}']
    for m in(2,3):
        c=z.groupby('data').head(m).groupby('data').agg(n=('traf','size'),h=('traf','min'),o=('kurs','prod'));c=c[c.n==m];o.append(f'k{m} {c.h.sum()}/{len(c)} @{c.o.mean():.1f} zw {(c.h*c.o).mean():.2f}')
    print(' | '.join(o));return z
al=pd.Series(True,A.index)
for th in(.98,1.0,1.02,1.04):
    gra('obecna','t',al,th=th);gra('obecna, bez sprzecznych','t',~(bt&(A.s<-.03)),th=th);gra('nowa','tn',al,th=th);gra('nowa, bez sprzecznych','tn',~(bt&(A.s<0)),th=th);gra('nowa, tylko potwierdzone','tn',~(A.rynek=='BTTS Tak')|(bt&(A.s>.04)),th=th)
print('po okresach');
for od,do in(('2026-10-20','2026-11-15'),('2026-11-15','2026-12-03'),('2026-12-03','2026-12-30')): print(od);gra('obecna','t',al,od=od,do=do);gra('nowa, bez sprzecznych','tn',~(bt&(A.s<0)),od=od,do=do);gra('nowa, tylko potwierdzone','tn',~(A.rynek=='BTTS Tak')|(bt&(A.s>.04)),od=od,do=do)
b=A[bt&A.kurs.between(1.8,2.6)&(A.kurs*A.t>=.98)&(A.kurs*A.p<1.5)].sort_values('kurs',ascending=False).drop_duplicates('k');q=b.s.values;h=b.traf.values
for a,c in((-9,-.03),(-.03,.05),(.05,9)): z=b[(q>a)&(q<=c)];print('obie strzelą, historia',a,c,len(z),'traf %.3f ob %.3f kurs %.2f zwrot %.3f'%(z.traf.mean(),z.t.mean(),z.kurs.mean(),(z.kurs*z.traf).mean()))
u,d=q>.05,q<-.03;D=h[u].mean()-h[d].mean();r=[(lambda p:h[p][u].mean()-h[p][d].mean())(rng.permutation(len(h))) for _ in range(5000)];print('różnica',D,'szansa przypadku',np.mean(np.array(r)>=D))
