# cechy ze składów: kto gra, kogo brakuje, ile wart, jak zmęczony, od kiedy trener – wszystko tylko z przeszłości
import pandas as pd,numpy as np,collections,bisect,warnings; warnings.filterwarnings('ignore')
G=pd.read_csv('tm/games.csv.gz',parse_dates=['date'],usecols=['game_id','date','home_club_id','away_club_id','home_club_manager_name','away_club_manager_name','home_club_formation','away_club_formation','competition_type','home_club_goals','away_club_goals','stadium']).dropna(subset=['home_club_id','away_club_id']).sort_values(['date','game_id'])
A=pd.read_csv('tm/appearances.csv.gz',usecols=['game_id','player_id','player_club_id','goals','assists','minutes_played','red_cards'])
U=pd.read_csv('tm/game_lineups.csv.gz',usecols=['game_id','player_id','club_id','type','position'])
V=pd.read_csv('tm/player_valuations.csv.gz',usecols=['player_id','date','market_value_in_eur'],parse_dates=['date']).sort_values('date')
B=pd.read_csv('tm/players.csv.gz',usecols=['player_id','date_of_birth','position'],parse_dates=['date_of_birth']); poz=dict(zip(B.player_id,B.position)); ur=dict(zip(B.player_id,B.date_of_birth))
val={p:(g.date.values.astype('datetime64[D]').astype(int),g.market_value_in_eur.values.astype(float)) for p,g in V.groupby('player_id')}
def w(p,d):
    x=val.get(p)
    if x is None: return np.nan
    i=bisect.bisect_right(x[0],d)-1; return x[1][i] if i>=0 else np.nan
ap={k:g[['player_id','goals','assists','minutes_played','red_cards']].values for k,g in A.groupby(['game_id','player_club_id'])}
A=None
st={};su={}
for (g,c,t),x in U.groupby(['game_id','club_id','type']): (st if 'start' in t else su)[(g,c)]=x.player_id.values
gk={(g,c):p for g,c,p in U[(U.position=='Goalkeeper')&U.type.str.contains('start')][['game_id','club_id','player_id']].itertuples(index=False)}; U=None
H=collections.defaultdict(lambda:collections.deque(maxlen=10)); pm=collections.defaultdict(lambda:collections.deque(maxlen=12)); gole=collections.defaultdict(lambda:collections.deque(maxlen=25)); tr={}; xi={}; frm={}; vh=collections.defaultdict(lambda:collections.deque(maxlen=8)); czer={}; bram={}
def cechy(c,g,d,mg,fo):
    h=H[c]; o={}
    mn=collections.Counter()
    for x in h:
        for p,m in x: mn[p]+=m
    tot=sum(mn.values()) or np.nan; core=[p for p,_ in mn.most_common(11)]
    o['r_core']=np.nansum([w(p,d) for p in core]) if core else np.nan
    o['r_zm']=np.mean([sum(m for dd,m in pm[p] if d-dd<=14) for p in core]) if core else np.nan
    o['r_zm4']=np.mean([sum(m for dd,m in pm[p] if d-dd<=4) for p in core]) if core else np.nan
    o['r_rest']=min(d-max((dd for p in core for dd,_ in list(pm[p])[-1:]),default=d-30),30)
    if tr.get(c,(None,0))[0]!=mg: o['r_tren']=0
    else: o['r_tren']=tr[c][1]
    o['r_czer']=czer.get(c,0); o['r_rot']=np.mean([len(set(p for p,m in x if m>0)) for x in h]) if h else np.nan
    o['r_conc']=(sum(v for _,v in mn.most_common(11))/tot) if h else np.nan
    s=st.get((g,c)); q=su.get((g,c),[])
    if s is not None and len(s)>=10:
        vs=[w(p,d) for p in s]; o['s_xi']=np.nansum(vs); o['s_max']=np.nanmax(vs) if np.isfinite(vs).any() else np.nan
        o['s_lawka']=np.nansum([w(p,d) for p in q]) if len(q) else np.nan
        S=set(s);Q=S|set(q)
        o['s_brak11']=sum(mn[p] for p in mn if p not in S)/tot; o['s_brakk']=sum(mn[p] for p in mn if p not in Q)/tot
        o['s_brakw']=np.nansum([w(p,d) for p in core if p not in S])/(o['r_core'] or np.nan) if core else np.nan
        pv=vh[c]; o['s_relxi']=np.log((o['s_xi']+1)/(np.mean(pv)+1)) if pv else np.nan
        gg={p:sum(gole[p]) for p in core}; top=sorted(gg,key=gg.get,reverse=True)[:3]; tg=sum(gg.values()) or np.nan
        o['s_brakg']=sum(gg[p] for p in core if p not in S)/tg; o['s_gol']=sum(sum(gole[p]) for p in s)
        o['s_br']=float(bram.get(c) not in (None,gk.get((g,c)))); o['s_zmiany']=len(S-set(xi.get(c,S))); o['s_wiek']=np.nanmean([(d-ur[p].to_datetime64().astype('datetime64[D]').astype(int))/365 if p in ur and ur[p]==ur[p] else np.nan for p in s])
        o['s_nowi']=sum(mn[p]==0 for p in s); o['s_forma']=float(frm.get(c)!=fo)
        o['s_zm']=np.mean([sum(m for dd,m in pm[p] if d-dd<=14) for p in s])
        o['s_obr']=np.nansum([w(p,d) for p in s if poz.get(p)in('Defender','Goalkeeper')]); o['s_atk']=np.nansum([w(p,d) for p in s if poz.get(p)=='Attack'])
    return o
out={}
for g in G.itertuples(index=False):
    d=int(g.date.to_datetime64().astype('datetime64[D]').astype(int)); R={}
    P=[(int(g.home_club_id),g.home_club_manager_name,g.home_club_formation,'H'),(int(g.away_club_id),g.away_club_manager_name,g.away_club_formation,'A')]
    for c,mg,fo,z in P:
        for k,v in cechy(c,g.game_id,d,mg,fo).items(): R[f'{z}_{k}']=v
    out[g.game_id]=R
    for c,mg,fo,z in P:
        a=ap.get((g.game_id,c))
        if a is not None:
            H[c].append([(int(p),m) for p,_,_,m,_ in a]); czer[c]=sum(a[:,4])
            for p,gl,ass,m,_ in a: pm[int(p)].append((d,m)); gole[int(p)].append(gl+.6*ass)
        s=st.get((g.game_id,c))
        if s is not None: xi[c]=set(s); vh[c].append(np.nansum([w(p,d) for p in s])); bram[c]=gk.get((g.game_id,c)); frm[c]=fo
        tr[c]=(mg,tr[c][1]+1 if tr.get(c,(None,0))[0]==mg else 1)
K=pd.DataFrame.from_dict(out,orient='index').astype('float32'); K.to_pickle('K.pkl'); print(K.shape); print(K.notna().mean().round(2).to_dict())
