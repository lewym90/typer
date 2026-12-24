import warnings;warnings.filterwarnings('ignore')
import pandas as pd,numpy as np,lightgbm as lgb,re,time,collections
t0=time.time();B='opis/espn-soccer-data/';S=pd.read_pickle('strzaly.pkl');T=S.text.str.lower();S['g']=T.str.startswith('goal!').astype(int);S['karny']=(T.str.startswith('penalty')|T.str.contains('converts the penalty')).astype(int)
kat={'bliska':'very close range|six yard box','srodek':'centre of the box','bok_pola':'(?:left|right) side of the (?:box|six yard box)','zza':'outside the box','daleko':'more than|long range','kat':'difficult angle','glowa':'header','rog':'following a corner','wolny':'free kick','stala':'set piece','kontra':'fast break','dosrodk':'with a cross','prostop':'through ball','glowka_as':'headed pass','asysta':'assisted by','slupek':'hits the','bloko':'blocked'}
X=pd.DataFrame({k:T.str.contains(v).astype('int8') for k,v in kat.items()});z=['bliska','srodek','bok_pola','zza','daleko','kat','glowa','rog','wolny','stala','kontra','dosrodk','prostop','glowka_as','asysta']
np_=S.karny==0;S['ev']=S.eventId;f=S.eventId.values%5;xg=np.zeros(len(S))
for q in range(5):
    a=np_&(f!=q);m=lgb.train(dict(objective='binary',learning_rate=.05,num_leaves=15,min_child_samples=300,verbose=-1,num_threads=2),lgb.Dataset(X[z][a],S.g[a]),200);xg[f==q]=m.predict(X[z][f==q])
xg[S.karny==1]=.78;S['xg']=xg;S['pole']=((X.bliska+X.srodek+X.bok_pola)>0).astype(int);S['cel']=(T.str.contains(r'saved|goal!')).astype(int);S['min']=(S.clockValue/60).clip(0,130);print('gole',S.g.sum(),'suma xG',xg.sum().round(),'kalibracja',S.groupby(pd.qcut(S.xg,6,duplicates='drop'),observed=True).agg(n=('g','size'),g=('g','mean'),x=('xg','mean')).round(3).values.tolist())
F=pd.read_csv(B+'base_data/fixtures.csv',low_memory=False).drop_duplicates('eventId');F=F[F.statusId.isin([28,45,47,46])].copy();F['date']=pd.to_datetime(F.date);L=pd.read_csv(B+'base_data/leagues.csv').drop_duplicates('leagueId').set_index('leagueId');F['liga']=F.leagueId.map(L.midsizeName).fillna('?')
tm=pd.read_csv(B+'base_data/teams.csv').drop_duplicates('teamId').set_index('teamId').displayName;F['h']=F.homeTeamId.map(tm);F['a']=F.awayTeamId.map(tm)
# gole z minutami (też mecze bez opisu strzałów)
Z=pd.read_pickle('zdarz.pkl').drop_duplicates(['eventId','clockValue','teamId','typeId']);G=Z[Z.typeId.isin([70,98,104,137,173,97,138])&(Z.period<=2)].copy();G['min']=(G.clockValue/60).clip(0,100);R=Z[Z.typeId==93]
hid=dict(zip(F.eventId,F.homeTeamId));gl=collections.defaultdict(list)
for e,m,t,ty in G[['eventId','min','teamId','typeId']].itertuples(index=False):
    if e in hid: gl[e].append((m,1 if t==hid[e] else -1))
F=F.sort_values('date').reset_index(drop=True);hs=F.homeTeamScore.values;as_=F.awayTeamScore.values;ok=0;sam=0
# samobóje: sprawdź, do której drużyny ESPN je przypisuje – bierzemy wariant zgodny z wynikiem
own=collections.defaultdict(list)
for e,m,t in G[G.typeId==97][['eventId','min','teamId']].itertuples(index=False): own[e].append((m,1 if t==hid.get(e) else -1))
prz={}
for e,h,a in zip(F.eventId,hs,as_):
    g=sorted(gl.get(e,[]))
    if len(g)==h+a:
        if sum(x>0 for _,x in g)==h: prz[e]=g;ok+=1;continue
        o=set(own.get(e,[]));g2=[(m,-x if (m,x) in o else x) for m,x in g]
        if sum(x>0 for _,x in g2)==h: prz[e]=g2;ok+=1;sam+=1
F['prz']=F.eventId.map(prz);print('mecze zakończone',len(F),'z pełnym przebiegiem goli',ok,'(samobóje odwrócone',sam,')')
A=S[S.period<=2].copy();A['dom']=A.teamId==A.eventId.map(hid);
def stan(e,m):
    return sum(x for t,x in prz.get(e,()) if t<m-.01)
A['st']=[stan(e,m) for e,m in zip(A.eventId,A['min'])];A['st']=np.where(A.dom,A.st,-A.st)
A['x_rem']=A.xg*(A.st==0);A['x_prow']=A.xg*(A.st>0);A['x_przeg']=A.xg*(A.st<0);A['x_p1']=A.xg*(A.period==1);A['x_kon']=A.xg*(A['min']>75);A['xop']=A.xg*(A.karny==0);A['duza']=(A.xg>.25).astype(int)
Q=A.groupby(['eventId','dom'])[['xg','xop','g','pole','cel','duza','x_rem','x_prow','x_przeg','x_p1','x_kon']].sum();Q['strz']=A.groupby(['eventId','dom']).size()
for d,n in((True,'H'),(False,'A')): q=Q.xs(d,level=1).add_prefix(n+'_');F=F.join(q,on='eventId')
mm=F[['H_xg','A_xg']].notna().any(axis=1);F.loc[mm,[c for c in F if c[:2] in('H_','A_')]]=F.loc[mm,[c for c in F if c[:2] in('H_','A_')]].fillna(0)
ts=pd.read_csv(B+'base_data/teamStats.csv',low_memory=False).drop_duplicates(['eventId','teamId'],keep='last');ts['dom']=ts.teamId==ts.eventId.map(hid);tk=['possessionPct','wonCorners','foulsCommitted','yellowCards','redCards','totalShots','shotsOnTarget','totalPasses','totalCrosses','totalLongBalls','interceptions','totalTackles','saves','offsides'];ts.loc[~(ts.totalShots>0),tk]=np.nan
for d,n in((True,'H'),(False,'A')): F=F.join(ts[ts.dom==d].set_index('eventId')[tk].add_prefix(n+'t_'),on='eventId')
F=F.drop_duplicates('eventId');F['dz']=F.date.dt.date;F=F.drop_duplicates(['dz','homeTeamId','awayTeamId'])
F=F[~F.liga.str.contains(r'(?i)\.w\.|U\d\d|friend|women|ncaa',na=False)].reset_index(drop=True);print('mecze',len(F),'ze strzałami',F.H_xg.notna().sum(),'ze statystykami',F.Ht_totalShots.notna().sum(),int(time.time()-t0));F.to_pickle('E.pkl');A.to_pickle('A_strz.pkl')
c=F[F.H_xg.notna()];print('średnio xG',c.H_xg.mean(),c.A_xg.mean(),'gole',c.homeTeamScore.mean(),c.awayTeamScore.mean());print(c.liga.value_counts().head(50).to_dict())
