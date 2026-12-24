import pandas as pd,numpy as np,glob,re,collections,unicodedata,difflib,warnings; warnings.filterwarnings('ignore')
L=[]
def dat(s):
    a=pd.to_datetime(s,format='%d/%m/%Y',errors='coerce'); b=pd.to_datetime(s,format='%d/%m/%y',errors='coerce'); return a.fillna(b)
for f in sorted(glob.glob('fd/*.csv')):
    try: d=pd.read_csv(f,encoding='latin1',on_bad_lines='skip',low_memory=False)
    except Exception: continue
    d.columns=[c.replace('ï»¿','').strip() for c in d.columns]
    if 'NEW_' in f: d=d.rename(columns=dict(Home='HomeTeam',Away='AwayTeam',HG='FTHG',AG='FTAG')); d['Div']=f[7:10]+'_'+d.League.astype(str)
    ren={'BbAvH':'AvgH','BbAvD':'AvgD','BbAvA':'AvgA','BbMxH':'MaxH','BbMxD':'MaxD','BbMxA':'MaxA','BbAv>2.5':'Avg>2.5','BbAv<2.5':'Avg<2.5','BbMx>2.5':'Max>2.5','BbMx<2.5':'Max<2.5','BbAHh':'AHh','BbAvAHH':'AvgAHH','BbAvAHA':'AvgAHA'}
    d=d.rename(columns={k:v for k,v in ren.items() if k in d and v not in d}); d['date']=dat(d.Date.astype(str))
    keep=['Div','date','HomeTeam','AwayTeam','FTHG','FTAG','HTHG','HTAG','Referee','HS','AS','HST','AST','HC','AC','HF','AF','HY','AY','HR','AR','HxG','AxG','AHh','AHCh']+[p+c+x for p in('B365','BW','PS','WH','Max','Avg','BFE') for c in('','C') for x in 'HDA']+[p+c+x for p in('Avg','Max','P') for c in('','C') for x in('>2.5','<2.5')]+['AvgAHH','AvgAHA']
    L.append(d.reindex(columns=keep))
M=pd.concat(L,ignore_index=True).dropna(subset=['date','HomeTeam','AwayTeam','FTHG','FTAG'])
for c in M.columns[4:]:
    if c!='Referee': M[c]=pd.to_numeric(M[c],errors='coerce').astype('float32')
M=M.drop_duplicates(['date','HomeTeam','AwayTeam']).sort_values('date',kind='stable').reset_index(drop=True)
print(M.shape,M.date.min(),M.date.max(),M.Div.nunique(),M[['AvgH','AvgCH','PSH','PSCH','HST','MaxH']].notna().sum().to_dict())
# Transfermarkt: dopasowanie nazw przez wspólne daty i wyniki
G=pd.read_csv('tm/games.csv.gz',parse_dates=['date']).dropna(subset=['home_club_goals','away_club_goals','home_club_id','away_club_id'])
kr={'E0':'GB1','D1':'L1','I1':'IT1','SP1':'ES1','F1':'FR1','N1':'NL1','B1':'BE1','P1':'PO1','T1':'TR1','G1':'GR1','SC0':'SC1','DNK_Superliga':'DK1','RUS_Premier League':'RU1'}
print(G.groupby('competition_id').size().sort_values(ascending=False).head(45).to_dict())
ix=collections.defaultdict(list)
for g in G.itertuples(): ix[(g.competition_id,g.date)].append(g)
gl=collections.Counter()
M['tmc']=M.Div.map(kr)
S=M[M.tmc.notna()&(M.date>='2012-07-01')]
for r in S.itertuples():
    for dd in(0,1,-1):
        for g in ix.get((r.tmc,r.date+pd.Timedelta(days=dd)),[]):
            if g.home_club_goals==r.FTHG and g.away_club_goals==r.FTAG: gl[(r.tmc,r.HomeTeam,int(g.home_club_id))]+=1; gl[(r.tmc,r.AwayTeam,int(g.away_club_id))]+=1
mp={}
for (c,n,i),k in gl.most_common():
    if (c,n) not in mp: mp[(c,n)]=i
gid=[-1]*len(M); gix={(g.competition_id,int(g.home_club_id),int(g.away_club_id),int(g.season)):g.game_id for g in G.itertuples()}
for r in S.itertuples():
    k=(r.tmc,mp.get((r.tmc,r.HomeTeam)),mp.get((r.tmc,r.AwayTeam)),r.date.year if r.date.month>=7 else r.date.year-1); gid[r.Index]=gix.get(k,-1)
M['gid']=gid; print('połączone ze składami',(M.gid>0).sum(),'z',len(S)); M.to_pickle('M.pkl')
