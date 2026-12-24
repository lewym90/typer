import warnings;warnings.filterwarnings('ignore')
exec(open('dni.py').read().split("for zak in")[0])
pX=np.load('pX.npy');zw=np.load('zes_wyb.npy')
B=np.c_[gm(nn,zw,sh),(pN[:,3:]*2+po)/3]; ok&=sez>=2018
lg=lambda p:np.log(p/(1-p));sg=lambda x:1/(1+np.exp(-x))
C=sg((lg(B)+lg(pX))/2); S=np.where(np.isfinite(C),pS,np.nan)
rs=np.random.RandomState(0)
def sprawdz(p,o,lo,hi,t,n):
    ev=p*o;k=(o>=lo)&(o<=hi)&(ev>=t)&np.isfinite(ev)&ok[:,None];k[:,1]=False;i,j=np.where(k)
    D=pd.DataFrame(dict(d=day[i],i=i,ev=ev[i,j],o=o[i,j],h=H[i,j],p=p[i,j],q=pS[i,j],s=sez[i])).sort_values('ev',ascending=False).drop_duplicates('i').groupby('d').head(6).sort_values(['d','ev'],ascending=[1,0])
    w=[f'{n:7s}>{t}: ']
    for a,z in((2018,2022),(2023,2027)):
        x=D[D.s.between(a,z)]; r=x.h*x.o; bl=r.std()/len(r)**.5 if len(r)>1 else 0
        dn=x.groupby('d');u=ok&(sez>=a)&(sez<=z);w.append(f'{len(x)} typów ({len(x)/len(np.unique(day[u])):.1f}/dzień) traf {x.h.mean():.3f} obiec {x.p.mean():.3f} kurs {x.o.mean():.2f} zwrot {r.mean():.3f}±{bl:.3f}')
        for m in(2,3):
            c=dn.head(m).groupby('d').agg(n=('h','size'),h=('h','min'),o=('o','prod'),p=('p','prod'));c=c[c.n==m];w.append(f'k{m} {len(c)}: {c.h.mean():.3f} (ob {c.p.mean():.3f}) @{c.o.mean():.1f} zw {(c.h*c.o).mean():.2f}')
    print(' | '.join(w))
for zak in((1.8,2.6),(2.0,3.5)):
    print(zak)
    for t in(1.0,1.02,1.04,1.06,1.08):
        sprawdz(S,mx,*zak,t,'obecna');sprawdz(C,mx,*zak,t,'nowa')
