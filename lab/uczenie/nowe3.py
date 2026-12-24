import sys,collections;sys.path.insert(0,'/home/claude/typer/typer');import numpy as np,datetime as dt,nauka_przebieg as N,przebieg as P,lightgbm as lgb
W=N.mecze();M,X=N.macierz(W);Y=N.cele(W);nx=X[:,P.NAZWY.index('nx')];t=np.array([P.dzien(b['d']) for b in W]);kon=t.max();ok=nx>=5;print(len(W),W[0]['d'],'relacje',sum(1 for b in W if b.get('s') and b['s'][0][0] is not None),flush=True)
n=len(W);G={k:[] for k in('kalendarz','bezposrednie','tabela','dom_wyjazd','zmeczenie','seria')}
h2=collections.defaultdict(list);TB={};DW=collections.defaultdict(lambda:[1.4,1.1,.45,0]);WY=collections.defaultdict(lambda:[1.1,1.4,.3,0]);OS=collections.defaultdict(list)
def sezon(d,l):  # tabela ligi od przerwy >45 dni
    s=TB.get(l)
    if s is None or d-s['ost']>45: s=TB[l]=dict(ost=d,p=collections.defaultdict(lambda:[0,0,0]))
    return s
for i,b in enumerate(W):
    d=t[i];x=dt.datetime.fromisoformat(b['d'][:16]);h,a,l=b['hi'],b['ai'],b['l'];gh,ga=b['gh'],b['ga']
    G['kalendarz'].append([x.hour,x.weekday(),x.month])
    H=[z for z in h2[frozenset((h,a))][-6:] if d-z[0]<2200];s=[(z[2]-z[3])*(1 if z[1]==h else -1) for z in H];G['bezposrednie'].append([len(H),np.mean(s) if H else np.nan,np.mean([z[2]+z[3] for z in H]) if H else np.nan,np.mean([z[2]>0 and z[3]>0 for z in H]) if H else np.nan])
    S=sezon(d,l);p=S['p'];R=sorted(((v[0],v[1]) for v in p.values()),reverse=True);k=len(R);u,w=p.get(h),p.get(a)
    if u and w and k>=8 and u[2]>=5 and w[2]>=5:
        zost=max(2*(k-1)-u[2],0);poz=lambda q:sum(1 for r in R if r>(q[0],q[1]))/k;lid=R[0][0];sp=R[-3][0] if k>10 else R[-2][0];eu=R[3][0]
        G['tabela'].append([poz(u),poz(w),u[0]/u[2],w[0]/w[2],zost,(lid-u[0])/(zost+1),(lid-w[0])/(zost+1),(u[0]-sp)/(zost+1),(w[0]-sp)/(zost+1),abs(u[0]-eu)/(zost+1),abs(w[0]-eu)/(zost+1)])
    else: G['tabela'].append([np.nan]*11)
    G['dom_wyjazd'].append([*DW[h],*WY[a]])
    oh,oa=[z for z in OS[h] if d-z<=60],[z for z in OS[a] if d-z<=60];G['zmeczenie'].append([sum(d-z<=q for z in o) for o in(oh,oa) for q in(5,9,30)]+[d-oh[-1] if oh else 60,d-oa[-1] if oa else 60])
    G['seria'].append([0]*2)
    h2[frozenset((h,a))].append((d,h,gh,ga))
    for q,f,g in((p[h],gh,ga),(p[a],ga,gh)): q[0]+=3 if f>g else 1 if f==g else 0;q[1]+=f-g;q[2]+=1
    S['ost']=d
    for q,f,g in((DW[h],gh,ga),(WY[a],ga,gh)): q[0]+=.12*(f-q[0]);q[1]+=.12*(g-q[1]);q[2]+=.12*((f>g)-q[2]);q[3]+=1
    OS[h]=[*OS[h][-9:],d];OS[a]=[*OS[a][-9:],d]
del G['seria'];G={k:np.array(v,'float32') for k,v in G.items()};np.savez_compressed('mac3.npz',X=X,t=t,hi=np.array([b['hi'] for b in W]),ai=np.array([b['ai'] for b in W]),id=np.array([b['id'] for b in W]),l=np.array([b['l'] for b in W]),d=np.array([b['d'] for b in W]),**{'y_'+k:v for k,v in Y.items()},**{'g_'+k:v for k,v in G.items()})
