import sys; sys.path.insert(0,'/home/claude/typer/typer')
import pandas as pd,numpy as np,gzip,json,glob,re,warnings; warnings.filterwarnings('ignore')
import kursy_pl as K, przewaga as PR, mecze_dnia as M
A='/home/claude/typer/docs/data/archiwum/'
def L(p):
    try: return json.load(gzip.open(p)).get('mecze') or []
    except Exception: return []
P=pd.concat([pd.read_csv(f,usecols=['data','buk','mecz','start','rynek','wynik','trafiony']) for f in sorted(glob.glob(A+'rozliczone/*.csv.gz'))]); P=P[P.rynek=='1'].dropna(subset=['wynik'])
wyn={(d,b,m):w for d,b,m,w in zip(P.data,P.buk,P.mecz,P.wynik)}
rows=[]
for d in sorted(P.data.unique()):
    pr=L(A+f'pinnacle/{d}_rano.json.gz'); pr=[m for m in (pr.values() if isinstance(pr,dict) else pr) if m['sp']=='pilka']
    pz=L(A+f'pinnacle/{d}_zamk.json.gz'); pz={(m['h'],m['a'],m['t']):m for m in (pz.values() if isinstance(pz,dict) else pz) if m['sp']=='pilka'}
    ix={}
    for m in pr: ix.setdefault(m['t'][:13],[]).append(m)
    for buk,pl in (('superbet','superbet_1'),('superbet','superbet_2'),('fortuna','rano'),('fortuna','przed'),('fortuna','popoludnie'),('fortuna','pilka1130'),('fortuna','pilka1330')):
        try: J=json.load(gzip.open(A+f'kursy/{d}_{pl}.json.gz'))
        except Exception: continue
        for m in J['mecze']:
            if m.get('sp')!='pilka' or re.search(PR.NIE_TE,m['h']+' '+m['a']): continue
            n=f"{m['h']} – {m['a']}"; w=wyn.get((d,buk,n))
            if not w: continue
            k=m['k'] if isinstance(m.get('k'),dict) else M._sb_r(m.get('r'))
            if not all((k or {}).get(x) for x in('1','X','2')): continue
            t=pd.Timestamp(m['t']); naj=None
            for dh in(-1,0,1):
                for q in ix.get((t+pd.Timedelta(hours=dh)).strftime('%Y-%m-%d %H'),[]):
                    if abs((pd.Timestamp(q['t'])-t).total_seconds())>1800: continue
                    s=K.podobne_w(m['h'],q['h'])
                    if s<.55: continue
                    s+=K.podobne_w(m['a'],q['a'])
                    if s>=1.8 and (naj is None or s>naj[0]): naj=(s,q)
            if not naj: continue
            q=naj[1]; ml=M._bez_marzy({x:(q['r'].get('ml|0') or {}).get(x) for x in('home','draw','away')})
            if not ml: continue
            z=pz.get((q['h'],q['a'],q['t'])); mz=M._bez_marzy({x:(z['r'].get('ml|0') or {}).get(x) for x in('home','draw','away')}) if z else None
            g=[int(x) for x in re.findall(r'\d+',str(w))[:2]]
            for r,s in(('1','home'),('2','away')):
                rows.append((d,buk,pl,n,q.get('liga'),r,k[r],k['X'],k['2' if r=='1' else '1'],k.get('1X' if r=='1' else 'X2'),ml[s],ml['draw'],mz and mz[s],m.get('czas') or J.get('czas'),q.get('czas'),m['t'],int(g[0]>g[1] if r=='1' else g[1]>g[0])))
D=pd.DataFrame(rows,columns='data buk plik mecz liga rynek kurs kX kopp kdc pp ppX pz t_buk t_pin start traf'.split())
for c in('t_buk','t_pin','start'): D[c]=pd.to_datetime(D[c].astype(str).str[:16],errors='coerce')
D['op']=(D.t_buk-D.t_pin).dt.total_seconds()/60; D['do']=(D.start-D.t_buk).dt.total_seconds()/60
D.to_pickle('PRAW.pkl'); print(len(D),D.groupby('plik').op.describe()[['count','25%','50%','75%']])
D=D[D.do>5]; D['ev']=D.kurs*D.pp
def rep(n,g):
    if len(g)<15: return print(n,'n',len(g))
    z=np.where(g.traf==1,g.kurs,0); o=(g.data>='2026-11-15').values; c=g[g.pz.notna()]
    print(f'{n:44s} n={len(g):5d} trafia {100*g.traf.mean():.1f}% (rynek {100*g.pp.mean():.0f}%) kurs {g.kurs.mean():.2f} zysk {100*(z.mean()-1):+.0f}% ±{100*z.std()/len(z)**.5:.0f} połowy {100*(z[~o].mean()-1):+.0f}/{100*(z[o].mean()-1):+.0f} | kurs×rynek przy starcie {(c.kurs*c.pz).mean():.3f}')
for nm,g in(('odczyt PO rynku (uczciwie, 0–60 min)',D[D.op.between(-10,60)]),('odczyt 60–240 min po',D[D.op.between(60,240)]),('odczyt 4–12 h po',D[D.op.between(240,720)]),('odczyt PRZED rynkiem (stary kurs)',D[D.op<-60])):
    print('\n##',nm,len(g),g.plik.value_counts().to_dict())
    for lo,hi in((1.6,2.6),(2.6,8)):
        for t in(0,.97,1.0,1.03,1.05,1.08,1.1,1.15): rep(f'{lo}-{hi} kurs×rynek ≥{t}',g[g.kurs.between(lo,hi)&(g.ev>=t)&(g.ev<1.5)])
