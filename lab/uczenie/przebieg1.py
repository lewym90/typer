# 1) z relacji ESPN: strzały z miejscem na boisku -> ocena jakości okazji (xG) -> przebieg meczu minuta po minucie
import warnings;warnings.filterwarnings('ignore')
import pandas as pd,numpy as np,glob,lightgbm as lgb,re,time
t0=time.time();B='opis/espn-soccer-data/'
K=['seasonType','eventId','playOrder','playId','typeId','text','period','clockValue','teamId','scoringPlay','fieldpositionX','fieldPositionY','fieldPosition2X','fieldPosition2Y']
L=[]
for f in glob.glob(B+'plays_data/*.csv'):
    try: d=pd.read_csv(f,usecols=lambda c:c in K+['fieldPositionX','shootout','goalPositionY'],low_memory=False)
    except Exception as e: print(f,e);continue
    if 'fieldPositionX' in d: d=d.rename(columns={'fieldPositionX':'fieldpositionX'})
    L.append(d)
P=pd.concat(L,ignore_index=True);P=P.drop_duplicates(['eventId','playId']);print('zdarzeń',len(P),'meczów',P.eventId.nunique(),int(time.time()-t0))
k=pd.read_csv(B+'base_data/keyEventDescription.csv').set_index('keyEventTypeId').keyEventName;v=P.typeId.value_counts();print({f'{i}:{k.get(i)}':int(n) for i,n in v.head(45).items()})
P['typ']=P.typeId.map(k);tx=P.text.fillna('')
P['strzal']=tx.str.contains(r'^(?:Attempt|Goal!|Own Goal|Penalty (?:saved|missed)|.*hits the (?:bar|left post|right post|post))',regex=True)&~tx.str.startswith('Own Goal');P['gol']=P.scoringPlay.fillna(0).astype(int);P['sam']=tx.str.startswith('Own Goal')
S=P[P.strzal&(P.shootout.fillna(0)!=1)].copy();T=S.text.str.lower();print('strzałów',len(S),'goli',S.gol.sum())
print(S[['fieldpositionX','fieldPositionY','fieldPosition2X','fieldPosition2Y']].describe().round(1).to_string());print(S.text.sample(6,random_state=2).tolist())
S.to_pickle('strzaly.pkl');P[P.typ.fillna('').str.contains('Red|Goal|Penalty|Yellow')|P.sam|(P.gol==1)][['eventId','typeId','typ','period','clockValue','teamId','gol','sam','text']].to_pickle('zdarz.pkl')
F=pd.read_csv(B+'base_data/fixtures.csv',low_memory=False);print(len(F),F.date.min(),F.date.max());print(F.date.str[:4].value_counts().to_dict(),F.statusId.value_counts().head(5).to_dict())
ts=pd.read_csv(B+'base_data/teamStats.csv',low_memory=False);print('statystyki meczów',ts[ts.totalShots>0].eventId.nunique())
