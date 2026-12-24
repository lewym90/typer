import warnings;warnings.filterwarnings('ignore')
import os;os.chdir('/home/claude/an/hist')
exec(open('dni.py').read().split("for zak in")[0])
import re,difflib,unicodedata
F=pd.read_pickle('/home/claude/an/FIN.pkl');print(F.shape,list(F.columns),F.data.min(),F.data.max());print(F.sample(4,random_state=1).to_string()[:1500])
F=F[F.rynek.isin(['1','2','Over 2.5','Under 2.5'])].copy()
def n(s): s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower();s=re.sub(r"[^a-z ]",' ',s);return ' '.join(w for w in s.split() if w not in('fc','cf','sc','ac','afc','calcio','cd','ud','sv','as','us','rc','club','de'))
sg=lambda x:1/(1+np.exp(-x));lg=lambda p:np.log(p/(1-p));zw=np.load('zes_wyb.npy');mod=gm(nn,zw)
K=np.where((sez==2027)&(M.date>='2026-10-01')&np.isfinite(mod).all(1))[0];dd=collections.defaultdict(list) if 'collections' in globals() else __import__('collections').defaultdict(list)
for i in K: dd[str(M.date[i].date())].append((i,n(M.HomeTeam[i]),n(M.AwayTeam[i])))
mm={}
sim=lambda a,b:max(difflib.SequenceMatcher(None,a,b).ratio(),max([difflib.SequenceMatcher(None,x,y).ratio()*.95 for x in a.split() for y in b.split() if min(len(x),len(y))>3] or [0]))
for d,m in F[['data','mecz']].drop_duplicates().itertuples(index=False):
    t=re.split(r'\s+[-–—]\s+|\s+vs\.?\s+',str(m))
    if len(t)<2: continue
    h,a=n(t[0]),n(t[1]);r=max(((min(sim(h,x),sim(a,y)),i) for i,x,y in dd.get(str(d)[:10],[])),default=(0,-1))
    if r[0]>.72: mm[(d,m)]=r[1]
print('meczów w ligach modelu:',len(mm),'z',F[['data','mecz']].drop_duplicates().shape[0])
F['i']=[mm.get(x,-1) for x in zip(F.data,F.mecz)];F=F[F.i>=0];j=F.rynek.map({'1':0,'2':2,'Over 2.5':3,'Under 2.5':4}).values
A=np.c_[mod,pN[:,3:]];Q=np.c_[pop,po];d_=lg(A[F.i.values,j])-lg(Q[F.i.values,j]);F['zgod']=(H[F.i.values,j]==F.traf.astype(bool));print('zgodność wyników',F.zgod.mean())
F['pm']=sg(lg(F.p.values)+np.nan_to_num(d_));F['dl']=d_
F=F[F.zgod]
for nm,c in(('obecna t','t'),('sam Pinnacle','p'),('Pinnacle+model','pm')):
    F['ev']=F[c]*F.kurs
    for lo,hi in((1.8,2.6),(1.8,3.5)):
        for th in(.97,1.0,1.02):
            x=F[F.kurs.between(lo,hi)&(F.ev>=th)].sort_values('ev',ascending=False).drop_duplicates(['data','mecz']);z=x.kurs*x.traf
            print(f'{nm:15s}{lo}-{hi} >{th}: {len(x)} traf {x.traf.mean():.3f} obiec {x[c].mean():.3f} kurs {x.kurs.mean():.2f} zwrot {z.mean():.3f}±{z.std()/max(len(z),1)**.5:.3f}')
x=F[F.kurs.between(1.6,4)].drop_duplicates(['data','mecz','rynek']);
for a,b_ in((-9,-.05),(-.05,0),(0,.05),(.05,9)):
    y_=x[(x.dl>a)&(x.dl<=b_)];print('model względem kursów',a,b_,len(y_),'traf %.3f kursy %.3f'%(y_.traf.mean(),y_.p.mean()))
print('=== skąd biorą się trafienia obecnej metody')
G=pd.read_pickle('/home/claude/an/FIN.pkl');G['znana']=[(a,b_) in mm for a,b_ in zip(G.data,G.mecz)]
T_=G[G.kurs.between(1.8,2.6)&(G.et>=1.02)].sort_values('et',ascending=False).drop_duplicates(['data','pm'])
T8=T_.groupby('data').head(8)
def w(n_,x): z=x.kurs*x.traf; print(f'{n_:28s}{len(x):5d} traf {x.traf.mean():.3f} obiec {x.t.mean():.3f} kurs {x.kurs.mean():.2f} zwrot {z.mean():.3f}±{z.std()/max(len(z),1)**.5:.3f}')
for t_,q_ in(('wszystkie',T_),('8 dziennie',T8)):
    w(t_,q_);w(' ligi modelu',q_[q_.znana]);w(' pozostałe',q_[~q_.znana])
    for b_ in sorted(q_.buk.unique()): w('  '+b_,q_[q_.buk==b_])
    for r_ in q_.fam.value_counts().index[:8]: w('  '+r_,q_[q_.fam==r_])
for a,b_ in(('2026-10-28','2026-11-20'),('2026-11-21','2026-12-07'),('2026-12-08','2026-12-31')): w(a,T_[T_.data.astype(str).between(a,b_)])
