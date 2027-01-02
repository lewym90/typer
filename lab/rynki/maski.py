import re,numpy as np
K=6
h1,a1,h2,a2=np.meshgrid(*[np.arange(K)]*4,indexing='ij')
h1,a1,h2,a2=[x.ravel() for x in(h1,a1,h2,a2)]
def stan(h1,a1,h2,a2):
    """Funkcje rozliczania na dowolnych tablicach (siatka albo prawdziwe wyniki)."""
    return dict(h1=h1,a1=a1,h2=h2,a2=a2,h=h1+h2,a=a1+a2,g=h1+h2+a1+a2,g1=h1+a1,g2=h2+a2)
def w1x2(o,x,y):
    o=o.strip().lower().strip('{}')
    return {'h':x>y,'1':x>y,'a':x<y,'2':x<y,'x':x==y,'remis':x==y,'1x':x>=y,'x2':x<=y,'12':x!=y}.get(o)
def ou(o,g):
    m=re.fullmatch(r'(poniżej|powyżej)\s*(\d+\.5)',o.strip().lower())
    return None if not m else (g<float(m[2]) if m[1]=='poniżej' else g>float(m[2]))
def zak(o,g):
    m=re.fullmatch(r'(\d+)-(\d+)',o.strip()); 
    if m: return (g>=int(m[1]))&(g<=int(m[2]))
    m=re.fullmatch(r'(\d+)\+',o.strip()); 
    if m: return g>=int(m[1])
    m=re.fullmatch(r'(\d+)',o.strip()); return g==int(m[1]) if m else None
