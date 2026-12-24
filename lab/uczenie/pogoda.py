import sys,json,time,os,zipfile,io,unicodedata,collections,requests,concurrent.futures as cf;sys.path.insert(0,'/home/claude/typer/typer');import pandas as pd,numpy as np
B='opis/espn-soccer-data/base_data/';F=pd.read_csv(B+'fixtures.csv',low_memory=False).drop_duplicates('eventId');V=pd.read_csv(B+'venues.csv').drop_duplicates('venueId').set_index('venueId')
F=F[F.venueId>0];md=F.groupby('homeTeamId').venueId.agg(lambda s:s.value_counts().index[0])
n=lambda s:''.join(c for c in unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower() if c.isalnum())
g=collections.defaultdict(list)
CC={};z=zipfile.ZipFile('geo/c.zip')
KR={'England':'GB','Scotland':'GB','Wales':'GB','Northern Ireland':'GB','Spain':'ES','Italy':'IT','Germany':'DE','France':'FR','Netherlands':'NL','Portugal':'PT','Belgium':'BE','Turkey':'TR','Türkiye':'TR','Greece':'GR','Austria':'AT','Switzerland':'CH','Denmark':'DK','Sweden':'SE','Norway':'NO','Poland':'PL','Czechia':'CZ','Czech Republic':'CZ','Croatia':'HR','Serbia':'RS','Romania':'RO','Ukraine':'UA','Russia':'RU','Hungary':'HU','Bulgaria':'BG','Israel':'IL','Cyprus':'CY','Azerbaijan':'AZ','Kazakhstan':'KZ','USA':'US','United States':'US','Canada':'CA','Mexico':'MX','Brazil':'BR','Argentina':'AR','Colombia':'CO','Chile':'CL','Peru':'PE','Uruguay':'UY','Paraguay':'PY','Ecuador':'EC','Bolivia':'BO','Venezuela':'VE','Japan':'JP','China':'CN','China PR':'CN','South Korea':'KR','Korea Republic':'KR','Australia':'AU','Saudi Arabia':'SA','Qatar':'QA','United Arab Emirates':'AE','Iran':'IR','Republic of Ireland':'IE','Ireland':'IE','Costa Rica':'CR','Honduras':'HN','Guatemala':'GT','El Salvador':'SV','Panama':'PA','Jamaica':'JM','Slovakia':'SK','Slovenia':'SI','Finland':'FI','Iceland':'IS','India':'IN','South Africa':'ZA'}
for l in io.TextIOWrapper(z.open(z.namelist()[0]),'utf-8'):
    q=l.split('\t');p=int(q[14] or 0)
    for a in {q[1],q[2],*q[3].split(',')}: g[(q[8],n(a))].append((p,float(q[4]),float(q[5])))
LG=set(json.load(open('/home/claude/typer/typer/przebieg_dane/ligi.json')));akt=set(F[F.leagueId.astype(str).isin(LG)].homeTeamId)
T={}
for t,v in md.items():
    if t not in akt or v not in V.index: continue
    c=str(V.city.get(v)).split(',')[0];k=KR.get(str(V.country.get(v)));x=g.get((k,n(c)))
    if x: T[str(t)]=max(x)[1:]
json.dump(T,open('geo/druzyny.json','w'));P=sorted({(round(a*2)/2,round(b*2)/2) for a,b in T.values()});print('drużyn',len(akt),'z miastem',len(T),'punktów pogody',len(P),flush=True)
os.makedirs('geo/p',exist_ok=True)
def get(p):
    f=f'geo/p/{p[0]}_{p[1]}.json'
    if os.path.exists(f): return
    for i in range(3):
        try:
            r=requests.get('https://power.larc.nasa.gov/api/temporal/daily/point',params=dict(parameters='PRECTOTCORR,WS10M_MAX,T2M,RH2M',community='RE',longitude=p[1],latitude=p[0],start='20130101',end='20261220',format='JSON'),timeout=120)
            if r.status_code==200: json.dump({k:[round(x,1) for x in v.values()] for k,v in r.json()['properties']['parameter'].items()},open(f,'w'));return
            time.sleep(10 if r.status_code==429 else 3)
        except Exception: time.sleep(5)
t0=time.time()
with cf.ThreadPoolExecutor(3) as ex:
    for i,_ in enumerate(ex.map(get,P)):
        if i%50==0: print(i,int(time.time()-t0),flush=True)
print('KONIEC',len(os.listdir('geo/p')))
