# Kurs Superbetu i cena Pinnacle z TEJ SAMEJ chwili (Pinnacle najwyżej 60 min wcześniej, nigdy później niż 5 min)
import glob,json,gzip,pickle,datetime as dt,collections,bisect,sys
import numpy as np
src=open('zbuduj.py').read();pre=src[:src.index("# Superbet, plik poranny")];exec(pre)
exec(src[src.index("def dopasuj("):src.index("LS=[(i")])
V=[]
for f in glob.glob('pinw/*.gz'):
    try: d=json.load(gzip.open(f));V.append((cz(d['czas'].replace(' UTC','')),f))
    except Exception: pass
V.sort();VT=[v[0] for v in V];print('odczytów Pinnacle',len(V),VT[0],VT[-1])
S={};E={};ME={};F={};MF={}
import gc
for tag,bp in(('r','B.pkl'),('w','B2.pkl')):
    gc.disable();B=pickle.load(open(bp,'rb'));gc.enable();B.pop('PI')
    for i,m in B['S'].items():
        if i not in B['ME'] and i not in B['MF']: continue
        k=tag+i;j=bisect.bisect_right(VT,m['c']+dt.timedelta(minutes=5))-1
        if j<0 or m['c']-VT[j]>dt.timedelta(minutes=60): continue
        S[k]=dict(m,v=j)
        if i in B['ME']: ME[k]=B['ME'][i]
        if i in B['MF']: MF[k]=B['MF'][i]
    E.update(B['E']);F.update(B['F']);del B;gc.collect()
print('mecze z odczytem w tej samej godzinie',len(S),collections.Counter(k[0] for k in S),'wersji',len({m['v'] for m in S.values()}))
MP={};PI={};G=collections.defaultdict(list)
for k,m in S.items(): G[m['v']].append(k)
for v,ks in G.items():
    d=json.load(gzip.open(V[v][1]))['mecze'];P={i:x for i,x in d.items() if x.get('sp')=='pilka'}
    o=dopasuj([(k,S[k]['h'],S[k]['a'],S[k]['t']) for k in ks],[(i,x['h'],x['a'],cz(x['t'])) for i,x in P.items()])
    for k,i in o.items():
        q=f'{v}|{i}';MP[k]=q;x=P[i];PI[q]=dict(h=x['h'],a=x['a'],t=cz(x['t']),L=x.get('liga'),rano=(cz(x['czas']),x['r']))
S={k:S[k] for k in MP};print('dopasowane',len(MP));g=np.array([(S[k]['c']-PI[MP[k]]['rano'][0]).total_seconds()/60 for k in MP]);print('minut różnicy',np.percentile(g,[0,10,50,90,100]))
pickle.dump(dict(S=S,PI=PI,MP=MP,E=E,ME=ME,F=F,MF=MF),open('B3.pkl','wb'))
