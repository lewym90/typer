import sys,glob,json,gzip,re,unicodedata,collections,datetime as dt,pickle,time
import numpy as np
sys.path[:0]=['/home/claude/an/ryn','/home/claude/typer/typer']
import maski as Q
from rapidfuzz import process,fuzz
ROOT='/home/claude/typer/docs/data/archiwum/'
ZB=set('fc cf sc ac afc cd fk sk club de ca if bk ud sv as ss us rc rcd sd the al el'.split())
def nr(s):
    s=unicodedata.normalize('NFKD',s.lower().replace('ł','l').replace('ø','o')).encode('ascii','ignore').decode(); w=re.sub(r'[^a-z0-9 ]',' ',s).split()
    return ' '.join(x for x in w if x not in ZB) or ' '.join(w)
zle=re.compile(r'(?i)\(K\)|\bU-?\d\d\b|\bII\b| B$|\bIII\b')
def cz(s): return dt.datetime.strptime(s[:16].replace('T',' '),'%Y-%m-%d %H:%M')
# Superbet, plik poranny
S={};t0=time.time()
for f in sorted(glob.glob(ROOT+'kursy/*_superbet_1.json.gz')):
    for m in json.load(gzip.open(f))['mecze']:
        if m.get('sp')!='pilka' or '(K)' in m['h'] or cz(m['czas'])>=cz(m['t']): continue
        if (cz(m['t'])-cz(m['czas'])).total_seconds()>30*3600: continue
        r=[]
        for n,v in m.get('r') or []:
            n=str(n)
            if ';' in n or 'awodnik' in n: continue
            nn=Q.nazwa(n,m['h'],m['a'])
            for o,l,k in v: r.append((nn,Q.nazwa(str(o),m['h'],m['a']),str(l)[:12],k))
        S[m['id']]=dict(h=m['h'],a=m['a'],t=cz(m['t']),c=cz(m['czas']),r=r,tur=m.get('tur'),kat=m.get('kat'))
print('Superbet',len(S),round(time.time()-t0))
def dopasuj(L,R,okno=1.6,prog=78):
    """L,R: listy (klucz,h,a,t). Zwraca {kluczL:kluczR}; tylko nazwy i godzina."""
    G=collections.defaultdict(list)
    for x in R: G[x[3].date()].append(x)
    o={};GL=collections.defaultdict(list)
    for x in L: GL[x[3].date()].append(x)
    for d,X in GL.items():
        Y=[y for q in(-1,0,1) for y in G.get(d+dt.timedelta(days=q),[])]
        if not Y: continue
        sc=lambda A,B:np.maximum(process.cdist(A,B,scorer=fuzz.token_set_ratio)*.95,process.cdist(A,B,scorer=fuzz.ratio))
        s=np.minimum(sc([nr(x[1]) for x in X],[nr(y[1]) for y in Y]),sc([nr(x[2]) for x in X],[nr(y[2]) for y in Y]))
        T=np.abs(np.array([[(x[3]-y[3]).total_seconds() for y in Y] for x in X]))<=okno*3600; s=s*T
        for k,x in enumerate(X):
            j=s[k].argmax()
            if s[k,j]>=prog and s[:,j].max()==s[k,j]:
                # drużyny rezerw i młodzieżowe muszą się zgadzać po obu stronach
                if bool(zle.search(x[1]))==bool(zle.search(Y[j][1])) and bool(zle.search(x[2]))==bool(zle.search(Y[j][2])): o[x[0]]=Y[j][0]
    return o
LS=[(i,m['h'],m['a'],m['t']) for i,m in S.items()]
# Pinnacle: ostatni odczyt nie późniejszy niż 3 h po poranku Superbetu (rano), do porównania też zamknięcie
PI={}
for f in sorted(glob.glob(ROOT+'pinnacle/*.json.gz')):
    tr=f[-12:-8]
    for i,m in json.load(gzip.open(f))['mecze'].items():
        if m.get('sp')!='pilka': continue
        e=PI.setdefault(i,dict(h=m['h'],a=m['a'],t=cz(m['t']),L=m.get('liga'))); e[tr]=(cz(m['czas']),m['r']) 
print('Pinnacle',len(PI),collections.Counter(k for e in PI.values() for k in e if k in('rano','zamk')))
MP=dopasuj(LS,[(i,m['h'],m['a'],m['t']) for i,m in PI.items()])
E={}
for f in sorted(glob.glob('/home/claude/an/hist/espn/2026-1*.json.gz')):
    d=json.load(gzip.open(f))
    for b in (d if isinstance(d,list) else d.values()): E[b['id']]=b
ME=dopasuj(LS,[(i,b['h'],b['a'],cz(b['d'])) for i,b in E.items()])
F={}
for f in sorted(glob.glob(ROOT+'wyniki/*')):
    for w in json.load(gzip.open(f))['wyniki']:
        if w.get('sp')=='pilka' and w.get('koniec') and w.get('gh') is not None: F[(w['zr'],w['id'])]=w
print('wyniki',len(F),str(next(iter(F.values())))[:400]); print(collections.Counter(w.get('stan') for w in F.values()).most_common(8))
MF=dopasuj(LS,[(i,w['h'],w['a'],cz(w['t'])) for i,w in F.items()])
print('dopasowane: Pinnacle',len(MP),'ESPN',len(ME),'wyniki',len(MF),'z czymkolwiek',len(set(ME)|set(MF)))
zg=[(E[ME[i]]['gh'],E[ME[i]]['ga'])==(F[MF[i]]['gh'],F[MF[i]]['ga']) for i in ME if i in MF];print('zgodność wyniku ESPN z drugim źródłem',len(zg),np.mean(zg))
pickle.dump(dict(S=S,PI=PI,MP=MP,E={k:E[k] for k in set(ME.values())},ME=ME,F={k:F[k] for k in set(MF.values())},MF=MF),open('/home/claude/an/ryn/B.pkl','wb'))
