import sys,re,json,time;sys.path.insert(0,'/home/claude/typer/typer');import flash
L={}
for p in range(-7,8):
    t=None
    for h,j,ref in [x for x in flash.HOSTY if x[1]=='en']:
        try: k,t=flash._pobierz(f'{h}f_1_{p}_1_en_1',{'x-fsign':flash.FSIGN,'Referer':ref,'User-Agent':flash.UA})
        except Exception as e: print(e);continue
        if k==200 and t and '¬' in t: break
    n=0
    for r in t.split('¬~'):
        f=dict(x.split('÷',1) for x in r.split('¬') if '÷' in x)
        if '~ZA' in f or 'ZA' in f: cur=(f.get('ZA') or f.get('~ZA'),f.get('ZL'))
        elif 'AA' in f or '~AA' in f:
            n+=1;L.setdefault(cur[1],[cur[0],0]);L[cur[1]][1]+=1
    print(p,n,len(L));time.sleep(1)
json.dump(L,open('fs_ligi.json','w'),ensure_ascii=False,indent=0);print(list(L.items())[:8])
