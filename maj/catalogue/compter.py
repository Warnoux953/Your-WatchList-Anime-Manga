"""Count the MangaBaka series missing from the site (before any integration). usage: compter.py DB REPO OUTDIR"""
import sqlite3,sys,json,os,re,unicodedata,collections,random
db,R,out=sys.argv[1:4];os.makedirs(out,exist_ok=True)
J=lambda p:json.load(open(os.path.join(R,p),encoding='utf-8'))
c=sqlite3.connect(db)
rep={}
rep['providers']=c.execute('select provider,count(*) from series_sources group by 1 order by 2 desc').fetchall()
merged={r[0] for r in c.execute('select id from series_merged')}
rep['series_in_merged_table']=c.execute('select count(*) from series where id in (select id from series_merged)').fetchone()[0]
# what the site already has
full=J('maj/donnees/full.manga.json');kal={str(e[0]) for e in full};kmal={str(e[1]) for e in full if e[1]}|set(J('mal.json')['m'].keys())
mu=J('maj/donnees/mu_ids.json');kmu={str(v) for v in mu.values()}
def b36(n):
  s='';n=int(n)
  while n:n,r=divmod(n,36);s='0123456789abcdefghijklmnopqrstuvwxyz'[r]+s
  return s
kmu|={b36(v) for v in mu.values()}
def norm(s):
  s=unicodedata.normalize('NFKC',s).lower();s=unicodedata.normalize('NFD',s);s=''.join(ch for ch in s if not unicodedata.combining(ch))
  return re.sub(r'[\W_]+','',s)
rows=J('mangas.json');names=set()
for r in rows:
  for n in [r['t']]+r.get('s',[]):
    k=norm(n)
    if len(k)>=4:names.add(k)
for f in('fr_titles_m.json',):
  try:
    v=J(f);it=v.values() if isinstance(v,dict) else v
    for n in it:
      if isinstance(n,str) and len(norm(n))>=4:names.add(norm(n))
  except Exception as e:print('skip',f,e)
src=collections.defaultdict(dict)
for sid,p,i in c.execute('select series_id,provider,id from series_sources'):src[sid][p]=i
titles=collections.defaultdict(list)
for sid,lang,traits,t in c.execute('select series_id,language,traits,title from series_titles'):titles[sid].append((lang,traits,t))
adult_tag={r[0] for r in c.execute("select id from tags where content_rating in('pornographic','erotica') or lower(name) in('hentai','smut','pornographic','adult')")}
adult_by_tag=collections.Counter()
for sid,tid in c.execute('select series_id,tag_id from series_tags'):
  if tid in adult_tag:adult_by_tag[sid]+=1
stats={r[0]:r[1:] for r in c.execute('select series_id,rating_count,popularity_global_current from series_stats')}
cnt=collections.Counter();new=[];samples=collections.defaultdict(list)
for (sid,typ,cr,status,desc,cover,start,chap,vol,lang) in c.execute('select id,type,content_rating,status,description,cover_raw,published_start_date,total_chapters,final_volume,original_language from series'):
  if sid in merged:cnt['merged_skip']+=1;continue
  cnt['all']+=1;cnt['type:'+typ]+=1
  if cr in('pornographic','erotica'):cnt['adult_rating']+=1;continue
  if adult_by_tag[sid]:cnt['adult_tag']+=1;continue
  s=src[sid]
  if s.get('anilist') in kal or s.get('my_anime_list') in kmal or s.get('mangaupdates') in kmu:cnt['known_by_id:'+typ]+=1;continue
  ts=titles[sid]
  if any(len(norm(t))>=4 and norm(t) in names for _,_,t in ts):cnt['known_by_title:'+typ]+=1;continue
  cnt['new:'+typ]+=1
  if typ in('manga','manhwa','manhua','oel'):
    d={'id':sid,'type':typ,'status':status,'lang':lang}
    new.append(d)
    if desc:cnt['new_with_desc']+=1
    if cover:cnt['new_with_cover']+=1
    if start:cnt['new_with_date']+=1
    if chap or vol:cnt['new_with_ch_or_vol']+=1
    if any(l=='fr' for l,_,_ in ts):cnt['new_with_fr_title']+=1
    if any(l=='en' for l,_,_ in ts):cnt['new_with_en_title']+=1
    if any(l in('ja','ko','zh') for l,_,_ in ts):cnt['new_with_native_title']+=1
    for p in s:cnt['new_src:'+p]+=1
    if set(s)<= {'anime_planet','shikimori'} or not s:cnt['new_only_ap_or_shiki_or_none']+=1
    rc=(stats.get(sid) or (0,0))[0] or 0
    cnt['new_ratings:'+('0' if rc==0 else '1-9' if rc<10 else '10-99' if rc<100 else '100+')]+=1
    y=(start or '')[:4];cnt['new_decade:'+(y[:3]+'0' if y else 'inconnue')]+=1
    cnt['new_status:'+status]+=1
  if len(samples[typ])<12 and random.random()<0.002:
    samples[typ].append([sid,[t for _,_,t in ts[:3]],cr,status,(start or '')[:4],list(s)])
rep['counts']=dict(sorted(cnt.items()));rep['samples']=samples
json.dump(rep,open(os.path.join(out,'compte.json'),'w'),ensure_ascii=False,indent=1)
json.dump([d['id'] for d in new],open(os.path.join(out,'new_ids.json'),'w'))
print(json.dumps(rep['counts'],indent=1))
