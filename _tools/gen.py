import json, re, statistics, pathlib, sys, os
REG=sys.argv[1] if len(sys.argv)>1 else 'busan'
CFG=json.load(open('/home/claude/busan/regions.json'))[REG]
os.chdir(CFG['dir'])
TODAY="2026-10-31"; CUT="25.10.31"
T={}
for l in open('src/trades.txt'):
    c,s=l.rstrip('\n').split('#')
    rows=[x.split(',') for x in s.split(' ') if x]
    T[c]=[(d[:2]+'.'+d[2:4]+'.'+d[4:],int(f),int(a)*100000,int(z[3]) if len(z)>3 and z[3].isdigit() else None,1 if 'D' in z[3:] else 0) for z in rows for d,f,a in [z[:3]]]
R={}
for l in open('src/rent.txt'):
    c,j,w=l.rstrip('\n').split('#')
    fd=lambda d:d[:2]+'.'+d[2:4]+'.'+d[4:]
    J=[[fd(a),int(f),int(dep)*10000,t] for a,f,dep,t in (z.split(',') for z in j.split(' ') if z)]
    W=[[fd(a),int(f),int(dep)*10000,int(r),t] for a,f,dep,r,t in (z.split(',') for z in w.split(' ') if z)]
    R[c]=(J,W)
def enrich(x):
    case=x['case']; fl=x.get('fl')
    tra=T.get(x['pid'],[])
    tr=[t for t in tra if not t[4]]
    if x['pid'] in R: x['jr'],x['wr']=R[x['pid']]
    sizes={t[3] for t in tr if t[3]}
    mixed=bool(sizes) and max(sizes)-min(sizes)>3
    x['tr']=[[t[0],t[1],t[2],t[3]]+([1] if t[4] else []) if (t[3] or t[4]) else [t[0],t[1],t[2]] for t in tra]; x['mixed']=mixed; x['mktN']=len(tr); x['dirN']=len(tra)-len(tr)
    if tr and not mixed:
        y1=[t for t in tr if t[0]>=CUT]
        x['last']=[tr[0][0],tr[0][1],tr[0][2]]
        if fl:
            sim=[t for t in tr if abs(t[1]-fl)<=3]
            if sim and sim[0]!=tr[0]: x['sim']=[sim[0][0],sim[0][1],sim[0][2]]
            x['simN']=len([t for t in y1 if abs(t[1]-fl)<=3])
        if y1:
            a=[t[2] for t in y1]
            x['y1']=dict(n=len(a),avg=int(sum(a)/len(a)),lo=min(a),hi=max(a))
            x['mkt']=int(sum(a)/len(a)); x['conf']=len(a)>=3; x['basis']='1년 평균'
        else:
            x['mkt']=tr[0][2]; x['basis']='최근 거래'

