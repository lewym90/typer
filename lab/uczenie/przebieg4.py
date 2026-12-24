import warnings;warnings.filterwarnings('ignore')
import pandas as pd,numpy as np,lightgbm as lgb,ast,collections,re,swiat
lg=lambda p:np.log(np.clip(p,.01,.99)/(1-np.clip(p,.01,.99)));sg=lambda x:1/(1+np.exp(-x));ll=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p))
print('=== A. 96 tys. meczów z kursami i minutami goli (18 lig, 2004–2022)')
d=pd.read_csv('opis/complete-football-data-89000-matches-18-leagues/full_data.csv',low_memory=False);d['date']=pd.to_datetime(d.Date,format='%d.%m.%Y',errors='coerce')
d=d.rename(columns=dict(League='liga',Home='h',Away='a',H_Score='gh',A_Score='ga'));nu=[c for c in d if c[:2] in('H_','A_') and c not in('H_Missing_Players','A_Missing_Players')]
for c in nu+['gh','ga','H_BET','X_BET','A_BET']: d[c]=pd.to_numeric(d[c].astype(str).str.replace('%',''),errors='coerce')
d=d.dropna(subset=['date','gh','ga','H_BET','X_BET','A_BET']).drop_duplicates(['date','h','a']).sort_values('date',kind='stable').reset_index(drop=True);O=d[['H_BET','X_BET','A_BET']].values;ok=(O>1.01).all(1);d=d[ok].reset_index(drop=True);O=O[ok]
r_=re.compile(r"(\d+)(?:\+\d+)?'\s*(\w+?)_(Home|Away)")
def inc(s):
    o=[]
    for m,t,w in r_.findall(str(s)):
        if 'Goal' in t or 'Penalty' in t and 'issed' not in t: o.append((int(m),1 if w=='Home' else -1))
    return sorted(o)
G=[inc(s) for s in d.INC];good=np.array([sum(x>0 for _,x in g)==a and sum(x<0 for _,x in g)==b for g,a,b in zip(G,d.gh,d.ga)]);print(len(d),d.date.min(),d.date.max(),'przebieg goli zgodny',good.mean())
kr=dict(zip(d.liga.unique(),range(99)));K=d.assign(kraj='x');P=swiat.moc(O);F0=pd.DataFrame(swiat.cechy(K[['liga','date','h','a','gh','ga','kraj']],P),columns=swiat.CN)
sc=['Ball_Possession','Goal_Attempts','Shots_on_Goal','Shots_off_Goal','Blocked_Shots','Corner_Kicks','Attacks','Dangerous_Attacks','Fouls','Yellow_Cards','Goalkeeper_Saves','Offsides'];V=np.stack([np.c_[d['H_'+c],d['A_'+c]] for c in sc],1).astype(float);print('ze strzałami',np.isfinite(V[:,2]).all(1).sum(),'z atakami',np.isfinite(V[:,7]).all(1).sum())
# przebieg z minut: ile czasu prowadzi/przegrywa, tempo goli w każdym stanie, gole późne, pierwszy gol, odrobione i stracone prowadzenia
def zp(g):
    s=0;t0=0;cz=[0,0,0];gs=[[0,0],[0,0],[0,0]];od=st=0;mx=mn=0
    for m,x in g: q=0 if s==0 else 1 if s>0 else 2;cz[q]+=min(m,90)-t0;t0=min(m,90);gs[q][0 if x>0 else 1]+=1;s+=x;mx=max(mx,s);mn=min(mn,s)
    cz[0 if s==0 else 1 if s>0 else 2]+=90-t0
    return np.array([[cz[1]/90,cz[2]/90,gs[0][0],gs[1][0],gs[2][0],sum(m<=45 and x>0 for m,x in g),sum(m>75 and x>0 for m,x in g),float(bool(g) and g[0][1]>0),float(mn<0 and s>=0)],[cz[2]/90,cz[1]/90,gs[0][1],gs[2][1],gs[1][1],sum(m<=45 and x<0 for m,x in g),sum(m>75 and x<0 for m,x in g),float(bool(g) and g[0][1]<0),float(mx>0 and s<=0)]]).T
