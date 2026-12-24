# lista lig (z archiwum + bieżące) i spokojne pobieranie wyników: bieżący i dwa poprzednie sezony; przerwa 5 s (robots.txt)
import sys,re,json,time,gzip,glob,collections,unicodedata,os,requests;sys.path.insert(0,'/home/claude/typer/typer');import flash
def slug(s): s=s.replace('ł','l').replace('Ł','L').replace("'",'');s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower();return re.sub(r'[^a-z0-9]+','-',s).strip('-')
A=json.load(open('fs_ligi.json'));KR={'ANGLIA':'england','HISZPANIA':'spain','WŁOCHY':'italy','ALGIERIA':'algeria','ZAMBIA':'zambia','KENIA':'kenya','UGANDA':'uganda','EGIPT':'egypt','ARGENTYNA':'argentina','ETIOPIA':'ethiopia','MAROKO':'morocco','TUNEZJA':'tunisia','RPA':'south-africa','GRECJA':'greece','PORTUGALIA':'portugal','BUŁGARIA':'bulgaria','ARMENIA':'armenia','MOZAMBIK':'mozambique','BOTSWANA':'botswana','UKRAINA':'ukraine','SAN MARINO':'san-marino','BIAŁORUŚ':'belarus','POLSKA':'poland','BOŚNIA I HERCEGOWINA':'bosnia-and-herzegovina','WALIA':'wales','RUMUNIA':'romania','CHORWACJA':'croatia','SERBIA':'serbia','UZBEKISTAN':'uzbekistan','CZECHY':'czech-republic','SŁOWACJA':'slovakia','SŁOWENIA':'slovenia','WĘGRY':'hungary','NIEMCY':'germany','FRANCJA':'france','HOLANDIA':'netherlands','BELGIA':'belgium','SZKOCJA':'scotland','IRLANDIA PÓŁNOCNA':'northern-ireland','IRLANDIA':'ireland','NORWEGIA':'norway','SZWECJA':'sweden','DANIA':'denmark','FINLANDIA':'finland','ISLANDIA':'iceland','AUSTRIA':'austria','SZWAJCARIA':'switzerland','TURCJA':'turkey','CYPR':'cyprus','IZRAEL':'israel','ARABIA SAUDYJSKA':'saudi-arabia','KATAR':'qatar','ZEA':'united-arab-emirates','IRAK':'iraq','IRAN':'iran','INDIE':'india','INDONEZJA':'indonesia','TAJLANDIA':'thailand','WIETNAM':'vietnam','JAPONIA':'japan','KOREA POŁUDNIOWA':'south-korea','CHINY':'china','AUSTRALIA':'australia','BRAZYLIA':'brazil','CHILE':'chile','KOLUMBIA':'colombia','EKWADOR':'ecuador','PERU':'peru','PARAGWAJ':'paraguay','URUGWAJ':'uruguay','WENEZUELA':'venezuela','BOLIWIA':'bolivia','MEKSYK':'mexico','USA':'usa','KOSTARYKA':'costa-rica','GWATEMALA':'guatemala','HONDURAS':'honduras','NIKARAGUA':'nicaragua','SALWADOR':'el-salvador','PANAMA':'panama','NIGERIA':'nigeria','GHANA':'ghana','TANZANIA':'tanzania','RWANDA':'rwanda','MALTA':'malta','GRUZJA':'georgia','AZERBEJDŻAN':'azerbaijan','KAZACHSTAN':'kazakhstan','ŁOTWA':'latvia','LITWA':'lithuania','ESTONIA':'estonia','ALBANIA':'albania','KOSOWO':'kosovo','CZARNOGÓRA':'montenegro','MACEDONIA PÓŁNOCNA':'north-macedonia','MOŁDAWIA':'moldova','LUKSEMBURG':'luxembourg','ROSJA':'russia','ANGOLA':'angola','KAMERUN':'cameroon','SENEGAL':'senegal','LIBIA':'libya','JORDANIA':'jordan','KUWEJT':'kuwait','BAHRAJN':'bahrain','OMAN':'oman','MALEZJA':'malaysia','HONGKONG':'hong-kong','SINGAPUR':'singapore','ZIMBABWE':'zimbabwe','MALAWI':'malawi','ANDORA':'andorra','GIBRALTAR':'gibraltar','WYSPY OWCZE':'faroe-islands','MJANMA':'myanmar','BANGLADESZ':'bangladesh','JAMAJKA':'jamaica'}
if not os.path.exists('fs_lista.json'):
    c=collections.Counter()
    for f in glob.glob('/home/claude/typer/docs/data/archiwum/wyniki/*.gz'):
        for r in json.load(gzip.open(f))['wyniki']:
            if r.get('sp')=='pilka' and r.get('zr')=='flash': c[r['liga']]+=1
    zle=re.compile(r'(?i)\bU\d\d|kobiet|women|towarzysk|friendl|młodzież|youth|junior|primavera|reserve|rezerw|play.?off.*$|bara')
    L=collections.Counter()
    for u,(n,k) in A.items():
        if u and not zle.search(n): L[u]+=k+5
    brak=collections.Counter()
    for n,k in c.items():
        if zle.search(n) or ':' not in n: continue
        kr,li=n.split(':',1);li=re.split(r' - (?!grupa|group)',li.strip(),flags=re.I)[0]
        if kr in KR: L[f"/football/{KR[kr]}/{slug(li).replace('grupa','group')}/"]+=k
        else: brak[kr]+=k
    pr=['spain','algeria','zambia','kenya','uganda','egypt','argentina','ethiopia','morocco','italy','tunisia','south-africa','greece','portugal','bulgaria','armenia','mozambique','botswana','england','poland','san-marino','belarus','ukraine','wales','czech-republic','turkey','romania']
    W=sorted(L,key=lambda u:(pr.index(u.split('/')[2]) if u.split('/')[2] in pr else 99,-L[u]));W=[u for u in W if L[u]>=6];json.dump(W,open('fs_lista.json','w'));print('lig',len(W),'nieznane kraje',brak.most_common(25))
