import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from core import *
from app import app
from demo import example


class Racing(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file=tmp.name+'/test.db'
        self.db=d=connect(self.file)
        self.addCleanup(d.close)
        d.execute("INSERT INTO races VALUES('r','day','東京',11,'仮',null,1600,'芝',unixepoch()+1000,unixepoch()+940,'予定',null)")
        d.executemany("INSERT INTO race_entries VALUES('r',?,?,'','')",[(x,(x+1)//2) for x in range(1,11)])
        d.commit()
        self.b=dict(request_id=str(uuid.uuid4()),race_id='r',bet_type='WIN',bet_method='NORMAL',selection={'horses':[2]},unit_amount=200,prediction_reason='試験')

    def test_flow(self):
        entries=rows(self.db,'select * from race_entries')
        self.assertEqual(len(expand('TRIO','AXIS_2',dict(axis=[2,7],partners=[1,3,4,5,6,8,9,10]),entries)),8)
        self.assertEqual(len(expand('TRIO','BOX',dict(horses=[1,2,3,4]),entries)),4)
        self.assertEqual(expand('EXACTA','FORMATION',dict(first=[2],second=[1,2]),entries),['2-1'])
        self.assertEqual(expand(FRAME,'NORMAL',dict(horses=[1,1]),entries),['1-1'])

    def test_idempotent(self):
        self.assertEqual(buy(self.db,self.b),buy(self.db,self.b))
        self.assertEqual(balance(self.db),9800)
        with self.assertRaises(ValueError):
            buy(self.db,dict(self.b,unit_amount=500))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute('DELETE FROM bets')

    def test_cutoff(self):
        self.db.execute('UPDATE races SET cutoff=unixepoch()')
        self.db.commit()
        with self.assertRaises(sqlite3.IntegrityError):
            buy(self.db,self.b)

    def test_bad(self):
        for change in [dict(unit_amount=150),dict(unit_amount=-100),dict(created=1),dict(selection={'horses':[11]})]:
            with self.assertRaises(ValueError):
                buy(self.db,dict(self.b,**change))

    def test_concurrent(self):
        def run(i):
            d=connect(self.file)
            try:
                buy(d,dict(self.b,request_id=str(uuid.uuid4()),unit_amount=6000))
                return 1
            except sqlite3.IntegrityError:
                return 0
            finally:
                d.close()
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(run,range(2))),1)
        self.assertEqual(balance(self.db),4000)

    def test_payout(self):
        buy(self.db,self.b)
        self.db.create_function('unixepoch',0,lambda:2000000000)
        with self.assertRaises(ValueError):
            settle(self.db,'r',{},'')
        settle(self.db,'r',{('WIN','2'):490,('WIN','3'):250},'')
        self.assertEqual(balance(self.db),10780)
        with self.assertRaises(ValueError):
            settle(self.db,'r',{},'',cancel=True)

    def test_cancel(self):
        buy(self.db,self.b)
        settle(self.db,'r',{},'',cancel=True)
        self.assertEqual(balance(self.db),10000)
        self.assertIsNone(snapshot(self.db)['stats']['hit'])

    def test_demo(self):
        self.assertEqual(example()['stats']['balance'],10460)

    def test_auth(self):
        with patch.dict(app.config,DB=self.file),patch.dict(os.environ,BET_TOKEN='a',RESULT_TOKEN='b'):
            c=app.test_client()
            self.assertEqual(c.post('/api/bets',json=self.b).status_code,403)
            auth={'Authorization':'Bearer a'}
            self.assertEqual(c.post('/api/results',headers=auth,json={}).status_code,403)
            self.assertEqual(c.post('/api/bets',headers=auth,json=self.b).json['balance'],9800)
            self.assertEqual(c.get('/api/statistics').json['profit'],0)
