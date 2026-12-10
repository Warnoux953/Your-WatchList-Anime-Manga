"""Explore the MangaBaka SQLite dump: tables, columns, sample rows, counts. usage: explore.py DB OUTDIR"""
import sqlite3,sys,json,os
db,out=sys.argv[1],sys.argv[2];os.makedirs(out,exist_ok=True)
c=sqlite3.connect(db);r=[]
for (name,sql) in c.execute("select name,sql from sqlite_master where type in('table','view')"):
  n=c.execute(f'select count(*) from "{name}"').fetchone()[0]
  r.append(f'== {name} ({n})\n{sql}')
  cur=c.execute(f'select * from "{name}" limit 3');cols=[d[0] for d in cur.description]
  for row in cur.fetchall():
    r.append(json.dumps({k:(v[:400] if isinstance(v,str) else v) for k,v in zip(cols,row) if not isinstance(v,bytes)},ensure_ascii=False))
  for col in cols:
    if col in('type','series_type','content_rating','status','state','source','media_type','kind','is_adult','country_of_origin'):
      r.append(f'  {col}: '+json.dumps(c.execute(f'select "{col}",count(*) from "{name}" group by 1 order by 2 desc limit 30').fetchall(),ensure_ascii=False))
open(os.path.join(out,'schema.txt'),'w').write('\n'.join(r))
