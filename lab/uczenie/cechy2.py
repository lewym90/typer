# cechy drużyn z 230 tys. meczów + kilka niezależnych systemów ocen siły
import pandas as pd,numpy as np,collections
M=pd.read_pickle('M.pkl'); nz=lambda x:x if x==x else None
# kurs bazowy „rano” (otwarcie) i zamknięcie
def pick(*c):
    o=M[c[0]].copy()
    for k in c[1:]: o=o.fillna(M[k])
    return o.values.astype(float)
op=np.column_stack([pick('Avg'+x,'B365'+x,'BW'+x,'WH'+x) for x in 'HDA']); cl=np.column_stack([pick('AvgC'+x,'B365C'+x,'PSC'+x) for x in 'HDA']); base=np.where(np.isfinite(op).all(1)[:,None],op,cl)
def moc(o):
    q=1/o; lo=np.ones(len(q));hi=np.full(len(q),1.8)
    for _ in range(35): m=(lo+hi)/2; z=(q**m[:,None]).sum(1)>1; lo=np.where(z,m,lo);hi=np.where(z,hi,m)
    p=q**lo[:,None]; return p/p.sum(1,keepdims=True)
np.savez('kursy.npz',op=op,cl=cl,pop=moc(op),pcl=moc(cl)); mk=moc(cl); mk=np.where(np.isfinite(mk),mk,moc(op))
T={};HH={};LG={};RF={}
def new(): return dict(elo=1500.,elos=1500.,pih=0.,pia=0.,at=0.,df=0.,ats=0.,dfs=0.,mr=0.,gs=1.3,ga=1.3,gsf=1.3,gaf=1.3,st=np.nan,sta=np.nan,sh=np.nan,sha=np.nan,co=np.nan,coa=np.nan,fo=np.nan,pts=collections.deque(maxlen=6),last=None,dni=collections.deque(maxlen=8),n=0,win=0,unb=0,lose=0,luck=0.,mkt=0.,mktf=0.,cs=.3,fts=.3,bt=.5,ov=.5,dr=.27,var=1.,sez=None,sp=0,sn=0,sgd=0,late=0.,opp=1500.)
def ew(o,x,a): return x if o!=o else o+a*(x-o)
kraj=lambda d:d.split('_')[0] if '_' in d else {'EC':'E'}.get(d,d.rstrip('0123456789'))
F=[];cols=['Div','date','HomeTeam','AwayTeam','FTHG','FTAG','HTHG','HTAG','HS','AS','HST','AST','HC','AC','HF','AF','HR','AR','Referee']
for i,(dv,d,h,a,gh,ga,h1,a1,sh,sa,th,ta,ch,ca,fh,fa,rh,ra,rf) in enumerate(M[cols].itertuples(index=False)):
    k=kraj(dv);H=T.setdefault((k,h),new());A=T.setdefault((k,a),new());L=LG.setdefault(dv,dict(g=2.6,x=.27,h=.44,mh=.28,n=0)); sez=d.year if d.month<7 else d.year+1
    if '_' in dv and k not in('ROU','AUT','DNK','POL','SWZ','RUS','MEX','ARG'): sez=d.year
    for q in(H,A):
        if q['sez']!=sez:
            q.update(sez=sez,sp=0,sn=0,sgd=0,win=0,unb=0,lose=0)
            for z in('at','df','ats','dfs','mr','pih','pia'): q[z]*=.85
            q['elo']=1500+.85*(q['elo']-1500);q['elos']=1500+.85*(q['elos']-1500)
    R=RF.setdefault((k,rf),dict(g=2.6,h=.44,n=0)) if isinstance(rf,str) else dict(g=np.nan,h=np.nan,n=0)
    row=[]
    for q in(H,A):
        r=(d-q['last']).days if q['last'] is not None else 30
        row+=[q[z] for z in KL] if (KL:=['elo','elos','pih','pia','at','df','ats','dfs','mr','gs','ga','gsf','gaf','st','sta','sh','sha','co','coa','fo','luck','mkt','mktf','cs','fts','bt','ov','dr','var','win','unb','lose','n','sn','late','opp']) else []
        row+=[np.mean(q['pts']) if q['pts'] else np.nan,min(r,30),sum((d-x).days<=14 for x in q['dni']),q['sp']/q['sn'] if q['sn'] else np.nan,q['sgd']/q['sn'] if q['sn'] else np.nan]
    lh=np.exp(np.clip(.25+L['mh']/2+H['at']-A['df'],-2,1.6));la=np.exp(np.clip(.25-L['mh']/2+A['at']-H['df'],-2,1.6))
    lhs=np.exp(np.clip(1.45+.13+H['ats']-A['dfs'],0,2.6));las=np.exp(np.clip(1.45-.13+A['ats']-H['dfs'],0,2.6))
    hh=HH.get((k,h,a)) or [];hb=HH.get((k,a,h)) or []
    row+=[lh,la,lhs,las,H['elo']-A['elo'],H['elos']-A['elos'],H['mr']-A['mr'],np.mean(hh[-4:]) if hh else np.nan,-np.mean(hb[-4:]) if hb else np.nan,L['g'],L['x'],L['h'],R['g'],R['h'],R['n'],d.month,d.dayofweek]
    F.append(row)
    # aktualizacje
    L['n']+=1; r=1. if gh>ga else .5 if gh==ga else 0.
    m=20*(1+.5*np.log1p(abs(gh-ga)))
    for z,s in(('elo',r),('elos',(.5+.5*np.tanh((th-ta)/5)) if th==th else r)):
        e=1/(1+10**(-(H[z]-A[z]+60)/400)); H[z]+=m*(s-e);A[z]-=m*(s-e)
    for x1,y1,l1,l2,aa,dd,lr in((gh,ga,lh,la,'at','df',.035),(th,ta,lhs,las,'ats','dfs',.015)):
        if x1==x1: g1=np.clip(x1-l1,-3,3);g2=np.clip(y1-l2,-3,3);H[aa]+=lr*g1;A[dd]-=lr*g1;A[aa]+=lr*g2;H[dd]-=lr*g2
    gd=gh-ga; e=H['pih']-A['pia']; c=np.sign(gd-e)*np.log10(1+abs(gd-e)); H['pih']+=.06*c;H['pia']+=.03*c;A['pia']-=.06*c;A['pih']-=.03*c
    p=mk[i]
    if np.isfinite(p).all():
        s=np.log(p[0]/p[2])-.45; er=s-(H['mr']-A['mr']); H['mr']+=.12*er;A['mr']-=.12*er; ph=p[0]+.5*p[1]
    else: ph=1/(1+10**(-(H['elo']-A['elo']+60)/400))
    eh,ea=H['elo'],A['elo']
    for q,gf,gg,x1,x2,s1,s2,c1,c2,f1,z,mm,h2,op_ in((H,gh,ga,th,ta,sh,sa,ch,ca,fh,r,r-ph,(gh-ga)-((h1-a1) if h1==h1 else (gh-ga)),ea),(A,ga,gh,ta,th,sa,sh,ca,ch,fa,1-r,ph-r,(ga-gh)-((a1-h1) if h1==h1 else (ga-gh)),eh)):
        q['var']=ew(q['var'],abs(gf-gg),.08)
        for a_,v,al in(('gs',gf,.06),('ga',gg,.06),('gsf',gf,.2),('gaf',gg,.2),('cs',float(gg==0),.08),('fts',float(gf==0),.08),('bt',float(gf>0 and gg>0),.08),('ov',float(gf+gg>2.5),.08),('dr',float(gf==gg),.06),('mkt',mm,.06),('mktf',mm,.2),('late',h2,.1),('opp',op_,.15)): q[a_]=ew(q[a_],v,al)
        if x1==x1: q['luck']=ew(q['luck'],(gf-.31*x1)-(gg-.31*x2),.12);q['st']=ew(q['st'],x1,.1);q['sta']=ew(q['sta'],x2,.1);q['sh']=ew(q['sh'],s1,.1);q['sha']=ew(q['sha'],s2,.1)
        if c1==c1: q['co']=ew(q['co'],c1,.1);q['coa']=ew(q['coa'],c2,.1)
        if f1==f1: q['fo']=ew(q['fo'],f1,.1)
        pt=3 if z==1 else 1 if z==.5 else 0; q['pts'].append(pt);q['last']=d;q['dni'].append(d);q['n']+=1;q['sp']+=pt;q['sn']+=1;q['sgd']+=gf-gg
        q['win']=q['win']+1 if z==1 else 0;q['unb']=q['unb']+1 if z>0 else 0;q['lose']=q['lose']+1 if z==0 else 0
    L['g']=ew(L['g'],gh+ga,.008);L['x']=ew(L['x'],float(gh==ga),.008);L['h']=ew(L['h'],float(gh>ga),.008);L['mh']=ew(L['mh'],np.clip(gh-ga,-3,3)*.55,.004)
    if isinstance(rf,str): R['g']=ew(R['g'],gh+ga,.05);R['h']=ew(R['h'],float(gh>ga),.05);R['n']+=1
    HH.setdefault((k,h,a),[]).append(gd)
n1=KL+['pts6','rest','zag','ppg','gdg']
X=pd.DataFrame(F,columns=['H_'+c for c in n1]+['A_'+c for c in n1]+['lh','la','lhs','las','de','des','dmr','hh','hb','Lg','Lx','Lh','Rg','Rh','Rn','mies','dt'],dtype='float32')
K=pd.read_pickle('K.pkl'); k=K.reindex(M.gid.values).reset_index(drop=True)
for c in('r_core','s_xi','s_lawka','s_obr','s_atk'): k['D_'+c]=np.log((k['H_'+c]+1e5)/(k['A_'+c]+1e5)).astype('float32')
k['D_oa']=np.log((k.H_s_atk+1e5)/(k.A_s_obr+1e5));k['D_ao']=np.log((k.A_s_atk+1e5)/(k.H_s_obr+1e5))
pd.concat([X,k.astype('float32')],axis=1).to_pickle('X2.pkl'); print(X.shape,k.shape)
