import json
import time
from pathlib import Path
from core import connect, snapshot
from jra import scan

db=connect()
if Path('ledger.json').exists() and not db.execute('select count(*) from races').fetchone()[0]:
    # 公開台帳を固定した表と列数に従って復元
    state=json.loads(Path('ledger.json').read_text())
    with db:
        db.execute('DROP TRIGGER guard')
        for table in ['races','race_entries','bets','bet_details','payouts','settlements','balance_transactions']:
            count=len(db.execute('PRAGMA table_info('+table+')').fetchall())
            db.executemany('INSERT INTO '+table+' VALUES('+','.join('?'*count)+')',state[table])
    db.close()
    db=connect()
errors=[]
for mode in ['D','S']:
    try:
        scan(db,mode)
    except Exception as e:
        print(mode,type(e).__name__,str(e)[:200])
        errors.append(mode)
data=snapshot(db)
data.update(updated=int(time.time()),errors=errors)
Path('data.json').write_text(json.dumps(data,ensure_ascii=False,indent=1))
state={t:[list(row) for row in db.execute('select * from '+t)] for t in ['races','race_entries','bets','bet_details','payouts','settlements','balance_transactions']}
Path('ledger.json').write_text(json.dumps(state,ensure_ascii=False,indent=1))
