import pandas as pd,numpy as np,itertools,warnings; warnings.filterwarnings('ignore')
T=pd.read_pickle('KUP.pkl'); nd=T.data.nunique(); rng=np.random.default_rng(5)
def st(n,g):
    z=g.kurs*g.traf; d=pd.DataFrame(dict(d=g.data,z=z)).groupby('d').z.agg(['sum','size']); b=[]
    for _ in range(2000):
        i=rng.integers(0,len(d),len(d)); b.append(d['sum'].values[i].sum()/d['size'].values[i].sum())
    h=[z[g.data.between(a,c)].mean() for a,c in(('2026-10-20','2026-11-09'),('2026-11-10','2026-11-29'),('2026-11-30','2026-12-31'))]
    c=g[g.pz.notna()]; print(f'{n:58s} {len(g)/nd:4.1f}/dz n={len(g):4d} trafia {100*g.traf.mean():.1f}% (obiecane {100*g.t.mean():.1f}) kurs {g.kurs.mean():.2f} zwrot {z.mean():.3f} [{np.quantile(b,.05):.2f}–{np.quantile(b,.95):.2f}] okresy {h[0]:.2f}/{h[1]:.2f}/{h[2]:.2f}')
def wyb(g,by='et',n=99): return g.sort_values(by,ascending=False).drop_duplicates(['data','pm']).groupby('data').head(n)
for lo,hi in((1.7,2.0),(1.8,2.6),(2.0,2.6),(2.2,3.0),(2.6,3.5),(2.6,5)):
    for a in(1.0,1.02,1.03,1.05,1.08): st(f'{lo}-{hi} et≥{a}, 1 na mecz',wyb(T[T.kurs.between(lo,hi)&(T.et>=a)]))
    st(f'   {lo}-{hi} et≥1.02 top 8 wg zwrotu',wyb(T[T.kurs.between(lo,hi)&(T.et>=1.02)],n=8)); st(f'   {lo}-{hi} losowy typ (tło)',T[T.kurs.between(lo,hi)].sample(frac=1,random_state=1).drop_duplicates(['data','pm']))
g=wyb(T[T.kurs.between(1.8,2.6)&(T.et>=1.02)]); print('\nwg rodzaju:'); 
for f,x in g.groupby('fam'):
    if len(x)>25: st('  '+f,x)
print('wg firmy'); [st('  '+b,x) for b,x in g.groupby('buk')]; st('  bez zgody typerów (cr=0)',g[g.cr==0]); st('  ze zgodą',g[g.cr>0]); st(' odczyt ≤75 min po rynku',g[g.op<=75])
b=T[(T.rynek=='BTTS Tak')&T.kurs.between(1.9,2.6)]; st('SAMO obie strzelą TAK 1.9–2.6 (bez uczenia)',b.sort_values('kurs',ascending=False).drop_duplicates(['data','pm'])); st('  ten zakład 2.1–3',T[(T.rynek=='BTTS Tak')&T.kurs.between(2.1,3)].drop_duplicates(['data','pm']))
# KUPON
print('\nKUPON DNIA (jeden dziennie, jedna firma)')
def kup(n,lo,hi,emin,by):
    K=[]
    for d,q in T[T.et>=emin].groupby('data'):
        best=None
        for bk,h in q.groupby('buk'):
            h=h[h.kurs.between(1.5,3.5)].sort_values('et',ascending=False).drop_duplicates('pm').head(16)
            for c in itertools.combinations(range(len(h)),n):
                k=h.iloc[list(c)] if False else None
            k=h.kurs.values;p=h.t.values;tr=h.traf.values
            if len(h)<n: continue
            C=np.array(list(itertools.combinations(range(len(h)),n))); ku=k[C].prod(1); s=p[C].prod(1); ok=(ku>=lo)&(ku<hi)
            if not ok.any(): continue
            C,ku,s=C[ok],ku[ok],s[ok]; v=s if by=='szansa' else ku*s; i=int(v.argmax())
            if best is None or v[i]>best[0]: best=(v[i],d,ku[i],s[i],tr[C[i]].min(), np.mean((tr[C].min(1)*ku)[np.argsort(-v)[:30]]), tr[C].min(1)[np.argsort(-v)[:30]].mean())
        if best: K.append(best[1:])
    K=pd.DataFrame(K,columns='d ku s w z30 w30'.split()); h=K.d<'2026-11-20'
    print(f'{n} typy {lo}-{hi} et≥{emin} wg {by}: {int(K.w.sum())}/{len(K)} = {100*K.w.mean():.0f}% (obiecane {100*K.s.mean():.0f}%) kurs {K.ku.mean():.2f} zwrot {(K.w*K.ku).mean():.2f} | 30 podobnych: wchodzi {100*K.w30.mean():.1f}% zwrot {K.z30.mean():.2f} połowy {K.z30[h].mean():.2f}/{K.z30[~h].mean():.2f}')
for n,lo,hi in((2,4,6),(3,5,8),(3,6,10),(3,8,14),(4,6,10),(4,8,15),(4,10,20)):
    for em in(1.0,1.02):
        for by in('szansa','zwrot'): kup(n,lo,hi,em,by)