def tn(o,v): o=o.strip().lower(); return v if o=='tak' else ~v if o=='nie' else None
def i(a,b): return None if a is None or b is None else a&b
def lub(a,b): return None if a is None or b is None else a|b
def maska(n,o,s):
    """n – rynek (H/A zamiast nazw drużyn), o – wybór, s – stan(...)"""
    h1,a1,h2,a2,h,a,g,g1,g2=[s[k] for k in('h1','a1','h2','a2','h','a','g','g1','g2')]
    n=re.sub(r'\s+',' ',n.strip()); N=n.lower().replace('1.połowa','1. połowa').replace('2.połowa','2. połowa'); bt=(h>0)&(a>0); W=lambda x:w1x2(x,h,a)
    P=[p.strip() for p in re.split(r'\s+&\s+|\s+i\s+',o)]; L=[p.strip() for p in re.split(r'\s+lub\s+',o)]
    def polowa(N):
        if N.startswith('1. połowa - '): return N[12:],h1,a1
        if N.startswith('2. połowa - '): return N[12:],h2,a2
        return N,h,a
    M,x,y=polowa(N)
    if M in('mecz','1x2','podwójna szansa'): return w1x2(o,x,y)
    if M=='liczba goli': return ou(o,x+y)
    if M=='obie drużyny strzelą': return tn(o,(x>0)&(y>0))
    if M=='dokładny wynik':
        m=re.fullmatch(r'(\d+):(\d+)',o); return None if not m else (x==int(m[1]))&(y==int(m[2]))
    if M in('przedział goli','dokładna liczba goli'): return zak(o,x+y)
    for t,z in(('{h}',x),('{a}',y)):
        if M in(f'{t} - liczba goli',f'liczba goli - {t}'): return ou(o,z)
        if M==f'{t} strzeli gola': return tn(o,z>0)
        if M in(f'{t} - dokładna liczba goli',f'dokładna liczba goli - {t}',f'{t} - przedział goli'): return zak(o,z)
    if N=='nieparzysta/parzysta liczba goli': return {'nieparzysta':g%2==1,'parzysta':g%2==0}.get(o.lower())
    if N=='mecz & obie drużyny strzelą' or N=='podwójna szansa & obie drużyny strzelą': return i(W(P[0]),tn(P[1],bt)) if len(P)==2 else None
    if N=='obie drużyny strzelą gola & powyżej 2.5 gola': return tn(o,bt&(g>2))
    if N=='obie drużyny strzelą gola & powyżej 3.5 gola': return tn(o,bt&(g>3))
    if N=='obie drużyny strzelą gola lub powyżej 2.5 gola': return tn(o,bt|(g>2))
    if N=='obie drużyny strzelą gola lub powyżej 3.5 gola': return tn(o,bt|(g>3))
    if N=='obie drużyny strzelą powyżej 1.5 gola': return tn(o,(h>1)&(a>1))
    if re.fullmatch(r'(mecz|podwójna szansa) & liczba goli( \([\d.]+\))?',N): return i(W(P[0]),ou(P[1],g)) if len(P)==2 else None
    if re.fullmatch(r'mecz lub liczba goli( \([\d.]+\))?',N): return lub(W(L[0]),ou(L[1],g)) if len(L)==2 else None
    if re.fullmatch(r'mecz lub 1. połowa liczba goli( \([\d.]+\))?',N): return lub(W(L[0]),ou(L[1],g1)) if len(L)==2 else None
    m=re.fullmatch(r'mecz & \{(h|a)\} liczba goli( \([\d.]+\))?',N)
    if m: return i(W(P[0]),ou(P[1],h if m[1]=='h' else a)) if len(P)==2 else None
    if N in('mecz & przedział goli','podwójna szansa & przedział goli'): return i(W(P[0]),zak(P[1],g)) if len(P)==2 else None
    if N=='mecz & gol w każdej połowie': return i(W(P[0]),tn(P[1],(g1>0)&(g2>0))) if len(P)==2 else None
    if N=='liczba goli & obie drużyny strzelą': return i(ou(P[0],g),tn(P[1],bt)) if len(P)==2 else None
    if N=='1. połowa/mecz':
        q=o.split('/'); return i(w1x2(q[0],h1,a1),w1x2(q[1],h,a)) if len(q)==2 else None
    if N=='1. połowa/mecz - podwójna szansa' and len(L)==2:
        q=[z.split('/') for z in L]; return lub(*[i(w1x2(z[0],h1,a1),w1x2(z[1],h,a)) for z in q]) if all(len(z)==2 for z in q) else None
    if re.fullmatch(r'1. połowa/mecz & liczba goli( \([\d.]+\))?',N) and len(P)==2:
        q=P[0].split('/'); return i(i(w1x2(q[0],h1,a1),w1x2(q[1],h,a)),ou(P[1],g)) if len(q)==2 else None
    if N=='1. połowa lub mecz': return lub(w1x2(L[0],h1,a1),w1x2(L[1],h,a)) if len(L)==2 else None
    if N=='handicap' or N=='1. połowa - handicap':
        m=re.fullmatch(r'\{([HA])\} \(([+-]?\d+\.5)\)',o); 
        if not m: return None
        x_,y_=(h1,a1) if N.startswith('1.') else (h,a); r=x_-y_ if m[1]=='H' else y_-x_; return r+float(m[2])>0
    if N=='handicap 1x2':
        m=re.fullmatch(r'(\{H\}|\{A\}|Remis) \((\d+):(\d+)\)',o)
        if not m: return None
        r=h+int(m[2])-a-int(m[3]); return r>0 if m[1]=='{H}' else r<0 if m[1]=='{A}' else r==0
    if N=='wynik dowolnej połowy meczu':
        q=o.strip().lower(); return {'{h}':(h1>a1)|(h2>a2),'{a}':(h1<a1)|(h2<a2),'remis':(h1==a1)|(h2==a2)}.get(q)
    for t,u,v,X,Y in(('{h}',h1,h2,h1>a1,h2>a2),('{a}',a1,a2,h1<a1,h2<a2)):
        if N==f'{t} zdobędzie gola w obu połowach': return tn(o,(u>0)&(v>0))
        if N==f'{t} wygra obie połowy': return tn(o,X&Y)
        if N==f'{t} - przedział goli w każdej połowie':
            q=re.fullmatch(r'(\d+)-(\d+)',o); return None if not q else (u>=int(q[1]))&(u<=int(q[2]))&(v>=int(q[1]))&(v<=int(q[2]))
        wy=(h>a) if t=='{h}' else (h<a)
        if N==f'{t} wygra lub obie drużyny strzelą gola': return tn(o,wy|bt)
        if N==f'{t} wygra lub którakolwiek drużyna zachowa czyste konto': return tn(o,wy|~bt)
        m=re.fullmatch(re.escape(t)+r' wygra lub (poniżej|powyżej) x goli w meczu',N)
        if m:
            q=re.fullmatch(r'(\d+\.5) - (Tak|Nie)',o); return None if not q else tn(q[2],wy|((g<float(q[1])) if m[1]=='poniżej' else (g>float(q[1]))))
        if N==f'{t} - 1. połowa liczba goli & 2. połowa liczba goli': return i(ou(P[0],u),ou(P[1],v)) if len(P)==2 else None
        if N==f'{t} - 1. połowa liczba goli & liczba goli w meczu': return i(ou(P[0],u),ou(P[1],u+v)) if len(P)==2 else None
    if N=='przedział goli w każdej połowie':
        q=re.fullmatch(r'(\d+)-(\d+)',o); return None if not q else (g1>=int(q[1]))&(g1<=int(q[2]))&(g2>=int(q[1]))&(g2<=int(q[2]))
    if N=='1. połowa - liczba goli & liczba goli w meczu': return i(ou(P[0],g1),ou(P[1],g)) if len(P)==2 else None
    if N=='1. połowa liczba goli & 2. połowa liczba goli': return i(ou(P[0],g1),ou(P[1],g2)) if len(P)==2 else None
    if N=='1. połowa liczba goli lub 2. połowa liczba goli': return lub(ou(L[0],g1),ou(L[1],g2)) if len(L)==2 else None
    if N=='połowa z większą liczbą goli': return {'1.połowa':g1>g2,'remis':g1==g2,'2.połowa':g1<g2}.get(o.lower().replace(' ',''))
    if N=='gol w obu połowach': return tn(o,(g1>0)&(g2>0))
    if N=='remis w obu połowach': return tn(o,(h1==a1)&(h2==a2))
    if N=='obie drużyny strzelą w przynajmniej jednej połowie meczu': return tn(o,((h1>0)&(a1>0))|((h2>0)&(a2>0)))
    if N=='obie drużyny strzelą gola - 1. połowa/2. połowa':
        q=o.split('/'); return i(tn(q[0],(h1>0)&(a1>0)),tn(q[1],(h2>0)&(a2>0))) if len(q)==2 else None
    return None
def nazwa(n,H,A):
    for t,z in sorted(((H,'{H}'),(A,'{A}')),key=lambda x:-len(x[0])): n=n.replace(t,z)
    return n
POLOWY=re.compile(r'(?i)połow')
