import pickle,pandas as pd,numpy as np,gc
B=pickle.load(open('B3.pkl','rb'));g={k:(B['S'][k]['c']-B['PI'][q]['rano'][0]).total_seconds()/60 for k,q in B['MP'].items()};L={k:B['PI'][q]['L'] for k,q in B['MP'].items()};nz={k:B['S'][k]['h']+' - '+B['S'][k]['a'] for k in B['S']};del B;gc.collect()
R=pd.read_pickle('R3.pkl');R=R[(R.k<=15)&(R.p>.02)];R['dt']=R.id.map(g);R['L']=R.id.map(L);R['m']=R.id.map(nz);R.to_pickle('A3.pkl')
print('meczów wg różnicy minut',{f'{a}-{b}':R[(R.dt>=a)&(R.dt<b)].id.nunique() for a,b in((-6,30),(30,60),(60,120),(120,240),(240,2000))})
def rap(g,n):
    if len(g)<8: print(n,len(g));return
    m=g.z.mean();s=g.z.std()/len(g)**.5;print(f'{n:40s} {len(g):4d} weszło {g.y.mean():.1%} (obiecane {g.p.mean():.1%}) kurs {g.k.mean():.2f} zwrot {m:.3f} ± {s:.3f}')
naj=lambda g,c='p':g.sort_values(c,ascending=False).drop_duplicates('id')
for a,b in((-6,60),(60,240),(240,2000)):
    q=R[(R.dt>=a)&(R.dt<b)&(R.ev<1.4)]
    for lo,hi in((1.3,1.85),(1.85,3.2),(3.2,9),(1.3,9)):
        for e in(1.0,1.03,1.06,1.08): rap(naj(q[(q.k>=lo)&(q.k<hi)&(q.ev>=e)],'ev'),f'{a}-{b} min kurs {lo}-{hi} EV≥{e}')
