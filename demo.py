import json
import uuid
from pathlib import Path
from core import connect, buy, settle, snapshot

def example():
    db=connect(':memory:')
    for i,rate in enumerate([0,0,490,0,210,0,0,610,0,350,0,None]):
        start=1797134400-((11-i)//2)*604800-(i%2)*3600
        db.create_function('unixepoch',0,lambda:start-3600)
        rid=f'sample-{i}'
        db.execute('INSERT INTO races VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(rid,str(i),['東京','阪神','京都'][i%3],11,'模擬レース '+str(i+1),'GⅡ' if i%2 else '一般',1600 if i%2 else 2000,'芝',start,start-60,'予定',None))
        db.executemany("INSERT INTO race_entries VALUES(?,?,?,'','')",[(rid,h,h) for h in range(1,9)])
        db.commit()
        buy(db,dict(request_id=str(uuid.UUID(int=i)),race_id=rid,bet_type='WIN',bet_method='NORMAL',selection={'horses':[i%7+1]},unit_amount=100,prediction_reason='直近の成績を重視し、評価が最も高い馬を選択した架空例です。'))
        if rate is not None:
            db.create_function('unixepoch',0,lambda:start+1800)
            settle(db,rid,{('WIN',str(i%7+1) if rate else '8'):rate or 300},None)
    return snapshot(db)

if __name__=='__main__':
    Path('sample.json').write_text(json.dumps(example(),ensure_ascii=False))
