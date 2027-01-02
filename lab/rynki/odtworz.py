import pickle,json,re,collections,datetime as dt,numpy as np
Z=pickle.load(open('/home/claude/an/ryn/mig.pkl','rb'));W=json.load(open('/home/claude/an/ryn/wyn.json'))
def traf(k,w):
    if str(w).startswith('remis po 90'): return {'1':False,'2':False,'X':True,'1X':True,'X2':True,'12':False}.get(k)
    try: g1,g2=[int(x) for x in re.findall(r'\d+',str(w))[:2]]
    except Exception: return None
    s=g1+g2;m=re.match(r'(Over|Under) (.+)',k)
    if m: return s>float(m[2]) if m[1]=='Over' else s<float(m[2])
    m=re.match(r'(H|A) o(.+)',k)
    if m: return (g1 if m[1]=='H' else g2)>float(m[2])
    return {'1':g1>g2,'X':g1==g2,'2':g2>g1,'1X':g1>=g2,'X2':g2>=g1,'12':g1!=g2,'BTTS Tak':g1>0 and g2>0,'BTTS Nie':g1==0 or g2==0}.get(k)
def szansa(rn,k):
    if 'M:'+k in rn: return rn['M:'+k]
    p1,p2=rn.get('M:1',rn.get('1')),rn.get('M:2',rn.get('2'))
    if p1 and p2: return {'X':1-p1-p2,'1X':1-p2,'X2':1-p1,'12':p1+p2}.get(k,rn.get(k))
    return rn.get(k)
S=collections.defaultdict(list)     # mecz → [(czas PL, {(k): [(buk,kurs)]}, rn)]
for t,mid,h,a,tt,liga,rn,ceny in Z:
    if mid not in W: continue
    S[mid].append((dt.datetime.strptime(t,'%Y-%m-%d_%H%M'),dt.datetime.strptime(tt[:16],'%Y-%m-%d %H:%M')+dt.timedelta(hours=1),rn,ceny,h,a,liga))
for v in S.values(): v.sort(key=lambda x:x[0])
def pewne(mid,prog,lo,hi,buki,od,zwr,potw=True,godz=8,maks=1.5):
    """Pierwszy moment, gdy zakład ma przewagę ≥ prog i trzyma ją przy kolejnym odczycie ≥25 min później (jak poczekalnia)."""
    cz={}
    for t,st,rn,ceny,h,a,l in S[mid]:
        if t<od or t>=st-dt.timedelta(minutes=5): continue
        if t.date()!=st.date() : continue
        K=[]
        for b in buki:
            for k,c in (ceny.get(b) or {}).items():
                p=szansa(rn,k)
                if not p or not lo<=c<hi: continue
                e=c*p
                if prog<=e<maks: K.append((p,k,c,b,e))
        akt={k for _,k,_,_,_ in K}
        cz={k:v for k,v in cz.items() if k in akt}
        K.sort(reverse=True)
        for p,k,c,b,e in K:
            if k not in cz: cz[k]=t
            if t.hour<godz and st.hour*60+st.minute>=8*60+30: continue
            if not potw or (t-cz[k]).total_seconds()>=25*60:
                y=traf(k,W[mid]); return None if y is None else dict(mid=mid,k=k,c=c,b=b,p=p,e=e,y=y,t=t,st=st,h=h,a=a,l=l,zw=c*y*(1 if b=='betclic' else zwr))
    return None
def rap(L,n,dni):
    if len(L)<5: print(f'{n:60s} {len(L)}');return
    z=np.array([x['c']*x['y'] for x in L]);zn=np.array([x['zw'] for x in L]);print(f"{n:60s} {len(L):4d} ({len(L)/dni:.1f}/dz.) weszło {np.mean([x['y'] for x in L]):.1%} (obiecane {np.mean([x['p'] for x in L]):.1%}) kurs {np.mean([x['c'] for x in L]):.2f} zwrot {z.mean():.3f} ± {z.std()/len(z)**.5:.3f} po podatku {zn.mean():.3f}")
if __name__=='__main__':
    for od,dni in((dt.datetime(2026,12,20,12),12.5),(dt.datetime(2026,12,5),28)):
        print('\nOD',od.date(),'meczów',sum(1 for v in S.values() if any(x[0]>=od for x in v)))
        for buki in(('superbet','fortuna','sts'),('betclic',)):
            for lo,hi in((1.3,1.85),(1.85,3.2),(3.2,9),(1.3,9)):
                for prog in((1.0,1.03,1.06,1.1) if buki[0]!='betclic' else(.97,1.0,1.03)):
                    L=[x for x in(pewne(m,prog,lo,hi,buki,od,.88) for m in S) if x];rap(L,f'{"+".join(buki)} {lo}-{hi} EV≥{prog}',dni)
