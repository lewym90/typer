# wspólna historia 2024–26 (Flashscore: strony lig + archiwum aplikacji) -> cechy dla każdego meczu
import warnings;warnings.filterwarnings('ignore')
import json,glob,gzip,re,os,pandas as pd,numpy as np,pickle,sys
from fs_kraje import KR
import swiat
def hist():
    R={}
    for f in glob.glob('fs/*.json'):
        c=os.path.basename(f)[9:-5];kr,li=c.split('_',1);li=re.sub(r'-20\d\d(-20\d\d)?$','',li)
        for t,i,h,a,g1,g2,ac,b in json.load(open(f)):
            try:
                if str(ac) in('10','11') and None not in b[:4]: g1,g2=int(b[0])+int(b[2]),int(b[1])+int(b[3])
                g1,g2=int(g1),int(g2)
            except Exception: continue
            if str(ac) in('3','10','11'): R[i]=(pd.Timestamp(t,unit='s')+pd.Timedelta(hours=1),kr,li,h,a,g1,g2)
    zle=re.compile(r'(?i)\bU\d\d|kobiet|women|młodzież|youth|junior|primavera')
    for f in glob.glob('/home/claude/typer/docs/data/archiwum/wyniki/*.gz'):
        for r in json.load(gzip.open(f))['wyniki']:
            if r.get('sp')!='pilka' or r.get('zr')!='flash' or not r.get('koniec') or zle.search(r['liga']) or r['id'] in R or r['gh'] is None: continue
            g=r.get('reg') or [r['gh'],r['ga']];kr,_,li=r['liga'].partition(':');li=re.split(r' - (?!grupa|group)',li.strip(),flags=re.I)[0].lower().replace('grupa','group').replace(' ','-')
            R[r['id']]=(pd.Timestamp(r['t']).tz_localize(None)+pd.Timedelta(hours=1),KR.get(kr,kr.lower()),li,r['h'],r['a'],g[0],g[1])
    D=pd.DataFrame.from_dict(R,orient='index',columns=['date','kraj','liga','h','a','gh','ga']).sort_values('date',kind='stable');D['id']=D.index;D=D.reset_index(drop=True);D['liga']=D.kraj+': '+D.liga;return D
if __name__=='__main__':
    D=hist();print(len(D),D.date.min(),D.date.max(),D.liga.nunique());F=pd.DataFrame(swiat.cechy(D,None),columns=swiat.CN)
    pd.concat([D,F],axis=1).to_pickle('H26.pkl');x=D.date>='2026-10-28';print('mecze od 28.10',x.sum(),'obie drużyny z historią ≥8:',(F.nmin[x]>=8).mean(),'≥20',(F.nmin[x]>=20).mean())
