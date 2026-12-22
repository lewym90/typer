import sys; sys.path.insert(0,'/home/claude/typer/typer')
import pandas as pd,numpy as np,glob,re,unicodedata,warnings; warnings.filterwarnings('ignore')
import archiwum as AR, przewaga as PR
D=pd.read_pickle('BIG.pkl'); D['kat']=D.rynek.map(AR.kategoria); lg=lambda p:np.log(np.clip(p,.01,.99)/(1-np.clip(p,.01,.99)))
B=D[D.kat=='obie strzelą']; b=B[B.kurs.between(2.4,4)]; print(b.groupby(['rynek','buk']).apply(lambda g:pd.Series(dict(n=len(g),traf=g.traf.mean(),kurs=g.kurs.mean(),zwrot=(g.kurs*g.traf).mean(),mod=g.p.mean(),h1=(g.kurs*g.traf)[g.data<'2026-11-12'].mean(),h2=(g.kurs*g.traf)[g.data>='2026-11-12'].mean()))).query('n>60').round(3))
D=D[(D.kurs.between(1.25,5))&(D.kurs*D.p<1.5)&~D.rynek.isin(['X'])&~D.kat.isin(['handicap'])]
nn=lambda s:re.sub(r'[^a-z0-9 ]','',unicodedata.normalize('NFKD',str(s).lower()).encode('ascii','ignore').decode()).strip()
R=pd.concat([pd.read_csv(f,dtype=str) for f in sorted(glob.glob('/home/claude/typer/docs/data/archiwum/radar_typy*/*.csv.gz'))]).dropna(subset=['h','a','typ']); R=R[R.typ.isin(['1','2'])]
R['hk']=R.h.map(nn).str[:6];R['ak']=R.a.map(nn).str[:6]; c=R.drop_duplicates(['dzien','zrodlo','hk','ak','typ']).groupby(['dzien','hk','ak','typ']).size()
m=D.drop_duplicates(['data','mecz'])[['data','mecz']].copy(); m['hk']=m.mecz.str.split(' – ').str[0].map(nn).str[:6];m['ak']=m.mecz.str.split(' – ').str[1].map(nn).str[:6]
for t in('1','2'): m['c'+t]=c.reindex(pd.MultiIndex.from_arrays([m.data,m.hk,m.ak,[t]*len(m)])).fillna(0).values
D=D.merge(m[['data','mecz','c1','c2']],on=['data','mecz']); D['cr']=np.where(D.c1>D.c2,np.minimum(D.c1-D.c2,4),0)-np.where(D.c2>D.c1,np.minimum(D.c2-D.c1,4),0)
D['fam']=np.where(D.kat=='1X2',D.rynek,np.where(D.kat=='wynik + gole',D.rynek.str[0]+'&'+D.rynek.str.extract(r'& ?(\w)')[0].fillna(''),np.where(D.kat=='gole w meczu',D.rynek.str[:2],D.kat+D.rynek.str[:8])))
X=np.column_stack([lg(D.p),lg(1/D.kurs),D.cr]); D['t']=np.nan; dn=sorted(D.data.unique()); fz=D.fam.values; dz=D.data.values; y=D.traf.values
for i in range(21,len(dn),7):
    tr=dz<dn[i]; te=np.isin(dz,dn[i:i+7]); g=PR._logit(X[tr],y[tr])
    for f in np.unique(fz[te]):
        j=te&(fz==f); k=tr&(fz==f); w=PR._logit(X[k],y[k],l2=30) if k.sum()>1500 else g; D.loc[j,'t']=PR._s(w[0]+X[j]@w[1:])
T=D[D.t.notna()].copy(); T['et']=T.kurs*T.t; T.to_pickle('KUP.pkl'); nd=T.data.nunique()
print('\nPOJEDYNCZE wg wyuczonego zwrotu')
for lo,hi in((1.25,1.6),(1.6,2),(2,2.6),(2.6,3.5),(3.5,5)):
    for a,b in((0,.94),(.94,.97),(.97,1.0),(1.0,1.03),(1.03,9)):
        g=T[T.kurs.between(lo,hi)&(T.et>=a)&(T.et<b)]
        if len(g)>120: z=g.kurs*g.traf; h=g.data<'2026-11-20'; print(f'{lo}-{hi} {a}-{b} n={len(g)} trafia {100*g.traf.mean():.1f}% (obiecane {100*g.t.mean():.1f}) kurs {g.kurs.mean():.2f} zwrot {z.mean():.3f} ±{z.std()/len(z)**.5:.3f} połowy {z[h].mean():.2f}/{z[~h].mean():.2f}', g.fam.value_counts().head(3).to_dict())
rng=np.random.default_rng(1)
print('\nKUPONY: średnio po 40 najlepszych na dzień (mniej losowe) i najlepszy')
for n in(2,3,4,5):
  for lo,hi in((4,6),(6,9),(9,15)):
    for kr in('zwrot','szansa'):
        al=[];top=[]
        for d,q in T[(T.et>=.93)].groupby('data'):
            for bk,h in q.groupby('buk'):
                h=h.sort_values('et',ascending=False).drop_duplicates('mecz').head(18)
                if len(h)<n: continue
                k=h.kurs.values;p=h.t.values;tr=h.traf.values
                C=np.array([rng.choice(len(h),n,replace=False) for _ in range(3000)]); C=np.unique(np.sort(C,1),axis=0); ku=k[C].prod(1); s=p[C].prod(1); ok=(ku>=lo)&(ku<hi)
                if not ok.any(): continue
                C,ku,s=C[ok],ku[ok],s[ok]; o=np.argsort(-(ku*s if kr=='zwrot' else s))[:40]; w=tr[C[o]].min(1); al.append((d,(w*ku[o]).mean(),w.mean(),ku[o].mean(),s[o].mean())); top.append((d,bk,w[0],ku[o][0],s[o][0]))
        if len(al)<10: continue
        a=np.array([x[1:] for x in al]); tp=pd.DataFrame(top,columns='d b w k s'.split()); print(f'{n} typy, kurs {lo}-{hi}, wg {kr}: 40 najlepszych: wchodzi {100*a[:,1].mean():.1f}% (obiecane {100*a[:,3].mean():.1f}) kurs {a[:,2].mean():.2f} zwrot {a[:,0].mean():.2f} ±{a[:,0].std()/len(a)**.5:.2f} | sam najlepszy {int(tp.w.sum())}/{len(tp)} = {100*tp.w.mean():.0f}% kurs {tp.k.mean():.2f}')