BY=json.load(open('src/by.json'))
KA=json.load(open('kapt.json'))
SRC=json.load(open('src/cases.json'))
TK=json.load(open('/home/claude/busan/taken.json'))
TAKEN=set(TK['cases'])
RJ=json.load(open('rights.json'))
PICK={}  # 2026-12-07 부산 bid PICK 전부 해제
# 이전: {"2025타경5437":dict(rec=True,pred=350000000,note="같은 단지 5월 낙찰 18명 입찰"),"2025타경102229":dict(rec=True,pred=145000000),"2025타경101933":dict(rec=True,pred=None)}
D=[]
cnt={}
for c in SRC: cnt[c['case']]=cnt.get(c['case'],0)+1
for c in SRC:
    ho=c.get('ho') or ''
    nm=c['name']
    if not ho:
        mm=re.match(r'^(.*?)\s+((?:\S+동\s+)?\S*\d+호.*)$',nm)
        if mm: nm,ho=mm.group(1),mm.group(2)
    fl=re.search(r'(\d+)층',ho); fl=int(fl.group(1)) if fl and '지하' not in ho else (0 if '지하' in ho else None)
    case=c['case']+(f"({c['item']})" if c.get('item') and cnt[c['case']]>1 else '')
    x=dict(court=c['court'],case=case,pid=c['pid'],name=nm,gu=c['gu'],dong=c['dong'],ho=ho,m2=round(c['m2'],1) if c.get('m2') else None,
           fl=fl,date=c['date'],appr=c['appr'],min=c['min'],fail=c['fail'],flag=c.get('flag') or '',
           addr=f"{c.get('sido') or CFG['name']} {c['gu']} {c['dong']} {c['lot']}",mkt=None,mktN=0,conf=False,tr=[],rec=False,pred=None)
    if c.get('nv'): x['nv']=c['nv']
    x['by']=BY.get(c['sg']+':'+c['dong']+'|'+c['lot']) or (str(c['use']) if c.get('use') else None)
    enrich(x)
    x['tr']=x['tr'][:40]
    if x.get('jr'): x['jr']=x['jr'][:30]
    if x.get('wr'): x['wr']=x['wr'][:30]
    k=KA.get(c['case'])
    if k: x['hh']=int(k[1]); x['dongs']=int(k[2]); x['park']=k[4]
    elif c.get('hh'): x['hh']=c['hh']; x['dongs']=c.get('dongs'); x['park']=None
    r=RJ.get(c['case']) if cnt[c['case']]==1 else None
    if r:
        x['rc']=r['status']; x['rwhy']=r['why'].replace(' · 채권자 우리은행(회사 관련)','')
        if r.get('burden'): x['burden']=r['burden']
        if r.get('flag') and not x['flag']: x['flag']=r['flag']
    elif c.get('rc'):
        x['rc']=c['rc']; x['rwhy']=c.get('why','')
        if x['rc']=='인수없음' and x['rwhy'].startswith('임차인 있으나 대항력 없음'):
            # 2026.11.2 자동판정 오류(대항력 '있음' 임차인 누락) — 재점검 전까지 확인필요로 보수 표시
            x['rc']='확인필요'; x['rwhy']='임차인 있음 · 대항력(인수 여부) 재점검 중 — 입찰 전 매각물건명세서 확인 필수'
        if c.get('burden'): x['burden']=c['burden']
    if c['case'] in PICK and cnt[c['case']]==1: x.update(PICK[c['case']]); x['rights']=True
    x['taken']=c['case'] in TAKEN
    if '지분' in (x.get('flag') or '') and x.get('rc')!='인수있음':
        x['rc']='확인필요'; x['rwhy']='지분 매각 — 집 전체가 아닌 일부 지분이라 같은 평형 시세와 비교 불가 · 공유자 우선매수·단독 사용 어려움'
    D.append(x)