W=json.load(open('fs_lista.json'));kon=time.time()+float(sys.argv[1])*60;S=requests.Session()
zr=json.load(open('fs_zr.json')) if os.path.exists('fs_zr.json') else {}
def pob(u):
    time.sleep(5)
    try: r=S.get('https://www.flashscore.com'+u+'results/',headers={'User-Agent':flash.UA},timeout=25)
    except Exception as e: return None,None
    if r.status_code in(403,429,503): print('STOP',r.status_code,u,flush=True);sys.exit()
    if r.status_code!=200: return [],None
    m=re.search(r"initialFeeds\[[\"']results[\"']\]\s*=\s*\{\s*data:\s*`(.*?)`",r.text,re.S)
    X=[(int(p['AD']),p.get('AA'),p.get('AE'),p.get('AF'),p.get('AG'),p.get('AH'),p.get('AC'),[p.get(k) for k in('BA','BB','BC','BD')]) for p in flash.parsuj(m.group(1)) if p.get('AB')=='3' and p.get('AD')] if m else []
    t=re.search(r'(20\d\d)/(20\d\d)',r.text[:400000]);return X,(t.group(0) if t else None)
# najpierw po jednym poprzednim sezonie, potem bieżący, potem jeszcze starszy
for et in('B','C','A'):
    for u in W:
        if time.time()>kon: print('koniec czasu');json.dump(zr,open('fs_zr.json','w'));sys.exit()
        b=u.rstrip('/');v=[b+'-2025-2026/',b+'-2026/'] if et=='A' else [u] if et=='B' else [b+'-2024-2025/',b+'-2025/']
        if et+u in zr: continue
        if et=='C' and not zr.get('A'+u): continue
        if et!='B' and zr.get('typ'+u): v=[v[1]] if zr['typ'+u]=='rok' else [v[0]]
        n=0
        for q in v:
            X,_=pob(q)
            if X:
                json.dump(X,open('fs/'+q.strip('/').replace('/','_')+'.json','w'),ensure_ascii=False);n=len(X)
                if et=='A': zr['typ'+u]='rok' if re.search(r'-2026/$',q) and not q.endswith('2025-2026/') else 'sez'
                break
        zr[et+u]=n
        if len(zr)%10==0: json.dump(zr,open('fs_zr.json','w'));print(et,u,n,'plików',len(os.listdir('fs')),flush=True)
json.dump(zr,open('fs_zr.json','w'));print('GOTOWE')
