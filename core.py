import itertools as it
import json
import sqlite3
import uuid
from collections import Counter
from pathlib import Path

KINDS = dict(WIN=1, PLACE=1, QUINELLA=2, BRACKET_QUINELLA=2, EXACTA=2, WIDE=2, TRIO=3, TRIFECTA=3)
FRAME = 'BRACKET_QUINELLA'


def check(ok, msg='入力に誤りがあります'):
    if not ok:
        raise ValueError(msg)


def connect(file='racing.db'):
    db = sqlite3.connect(file, timeout=15)
    db.row_factory = sqlite3.Row
    db.executescript(Path(__file__).with_name('schema.sql').read_text())
    for table in ['bets','bet_details','payouts','settlements','balance_transactions','race_entries','agents']:
        for action in ['UPDATE','DELETE']:
            db.execute(f"CREATE TRIGGER IF NOT EXISTS protect_{table}_{action} BEFORE {action} ON {table} BEGIN SELECT RAISE(ABORT,'追記専用'); END")
    return db


def rows(db, sql, *args):
    return [dict(r) for r in db.execute(sql,args)]


def balance(db):
    return db.execute('SELECT initial+coalesce((SELECT sum(amount) FROM balance_transactions),0) FROM agents WHERE id=1').fetchone()[0]


def key(kind, pick):
    return '-'.join(map(str,pick if kind in ('TRIFECTA','EXACTA') else sorted(pick)))


def expand(kind, method, s, entries):
    n = KINDS[kind]
    stock = Counter(e['frame' if kind==FRAME else 'horse'] for e in entries)
    def group(k):
        a = s[k]
        check(type(a)==list and 1<=len(a)<=18 and all(type(i)==int and i in stock for i in a))
        return a
    if method in ('NORMAL','BOX'):
        a = group('horses')
        if method=='NORMAL':
            check(len(a)==n)
            options=[a]
        else:
            options=it.permutations(a,n)
    elif method=='FORMATION':
        options=it.product(*(group(k) for k in ['first','second','third'][:n]))
    else:
        axis=group('axis')
        check(method in ('AXIS_1','AXIS_2') and len(axis)==int(method[-1])<n)
        options=(axis+list(p) for p in it.permutations(group('partners'),n-len(axis)))
        if s.get('multi') is True:
            options=it.chain.from_iterable(map(it.permutations,options))
    picks=sorted({key(kind,p) for p in options if Counter(p)<=stock})
    check(picks,'有効な買い目がありません')
    return picks


def buy(db,b):
    check(set(b)==set('request_id race_id bet_type bet_method selection unit_amount prediction_reason'.split()))
    rid,k,m,s,u,reason=(b[i] for i in 'race_id bet_type bet_method selection unit_amount prediction_reason'.split())
    req=str(uuid.UUID(str(b['request_id'])))
    check(type(u)==int and 0<u<=10**10 and u%100==0 and type(reason)==str and 0<len(reason)<=500 and type(s)==dict)
    values=(rid,k,m,json.dumps(s,sort_keys=True),u,reason)
    with db:
        db.execute('BEGIN IMMEDIATE')
        old=db.execute('SELECT race,kind,method,choice,unit,reason,id FROM bets WHERE request=?',(req,)).fetchone()
        if old:
            check(tuple(old)[:-1]==values,'同じIDで内容が異なります')
            return old['id']
        picks=expand(k,m,s,rows(db,'SELECT * FROM race_entries WHERE race=?',rid))
        total=u*len(picks)
        bid=db.execute('INSERT INTO bets(race,kind,method,choice,unit,reason,total,request,agent) VALUES(?,?,?,?,?,?,?,?,1)',(*values,total,req)).lastrowid
        db.executemany('INSERT INTO bet_details(bet,pick,amount) VALUES(?,?,?)',[(bid,p,u) for p in picks])
        db.execute('INSERT INTO balance_transactions(amount,bet) VALUES(?,?)',(-total,bid))
        return bid


def settle(db,rid,rates,url,refunds=(),cancel=False):
    with db:
        db.execute('BEGIN IMMEDIATE')
        race=db.execute('SELECT * FROM races WHERE id=? AND status=? AND (start<=unixepoch() OR ?)',(rid,'予定',cancel)).fetchone()
        check(race,'確定済み、未発走または対象外')
        details=rows(db,'SELECT d.*,b.kind FROM bet_details d JOIN bets b ON b.id=d.bet WHERE race=?',rid)
        for (k,p),rate in rates.items():
            check(k in KINDS and type(rate)==int and rate>0)
            db.execute('INSERT INTO payouts VALUES(?,?,?,?)',(rid,k,p,rate))
        for d in details:
            pair=d['kind'],d['pick']
            back=cancel or pair in refunds
            check(back or any(t==pair[0] for t,p in rates),'払戻表が未確定')
            paid=0 if back else rates.get(pair,0)*(d['amount']//100)
            refund=d['amount'] if back else 0
            sid=db.execute('INSERT INTO settlements(detail,state,paid,refund) VALUES(?,?,?,?)',(d['id'],'返還' if back else '的中' if paid else '不的中',paid,refund)).lastrowid
            db.execute('INSERT INTO balance_transactions(amount,settlement) VALUES(?,?)',(paid+refund,sid))
        db.execute('UPDATE races SET status=?,source=? WHERE id=?',('中止' if cancel else '確定',url,rid))


def snapshot(db):
    races=rows(db,'SELECT * FROM races ORDER BY start DESC')
    bets=rows(db,'SELECT * FROM bets ORDER BY id DESC')
    details=rows(db,'SELECT d.*,state,paid,refund FROM bet_details d LEFT JOIN settlements s ON s.detail=d.id')
    for b in bets:
        b['details']=[d for d in details if d['bet']==b['id']]
    done=[d for d in details if d['state']]
    stake=sum(d['amount'] for d in done)
    returned=sum(d['paid']+d['refund'] for d in done)
    valid=[d for d in done if not d['refund']]
    wins=[d for d in valid if d['paid']]
    def pct(a,b):
        return round(100*a/b,1) if b else None
    stats=dict(balance=balance(db),profit=returned-stake,roi=pct(returned,stake),hit=pct(len(wins),len(valid)),
               betHit=pct(len({x['bet'] for x in wins}),len({x['bet'] for x in valid})),refund=sum(d['refund'] for d in done))
    return dict(races=races,bets=bets,stats=stats,history=rows(db,'SELECT created,10000+sum(amount) OVER(ORDER BY id) AS value FROM balance_transactions ORDER BY id'))