for x in D:
    d = 1-x['min']/x['mkt'] if x['mkt'] else None
    x['cand'] = bool(x['conf'] and (x.get('y1') or {}).get('n',0)>=(max(5,min(10,-(-x['hh']*2//100))) if x.get('hh') else 10) and d is not None and d>=CFG.get('disc',.2) and ((x['fail'] or 0)>=1 or (REG=='seoul' and (x['appr'] or 0)<2500000000)) and not x['flag'] and x['m2'] and 40<=x['m2']<=135 and (x['fl'] or 0)>=2 and (x.get('hh') is None or x['hh']>=(200 if REG=='seoul' else 300))) and not x['rec'] and x.get('rc')=='인수없음'
TABS='<div class="regions" role="tablist" aria-label="지역">'+''.join((f'<a class="rg on" href="/{k}/" aria-current="page">{v["name"]}</a>' if k==REG else f'<a class="rg" href="/{k}/">{v["name"]}</a>') for k,v in json.load(open('/home/claude/busan/regions.json')).items())+'</div>'
html=pathlib.Path('/home/claude/busan/page.html').read_text().replace('__TABS__',TABS).replace('__UPDATED__',__import__('datetime').datetime.fromtimestamp(os.path.getmtime('src/cases.json'),__import__('datetime').timezone(__import__('datetime').timedelta(hours=9))).strftime('%m.%d %H:%M')).replace('__REQ__',(f'<div class="reqchip">누적 의뢰 <b>{TK["total"]:,}</b>건 · 사건당 1명</div>' if TK['total']>=TK.get('show_from',30) else '')).replace('__REGION__',CFG['name']).replace('__DRAFT__',CFG['draft']).replace('__COURTN__',json.dumps(CFG['courtn'],ensure_ascii=False)).replace('__CENTER__',CFG['center']).replace('__DISC__',str(round(CFG.get('disc',.2)*100))).replace('__DATA__',json.dumps(D,ensure_ascii=False)).replace('__N__',str(len(D)))
pathlib.Path(CFG['out']).write_text(html)
def _gap(x):
    lp=x['last'][2] if x.get('last') else x.get('mkt')
    return (lp-x['min']) if lp else 0
_today=__import__('datetime').datetime.now(__import__('datetime').timezone(__import__('datetime').timedelta(hours=9))).strftime('%Y-%m-%d')
_soon=sorted([x for x in D if x['cand'] and x['date']>=_today and _gap(x)>0],key=lambda x:(x['date'],-_gap(x)))[:6]
STATS=dict(region=REG,name=CFG['name'],total=sum(1 for x in D if x['date']>=_today),cand=sum(1 for x in D if x['cand']),updated=html.split('마지막 업데이트 <b class="num">')[1].split('<')[0] if '마지막 업데이트 <b class="num">' in html else '',
  soon=[dict(pid=x['pid'],name=x['name'],gu=x['gu'],date=x['date'],min=x['min'],gap=_gap(x),py=round(x['m2']/3.3058) if x.get('m2') else None) for x in _soon])
os.makedirs('/home/claude/busan/ghsite/'+REG,exist_ok=True)
# --- 모델 예측 기록 (매각 전에 남겨 두고, 결과와 비교) ---
def _eokf(v): return f"{v/1e8:.2f}".rstrip('0').rstrip('.')+'억'
RATIO={'seoul':.95,'gyeonggi':.88,'busan':.85,'daejeon':.87}
def model_pred(x):
    if not x.get('mkt'):
        p=x['min']*1.05; why='실거래 없음 → 최저가+5%'
    else:
        r=RATIO.get(REG,.88); parts=[f"{x.get('basis','시세')} {_eokf(x['mkt'])}×{round(r*100)}%"]
        if (x.get('fail') or 0)>=2: r-=.03; parts.append(f"유찰 {x['fail']}회 -3%p")
        p=x['mkt']*r
        if x.get('rc')=='인수있음' and x.get('burden'): p-=x['burden']; parts.append(f"인수 보증금 -{_eokf(x['burden'])}")
        if p<x['min']: p=x['min']*1.02; parts.append('최저가 근처')
        why=' · '.join(parts)
    return int(round(p/1e6)*1e6), why
try:
    import urllib.request
    PREDS=json.loads(urllib.request.urlopen(f"https://raw.githubusercontent.com/bid-archive/bid-archive.github.io/main/{REG}/preds.json?t={os.getpid()}",timeout=20).read().decode())
except Exception as e:
    PREDS={}
_cut=(__import__('datetime').datetime.now()-__import__('datetime').timedelta(days=30)).strftime('%Y-%m-%d')
PREDS={k:v for k,v in PREDS.items() if v.get('date','')>=_cut}
for x in D:
    if x['date']>=_today and str(x['pid']) not in PREDS:
        p,w=model_pred(x)
        PREDS[str(x['pid'])]=dict(case=x['case'],court=x['court'],name=x['name'],gu=x['gu'],date=x['date'],min=x['min'],mkt=x.get('mkt'),pred=p,why=w,at=_today)
open('/home/claude/busan/ghsite/'+REG+'/preds.json','w').write(json.dumps(PREDS,ensure_ascii=False))
open('/home/claude/busan/ghsite/'+REG+'/stats.json','w').write(json.dumps(STATS,ensure_ascii=False))
print(len(D), sum(x['cand'] for x in D), [x['name'] for x in D if x['cand']])
