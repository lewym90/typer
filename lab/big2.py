import sys,os; sys.path.insert(0,'/home/claude/typer/typer')
import pandas as pd,numpy as np,gzip,json,glob,re,warnings; warnings.filterwarnings('ignore')
from math import factorial
from multiprocessing import Pool
import kursy_pl as K, przewaga as PR, archiwum as AR
from core import MASKI,MAXG
A='/home/claude/typer/docs/data/archiwum/'; G=np.arange(MAXG+1); fac=np.array([factorial(int(i)) for i in G],float)
def mac(l1,l2,r=-.06):
    M=np.outer(np.exp(-l1)*l1**G/fac,np.exp(-l2)*l2**G/fac); M[0,0]*=1-l1*l2*r;M[0,1]*=1+l1*r;M[1,0]*=1+l2*r;M[1,1]*=1-r; return M/M.sum()
D_=G[:,None]-G[None,:]; S_=G[:,None]+G[None,:]
par=[];MM=[]
for t in np.arange(1.3,5.01,.05):
    for s in np.arange(-3.2,3.21,.05):
        a,b=(t+s)/2,(t-s)/2
        if min(a,b)>=.1: par.append((a,b)); MM.append(mac(a,b))
MM=np.array(MM); F=MM.reshape(len(MM),-1)
lin={x:F@((S_>x).ravel()*1.)/(1-F@((S_==x).ravel()*1.)) for x in np.arange(1.5,4.51,.5)}
P1,PX,P2=[F@(m.ravel()*1.) for m in(D_>0,D_==0,D_<0)]
KL=[k for k in MASKI]; Q=np.array([MASKI[k].ravel()*1. for k in KL]); PK=F@Q.T; KI={k:i for i,k in enumerate(KL)}
def L(p):
    try: return json.load(gzip.open(p))
    except Exception: return {}
def sil(r):
    ml=r.get('ml|0') or {}
    if not all(ml.get(x) for x in('home','draw','away')): return None
    q=[1/ml[x] for x in('home','draw','away')]; lo,hi=1.,1.6
    for _ in range(30):
        k=(lo+hi)/2
        if sum(v**k for v in q)>1: lo=k
        else: hi=k
    p=[v**k for v in q]; u=sum(p); p=[v/u for v in p]
    e=(P1-p[0])**2+(P2-p[2])**2+.5*(PX-p[1])**2; n=0
    for x,f in lin.items():
        v=r.get(f'tot|0|{x}') or r.get(f'tot|0|{x:g}')
        if v and v.get('over') and v.get('under'): e=e+.7*(f-(1/v['over'])/(1/v['over']+1/v['under']))**2; n+=1
    if not n: return None
    return int(np.argmin(e)),p
def dz(d):
    W=pd.read_csv(A+f'rozliczone/{d}.csv.gz',usecols=['buk','mecz','wynik']).dropna().drop_duplicates(['buk','mecz']); wyn={(b,m):w for b,m,w in W.itertuples(index=False)}
    pr=[m for m in (L(A+f'pinnacle/{d}_rano.json.gz').get('mecze') or {}).values() if m['sp']=='pilka']; ix={}
    for m in pr: ix.setdefault(m['t'][:13],[]).append(m)
    pz={(m['h'],m['a'],m['t']):m for m in (L(A+f'pinnacle/{d}_zamk.json.gz').get('mecze') or {}).values() if m['sp']=='pilka'}; out=[]; cs={}
    for buk,pl in(('superbet','superbet_1'),('fortuna','rano')):
        J=L(A+f'kursy/{d}_{pl}.json.gz')
        for m in J.get('mecze') or []:
            if m.get('sp')!='pilka' or re.search(PR.NIE_TE,m['h']+' '+m['a']): continue
            n=f"{m['h']} – {m['a']}"; w=wyn.get((buk,n))
            if not w: continue
            try: k=m['k'] if isinstance(m.get('k'),dict) else AR.sb_klucze(m['r'],m['h'],m['a'])
            except Exception: continue
            t=pd.Timestamp(m['t']); naj=None
            for dh in(-1,0,1):
                for q in ix.get((t+pd.Timedelta(hours=dh)).strftime('%Y-%m-%d %H'),[]):
                    if abs((pd.Timestamp(q['t'])-t).total_seconds())>1800: continue
                    s=K.podobne_w(m['h'],q['h'])
                    if s<.55: continue
                    s+=K.podobne_w(m['a'],q['a'])
                    if s>=1.8 and(naj is None or s>naj[0]): naj=(s,q)
            if not naj: continue
            q=naj[1]; tb=pd.Timestamp(str(m.get('czas') or J.get('czas'))[:16]); tp=pd.Timestamp(str(q.get('czas'))[:16]); op=(tb-tp).total_seconds()/60
            if not(-15<=op<=250) or (t-tb).total_seconds()<300: continue
            id_=(q['h'],q['a'],q['t'])
            if id_ not in cs: cs[id_]=(sil(q['r']),sil(pz[id_]['r']) if id_ in pz else None)
            s0,sz=cs[id_]
            if not s0: continue
            gh,ga=[min(int(x),MAXG) for x in re.findall(r'\d+',w)[:2]]
            for r,c in k.items():
                if r in KI and isinstance(c,(int,float)) and 1.2<=c<=15:
                    p=s0[1][{'1':0,'X':1,'2':2}[r]] if r in('1','X','2') else PK[s0[0],KI[r]]
                    out.append((d,buk,n,q['h']+'|'+q['a'],q.get('liga'),r,c,p,PK[sz[0],KI[r]] if sz else np.nan,s0[1][0],s0[1][2],int(MASKI[r][gh,ga]),op))
    return out
if __name__=='__main__':
    dni=sorted(f[-17:-7] for f in glob.glob(A+'rozliczone/*.csv.gz'))
    with Pool(2) as p: R=[x for o in p.imap(dz,dni) for x in o]
    D=pd.DataFrame(R,columns='data buk mecz pm liga rynek kurs p pz p1 p2 traf op'.split()); D.to_pickle('BIG2.pkl'); raise SystemExit
    D['kat']=D.rynek.map(AR.kategoria); D['e']=D.kurs*D.p; print(len(D),D.data.nunique(),D.pm.nunique())
    for (kt),g in D.groupby('kat'):
        for lo,hi in((1.6,2.6),(2.6,5),(5,10)):
            for a,b in((0,.9),(.9,.96),(.96,1.0),(1.0,1.05),(1.05,1.15),(1.15,1.5)):
                x=g[g.kurs.between(lo,hi)&(g.e>=a)&(g.e<b)]
                if len(x)<150: continue
                z=np.where(x.traf==1,x.kurs,0); h=x.data<'2026-11-12'; c=x[x.pz.notna()]
                print(f'{kt:16s} {lo}-{hi} e {a}-{b}: n={len(x):6d} trafia {100*x.traf.mean():4.1f}% (model {100*x.p.mean():4.1f}) kurs {x.kurs.mean():.2f} zwrot {z.mean():.3f} ±{z.std()/len(z)**.5:.3f} połowy {z[h].mean():.2f}/{z[~h].mean():.2f} zamkn. {(c.kurs*c.pz).mean():.3f}')
