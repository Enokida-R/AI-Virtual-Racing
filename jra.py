import re
import time
import uuid
from datetime import datetime, timezone, timedelta
import requests
from bs4 import BeautifulSoup
from core import FRAME, check, rows, buy, settle, key, balance

JST=timezone(timedelta(hours=9))
BASE='https://www.jra.go.jp/JRADB/access'
COURSES='札幌 函館 福島 新潟 東京 中山 中京 京都 阪神 小倉'.split()
TYPES=dict(zip('単勝 複勝 枠連 うまれん うまたん ワイド 3連複 3連単'.split(),'WIN PLACE BRACKET_QUINELLA QUINELLA EXACTA WIDE TRIO TRIFECTA'.split()))


def fetch(mode,code):
    time.sleep(2)
    r=requests.post(BASE+mode+'.html',data={'CNAME':code},timeout=20)
    r.raise_for_status()
    page=BeautifulSoup(r.content.decode('cp932','replace'),'html.parser')
    check(page.title and 'エラー' not in page.title.text,'公式ページ取得エラー')
    return page


def identify(page,rid):
    day,course,num=rid.split('-')
    date=datetime.strptime(day,'%Y%m%d')
    label=page.select_one('.cell.date').text
    check(f'{date.year}年{date.month}月{date.day}日' in label and COURSES[int(course)-1] in label)
    check(page.select_one(f'img[src$="race_num_{int(num)}_on.png"]'),'レース番号不一致')


def card(page,rid):
    identify(page,rid)
    day,course,num=rid.split('-')
    hm=page.select_one('.cell.time strong').text
    start=int(datetime.strptime(day+hm,'%Y%m%d%H時%M分').replace(tzinfo=JST).timestamp())
    track=page.select_one('.cell.course').get_text(strip=True).replace(',','')
    distance=int(re.search(r'(\d+)メートル',track)[1])
    surface=next(x for x in ['障害','芝','ダート'] if x in track)
    name=page.select_one('.race_name').get_text(strip=True)
    grade=next((a['alt'] for a in page.select('.race_title img[alt]') if a['alt'].startswith(('G','J・G'))),'一般・その他')
    entries=[]
    for cell in page.select('td.waku'):
        tr=cell.parent
        if re.search('取消|除外',tr.select_one('td.horse').text):
            continue
        horse=int(tr.select_one('td.num').text)
        frame=int(re.search(r'枠(\d)',cell.img['alt'])[1])
        form=[int(m[1]) for el in tr.select('td.past .place_line .place') if (m:=re.match(r'(\d+)着',el.get_text(strip=True)))]
        entries.append((horse,frame,form))
    check(len(entries)>=2)
    return (rid,day,COURSES[int(course)-1],int(num),name,grade,distance,surface,start,start-60,'予定',None),entries


def predict(db,race,entries):
    rid=race[0]
    if race[9]<=time.time()+900 or rows(db,'SELECT id FROM bets WHERE race=?',rid):
        return
    candidates=[(sum((4-i)*20/(p+1) for i,p in enumerate(form[:4]))/10,h,form) for h,f,form in entries if form]
    if not candidates or balance(db)<100:
        return
    score,h,form=max(candidates,key=lambda t:(t[0],-t[1]))
    with db:
        if not rows(db,'SELECT id FROM races WHERE id=?',rid):
            db.execute('INSERT INTO races VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',race)
            db.executemany('INSERT INTO race_entries VALUES(?,?,?,?,?)',[(rid,n,f,'','') for n,f,_ in entries])
    return buy(db,dict(request_id=str(uuid.uuid5(uuid.NAMESPACE_URL,rid)),race_id=rid,bet_type='WIN',bet_method='NORMAL',
        selection={'horses':[h]},unit_amount=100,prediction_reason=f'{h}番の直近着順は{"、".join(map(str,form))}着。新しい成績を重くした評価が出走候補中で最高（{score:.2f}）。'))


def rates(page,rid):
    identify(page,rid)
    check(page.select('td.place'),'着順未掲載')
    out={}
    for line in page.select('li dl dd .line'):
        if not line.select_one('.yen'):
            continue
        label=line.get('aria-label','').split('、')
        kind=TYPES[label[0]]
        pick=key(kind,list(map(int,re.findall(r'\d+',label[1]))))
        rate=int(label[2].replace('円','').replace(',',''))
        check(rate==int(line.select_one('.yen').get_text(strip=True).replace(',','').replace('円','')))
        check((kind,pick) not in out)
        out[kind,pick]=rate
    check(any(k=='WIN' for k,p in out),'単勝未確定')
    return out


def official_settle(db,rid,page,url,win_only=False):
    table=rates(page,rid)
    if win_only:
        table={k:v for k,v in table.items() if k[0]=='WIN'}
    scratched=set()
    listed=set()
    for td in page.select('td.place'):
        number=td.parent.select_one('td.num')
        if not number:
            continue
        n=number.get_text(strip=True)
        listed.add(n)
        if re.search('取消|除外',td.get_text(strip=True)):
            scratched.add(n)
    refunds=set()
    for d in rows(db,'SELECT b.kind,d.pick FROM bets b JOIN bet_details d ON b.id=d.bet WHERE b.race=?',rid):
        nums=set(d['pick'].split('-'))
        if d['kind']==FRAME:
            check(not scratched,'枠連返還は要確認')
        else:
            check(nums<=listed,'着順表の馬番不足')
            if nums & scratched:
                refunds.add((d['kind'],d['pick']))
    settle(db,rid,table,url,refunds)


def scan(db,mode):
    today=datetime.now(JST).strftime('%Y%m%d')
    pending={r['id'] for r in rows(db,"SELECT id FROM races WHERE status='予定' AND start+900<unixepoch()")}
    if mode=='S' and not pending:
        return
    index=fetch(mode,{'D':'pw01dli00/F3','S':'pw01sli00/AF'}[mode])
    prefix='pw01'+mode.lower()
    days=sorted(set(re.findall(prefix+r'rl10\d{18}/\w{2}',str(index))))
    for code in days:
        day=code.split('/')[0][-8:]
        course=code[9:11]
        rid=f'{day}-{course}-11'
        if mode=='D':
            if day!=today or rows(db,'SELECT id FROM bets WHERE race=?',rid):
                continue
        elif rid not in pending:
            continue
        daypage=fetch(mode,code)
        pattern=prefix+'de'+code[7:19]+'11'+day+r'/\w{2}'
        matches=set(re.findall(pattern,str(daypage)))
        if not matches:
            continue
        check(len(matches)==1)
        detail=matches.pop()
        page=fetch(mode,detail)
        if mode=='D':
            predict(db,*card(page,rid))
        else:
            official_settle(db,rid,page,BASE+'S.html?CNAME='+detail,True)
