PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS agents(id INTEGER PRIMARY KEY,name TEXT,initial INTEGER CHECK(initial>=0));
INSERT OR IGNORE INTO agents VALUES(1,'近走モデル v1',10000);
CREATE TABLE IF NOT EXISTS races(id TEXT PRIMARY KEY,day TEXT,course TEXT,num INTEGER,name TEXT,grade TEXT,distance INTEGER,surface TEXT,start INTEGER,cutoff INTEGER CHECK(cutoff<start),status TEXT,source TEXT,UNIQUE(day,course,num));
CREATE TABLE IF NOT EXISTS race_entries(race TEXT REFERENCES races,horse INTEGER,frame INTEGER,name TEXT,form TEXT,PRIMARY KEY(race,horse));
CREATE TABLE IF NOT EXISTS bets(id INTEGER PRIMARY KEY,race TEXT REFERENCES races,agent INTEGER REFERENCES agents,kind TEXT,method TEXT,choice TEXT,unit INTEGER CHECK(unit>0 AND unit%100=0),total INTEGER,reason TEXT,request TEXT UNIQUE,created INTEGER DEFAULT (unixepoch()));
CREATE TABLE IF NOT EXISTS bet_details(id INTEGER PRIMARY KEY,bet INTEGER REFERENCES bets,pick TEXT,amount INTEGER,UNIQUE(bet,pick));
CREATE TABLE IF NOT EXISTS payouts(race TEXT REFERENCES races,kind TEXT,pick TEXT,rate INTEGER,PRIMARY KEY(race,kind,pick));
CREATE TABLE IF NOT EXISTS settlements(id INTEGER PRIMARY KEY,detail INTEGER UNIQUE REFERENCES bet_details,state TEXT,paid INTEGER,refund INTEGER,created INTEGER DEFAULT (unixepoch()));
CREATE TABLE IF NOT EXISTS balance_transactions(id INTEGER PRIMARY KEY,amount INTEGER,bet INTEGER UNIQUE REFERENCES bets,settlement INTEGER UNIQUE REFERENCES settlements,created INTEGER DEFAULT (unixepoch()),CHECK((bet IS NULL)<>(settlement IS NULL)));
CREATE TRIGGER IF NOT EXISTS guard BEFORE INSERT ON bets BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM races WHERE id=new.race AND status='予定' AND cutoff>unixepoch()) OR new.created<>unixepoch() THEN RAISE(ABORT,'締切済み') END;
 SELECT CASE WHEN new.total<=0 OR new.total>(SELECT initial FROM agents WHERE id=1)+coalesce((SELECT sum(amount) FROM balance_transactions),0) THEN RAISE(ABORT,'残高不足') END;
END;