Z=np.stack([zp(g) if o else np.full((9,2),np.nan) for g,o in zip(G,good)]);V=np.concatenate([V,Z],1);N=V.shape[1];gm=np.nanmean(V,0);cz=collections.defaultdict
AT=cz(lambda:np.zeros(N));DF=cz(lambda:np.zeros(N));NN=cz(lambda:np.zeros(N));LG=cz(lambda:[gm.copy(),0]);X=np.zeros((len(d),6*N+1),'float32')
for i,(l,h,a) in enumerate(zip(d.liga,d.h,d.a)):
    L=LG[l];X[i,:N]=AT[h];X[i,N:2*N]=DF[h];X[i,2*N:3*N]=AT[a];X[i,3*N:4*N]=DF[a];X[i,4*N:5*N]=L[0][:,0]+AT[h]+DF[a];X[i,5*N:6*N]=L[0][:,1]+AT[a]+DF[h];X[i,-1]=min(NN[h][2],NN[a][2]);v=V[i];k=np.isfinite(v).all(1)
    if k.any():
        r1=np.where(k,v[:,0]-L[0][:,0]-AT[h]-DF[a],0);r2=np.where(k,v[:,1]-L[0][:,1]-AT[a]-DF[h],0);q=lambda t:np.maximum(.05,.3/(1+NN[t]/3))*k*.6;qh,qa=q(h),q(a)
        AT[h]=AT[h]+qh*r1;DF[h]=DF[h]+qh*r2;AT[a]=AT[a]+qa*r2;DF[a]=DF[a]+qa*r1;NN[h]=NN[h]+k;NN[a]=NN[a]+k;L[1]+=1;L[0]=L[0]+np.where(k[:,None],(v-L[0])*max(.01,1/(L[1]+15)),0)
F1=pd.DataFrame(X,columns=[f'c{i}' for i in range(6*N)]+['nst']);o3=np.log(P);F0['pH'],F0['pX'],F0['pA']=o3.T;XX=pd.concat([F0,F1],axis=1);gh,ga=d.gh.values,d.ga.values;yr=np.where(d.date.dt.month<7,d.date.dt.year,d.date.dt.year+1)
Q=dict(objective='binary',learning_rate=.025,num_leaves=6,min_child_samples=500,feature_fraction=.25,bagging_fraction=.7,bagging_freq=1,lambda_l2=40,verbose=-1,num_threads=2)
for n,t in {'gospodarz wygra':gh>ga,'gość wygra':gh<ga,'obie strzelą':(gh>0)&(ga>0),'ponad 2,5':gh+ga>2.5}.items():
    t=t.astype(float);ini=lg(P[:,0]) if n[:4]=='gosp' else lg(P[:,2]) if n[:4]=='gość' else None;R={k:np.full(len(d),np.nan) for k in('kursy','wyniki','przebieg')}
    for z in range(2015,2023):
        a,v,e=yr<z-1,yr==z-1,yr==z
        if not e.any(): continue
        for nm,c in(('kursy',['pH','pX','pA','Lg','Lbt','Lx','Lh']),('wyniki',list(F0)),('przebieg',list(XX))):
            I=lambda k:None if ini is None else ini[k];m=lgb.train(Q,lgb.Dataset(XX[c][a],t[a],init_score=I(a)),2000,valid_sets=[lgb.Dataset(XX[c][v],t[v],init_score=I(v))],callbacks=[lgb.early_stopping(80,verbose=False)]);R[nm][e]=sg(m.predict(XX[c][e],raw_score=True)+(0 if ini is None else ini[e]))
    k=np.isfinite(R['kursy'])&(F1.nst.values>=5);b=ll(R['kursy'],t);d1=(ll(R['wyniki'],t)-b)[k];d2=(ll(R['przebieg'],t)-b)[k];d3=d2-d1
    print(f'{n:16s} n={k.sum()} względem kursów: historia wyników {1e5*d1.mean():.0f} (z={-d1.mean()/d1.std()*len(d1)**.5:.1f}) | + przebieg {1e5*d2.mean():.0f} (z={-d2.mean()/d2.std()*len(d2)**.5:.1f}) | sam dodatek przebiegu z={-d3.mean()/d3.std()*len(d3)**.5:.1f} | sezony {[round(1e5*d2[yr[k]==z].mean()) for z in range(2015,2023) if (yr[k]==z).any()]}',flush=True)
    s=lg(R['przebieg'])-lg(R['kursy']);q=np.quantile(s[k],[.1,.9]);u=k&(s>q[1]);w=k&(s<q[0]);print(f'     mocno za: było {t[u].mean():.3f}, kursy {R["kursy"][u].mean():.3f}, model {R["przebieg"][u].mean():.3f} | mocno przeciw: {t[w].mean():.3f} / {R["kursy"][w].mean():.3f} / {R["przebieg"][w].mean():.3f}')
