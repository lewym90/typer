import subprocess,gzip,json,io,pickle,os,collections
os.chdir('/home/claude/an/typer.git');L=[l.split() for l in open('/tmp/wm.txt')]
ids=subprocess.run(['git','rev-parse']+[f'{c}:{p}' for c,t,p in L],capture_output=True,text=True,env=dict(os.environ,GIT_NO_LAZY_FETCH='1')).stdout.split()
u=sorted(set(ids))
for i in range(0,len(u),400): subprocess.run(['git','fetch','-q','--no-tags','--filter=blob:none','origin']+u[i:i+400])
Z=[];N=collections.Counter()
for (c,t,p),b in zip(L,ids):
    d=json.load(gzip.open(io.BytesIO(subprocess.run(['git','cat-file','blob',b],capture_output=True).stdout)))
    for mid,r in d.items():
        if r.get('start') or r.get('koniec'): continue
        Z.append((t,mid,r['h'],r['a'],r['t'],r.get('liga'),{k:round(v,4) for k,v in (r.get('rynek') or {}).items() if isinstance(v,(int,float))},r.get('ceny') or {}))
        for b_,k in (r.get('ceny') or {}).items(): N[b_,len(k)>3]+=1
pickle.dump(Z,open('/home/claude/an/ryn/mig.pkl','wb'));print(len(Z),len({z[1] for z in Z}),N);print(Z[1000])
