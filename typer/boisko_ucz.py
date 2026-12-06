"""Wersja 109 – uczenie modeli analizy boiska (typer/boisko.py) na football-data.co.uk.

Użycie: python typer/boisko_ucz.py [katalog]  – pobiera 19 lig × sezony od 2015/16 do katalogu (domyślnie /tmp/fd),
liczy cechy wyłącznie z meczów rozegranych wcześniej (forma 5, u siebie/na wyjeździe, tabela, 5 ostatnich H2H, mecze w sezonie),
testuje (uczenie do 2021/22, test od 2022/23) i zapisuje model_boisko.txt (1/X/2) oraz model_boisko_gole.txt (powyżej 2,5),
tylko gdy trafność typów ≥60% w teście nie spadła poniżej 69%.
"""
import os, sys, subprocess, datetime as _dt
import pandas as pd, numpy as np, glob, collections

LIGI = 'E0 E1 E2 E3 SP1 SP2 I1 I2 D1 D2 F1 F2 N1 P1 B1 T1 G1 SC0 SC1'.split()


def pobierz(KAT):
    os.makedirs(KAT, exist_ok=True)
    rok = _dt.date.today().year
    for r in range(2015, rok + 1):
        s = f'{r % 100:02d}{(r + 1) % 100:02d}'
        for l in LIGI:
            f = os.path.join(KAT, f'{l}_{s}.csv')
            if os.path.exists(f) and r < rok - 1: continue
            subprocess.run(['curl', '-sfL', '-o', f, f'https://www.football-data.co.uk/mmz4281/{s}/{l}.csv'])


def cechy_hist(KAT):
    R=[]
    for f in sorted(glob.glob(os.path.join(KAT, '*_*.csv'))):
        try: d=pd.read_csv(f,encoding='latin1',on_bad_lines='skip')
        except Exception: continue
        if 'FTHG' not in d: continue
        d=d.dropna(subset=['HomeTeam','AwayTeam','FTHG','FTAG'])
        d['lig']=f.split('/')[-1].split('_')[0]; d['sez']=f.split('_')[-1][:4]
        d['dt']=pd.to_datetime(d.Date,dayfirst=True,errors='coerce')
        ps=[c for c in ('PSCH','PSH','AvgH') if c in d]; 
        for s in 'HDA':
            c=next((c for c in (f'PSC{s}',f'PS{s}',f'Avg{s}',f'B365{s}') if c in d),None); d['k'+s]=d[c] if c else np.nan
        R.append(d[['lig','sez','dt','HomeTeam','AwayTeam','FTHG','FTAG','kH','kD','kA']])
    D=pd.concat(R).dropna(subset=['dt']).sort_values('dt').reset_index(drop=True)
    D.columns=['lig','sez','dt','h','a','gh','ga','kH','kD','kA']
    hist=collections.defaultdict(list)   # team -> list of (dt, gf, ga, dom, rywal)
    h2h=collections.defaultdict(list)
    tab=collections.defaultdict(lambda: [0,0,0,0])  # (lig,sez,team)->[pkt, mecze, gf, ga]
    rows=[]
    def pk(gf,ga): return 3 if gf>ga else (1 if gf==ga else 0)
    for r in D.itertuples():
        H,A=hist[r.h],hist[r.a]; x={}
        for nm,L in (('h',H),('a',A)):
            l5=L[-5:]; x[nm+'_n']=len(l5)
            x[nm+'_pkt5']=np.mean([pk(g,s) for _,g,s,_,_ in l5]) if l5 else np.nan
            x[nm+'_gf5']=np.mean([g for _,g,s,_,_ in l5]) if l5 else np.nan
            x[nm+'_ga5']=np.mean([s for _,g,s,_,_ in l5]) if l5 else np.nan
            x[nm+'_odp']=(r.dt-L[-1][0]).days if L else np.nan
            dm=[m for m in L[-5:] if m[3]==(nm=='h')]
            x[nm+'_pkt_dom']=np.mean([pk(g,s) for _,g,s,_,_ in dm]) if dm else np.nan
            t=tab[(r.lig,r.sez,r.h if nm=='h' else r.a)]
            x[nm+'_ppg']=t[0]/t[1] if t[1] else np.nan; x[nm+'_gd']=(t[2]-t[3])/t[1] if t[1] else np.nan; x[nm+'_m']=t[1]
        k=tuple(sorted((r.h,r.a))); hh=h2h[k][-5:]
        x['h2h_n']=len(hh)
        x['h2h_w']=sum(1 for w,g1,g2 in hh if (w==r.h and g1>g2) or (w!=r.h and g2>g1))
        x['h2h_l']=sum(1 for w,g1,g2 in hh if (w==r.h and g1<g2) or (w!=r.h and g2<g1))
        x['h2h_d']=sum(1 for w,g1,g2 in hh if g1==g2)
        x['h2h_g']=np.mean([g1+g2 for w,g1,g2 in hh]) if hh else np.nan
        x.update(lig=r.lig,sez=r.sez,dt=r.dt,h=r.h,a=r.a,gh=r.gh,ga=r.ga,kH=r.kH,kD=r.kD,kA=r.kA)
        rows.append(x)
        hist[r.h].append((r.dt,r.gh,r.ga,True,r.a)); hist[r.a].append((r.dt,r.ga,r.gh,False,r.h)); h2h[k].append((r.h,r.gh,r.ga))
        for t_,gf,ga in ((r.h,r.gh,r.ga),(r.a,r.ga,r.gh)):
            T=tab[(r.lig,r.sez,t_)]; T[0]+=pk(gf,ga); T[1]+=1; T[2]+=gf; T[3]+=ga
    X=pd.DataFrame(rows); X['wyn']=np.select([X.gh>X.ga,X.gh==X.ga],[0,1],2); X['o25']=((X.gh+X.ga)>2).astype(int)


    return X


def ucz(KAT='/tmp/fd'):
    import lightgbm as lgb
    sys.path.insert(0, os.path.dirname(__file__)); import boisko as B
    pobierz(KAT); X = cechy_hist(KAT); X = X[(X.h_n >= 4) & (X.a_n >= 4)].copy()
    P = dict(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=200, verbose=-1)
    tr, te = X[X.sez < '2223'], X[X.sez >= '2223']
    p = lgb.LGBMClassifier(objective='multiclass', **P).fit(tr[B.CECHY], tr.wyn).predict_proba(te[B.CECHY])
    s = p.max(1) >= 0.6; traf = float((p.argmax(1)[s] == te.wyn.values[s]).mean())
    print(f'meczów {len(X)}, test ≥60%: {s.sum()} typów, weszło {traf:.1%}')
    if traf < 0.69: print('gorzej niż dotąd – nie zapisuję'); return False
    lgb.LGBMClassifier(objective='multiclass', **P).fit(X[B.CECHY], X.wyn).booster_.save_model(B.PLIK)
    lgb.LGBMClassifier(**P).fit(X[B.CECHY], X.o25).booster_.save_model(B.PLIK_GOLE)
    print('zapisano modele'); return True


if __name__ == '__main__':
    ucz(sys.argv[1] if len(sys.argv) > 1 else '/tmp/fd')
