"""ローカル検証用。公開台帳とは別のDBを使用する。"""
import hmac
import os
import sqlite3
from flask import Flask, abort, g, request, send_from_directory
from core import connect, snapshot, rows, buy, settle, key, check, KINDS
from jra import BASE, official_settle, card, fetch
import re

app=Flask(__name__,static_folder=None)
app.config.update(MAX_CONTENT_LENGTH=32768,DB='local.db')


def db():
    if 'conn' not in g:
        g.conn=connect(app.config['DB'])
    return g.conn


@app.teardown_appcontext
def close(error):
    if 'conn' in g:
        g.conn.close()


def authorize(role):
    token=os.getenv(role,'')
    if not token or os.getenv('BET_TOKEN')==os.getenv('RESULT_TOKEN') or not hmac.compare_digest(request.headers.get('Authorization','').encode(),('Bearer '+token).encode()):
        abort(403)


@app.errorhandler(ValueError)
@app.errorhandler(KeyError)
@app.errorhandler(TypeError)
@app.errorhandler(sqlite3.IntegrityError)
def invalid(e):
    return {'error':str(e) if isinstance(e,(ValueError,sqlite3.IntegrityError)) else '形式が不正です'},400


@app.get('/')
def home():
    return send_from_directory('docs','index.html')


@app.get('/assets/<name>')
def asset(name):
    return send_from_directory('docs/assets',name)


@app.get('/health')
def health():
    return {'ok':True}


@app.get('/data.json')
def data():
    import time
    return dict(snapshot(db()),updated=int(time.time()))


@app.get('/api/balance')
def funds():
    return {'balance':data()['stats']['balance']}


@app.get('/api/statistics')
def stats():
    return data()['stats']


@app.get('/api/races')
def races():
    return data()['races']


@app.get('/api/races/<rid>')
def race(rid):
    r=next((r for r in races() if r['id']==rid),None)
    if not r:
        abort(404)
    return dict(r,entries=rows(db(),'SELECT * FROM race_entries WHERE race=?',rid))


@app.get('/api/bets')
def bets():
    return data()['bets']


@app.get('/api/bets/<int:bid>')
def bet(bid):
    b=next((b for b in bets() if b['id']==bid),None)
    if not b:
        abort(404)
    return b


@app.post('/api/bets')
def create():
    authorize('BET_TOKEN')
    b=request.get_json()
    check(type(b)==dict)
    return dict(bet(buy(db(),b)),**funds())


def official(mode):
    body=request.get_json()
    check(type(body)==dict)
    code=body['code']
    check(re.fullmatch('pw01'+mode.lower()+r'de10(0[1-9]|10)\d{18}/[0-9A-F]{2}',code))
    rid=code[21:29]+'-'+code[9:11]+'-'+code[19:21]
    return rid,fetch(mode,code),BASE+mode+'.html?CNAME='+code


@app.post('/api/races')
def register():
    authorize('RESULT_TOKEN')
    rid,page,_=official('D')
    r,entries=card(page,rid)
    with db():
        db().execute('INSERT INTO races VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',r)
        db().executemany("INSERT INTO race_entries VALUES(?,?,?,'','')",[(rid,n,f) for n,f,_ in entries])
    return race(rid)


@app.post('/api/results')
def result():
    authorize('RESULT_TOKEN')
    rid,page,url=official('S')
    official_settle(db(),rid,page,url)
    return stats()
