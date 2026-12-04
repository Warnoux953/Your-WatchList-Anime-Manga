"""Refresh the French streaming platforms of every anime, in place.

Usage: python3 refresh_platforms.py DIR
DIR holds the published files of Ma Watchlist: animes.json and info/a*.json (512 rows per shard).
The platform list (w), the France flag (fr) and, for an anime no French platform has, its offers abroad with VF or VOSTFR
(wx, for a VPN; the owner 2026-12-03) change; a row that only had an English summary gets JustWatch's French one (iv + 1).
Also sets the number of seasons to show (field ss in animes.json) from Wikidata and the seasons the
French platforms list (see season_count in the lib).
Source: JustWatch France GraphQL (apis.justwatch.com), keyless, ~20 minutes for all titles; Wikidata.
Needs refresh_platforms_lib.py next to it.
"""
import json, os, re, sys, threading, time, unicodedata, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import refresh_platforms_lib as jw

DIR = sys.argv[1]
PER = 512
P = os.path.join(DIR, 'animes.json')
rows = json.load(open(P, encoding='utf-8'))
norm = lambda s: re.sub(r'[^0-9a-z぀-ヿ一-鿿]', '', unicodedata.normalize('NFKD', (s or '').lower()))

found, seasons, titles = {}, {}, {}
lock = threading.Lock()
def job(k):
    n = jw.find(rows[k])
    if n is False: return                    # JustWatch not reached: keep what we had
    offs = jw.offers(n) if n else None
    ab = jw.abroad(n) if n and not offs else None     # no French platform: the countries with VF or VOSTFR (VPN)
    with lock:
        # n None: reached, title not on JustWatch; only the summary of the node is kept
        found[k] = ({'content': {'shortDescription': (n.get('content') or {}).get('shortDescription')}} if n else None, offs, ab)
        seasons[k] = jw.jw_seasons(n, rows[k]) if n else (0, 0)
        if n: titles[k] = (n.get('content') or {}).get('title')

# on GitHub (SITE): one at a time, the rows that change first (new animes, airing, announced, recent), then a seventh of
# the others in turn; it stops when JustWatch says « too many requests », the rows not reached keep what they had
order = range(len(rows))
DONEF = os.environ.get('JW_DONE')       # {row: day it was last checked}: the rows checked longest ago go first
done = json.load(open(DONEF)) if DONEF and os.path.exists(DONEF) else {}
today = int(time.time() // 86400)
if os.environ.get('SITE'):
    yr = time.gmtime().tm_year
    hot = lambda r: r.get('st2') in ('on', 'up', 'nx') or ((r.get('d1') or [0])[0] or 0) >= yr - 1
    # never checked first, then by age; new, airing, announced and recent animes count 7 times older (checked ~weekly)
    age = lambda k: (today - done[str(k)]) * (7 if hot(rows[k]) else 1) if str(k) in done else 10 ** 6
    order = sorted((k for k in range(len(rows)) if rows[k].get('dup') is None),
                   key=lambda k: (-age(k), rows[k].get('pr') or 10 ** 9, k))
def go(k):
    if jw.BLOCKED: return
    job(k)
with cf.ThreadPoolExecutor(1 if os.environ.get('SITE') else 10) as ex:
    for i, _ in enumerate(ex.map(go, order)):
        if (i + 1) % 500 == 0: print(time.strftime("%H:%M:%S"), i + 1, sum(1 for v in found.values() if v[1]), flush=True)

changed = 0
for s in range(0, len(rows), PER):
    p = os.path.join(DIR, 'info', f'a{s // PER}.json')
    shard = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
    for k in range(s, min(s + PER, len(rows))):
        if k not in found: continue          # not reached this time: keep what we had
        e = shard.get(str(k), {})
        n, offs, ab = found[k]
        # platforms (w, fr), offers abroad (wx) and the French summary of rows that only had an English one (lib.update_info)
        if jw.update_info(e, n, offs, ab): changed += 1
        if e: shard[str(k)] = e
    json.dump(shard, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
if jw.BLOCKED: print('JustWatch: limit reached, the other rows keep their platforms')
if DONEF:
    for k in found: done[str(k)] = today
    json.dump(done, open(DONEF, 'w'), separators=(',', ':'))
    print('checked so far', len(done), 'of', sum(1 for r in rows if r.get('dup') is None), 'rows')
print('reached', len(found), 'in France', sum(1 for v in found.values() if v[1]), 'abroad (VPN)', sum(1 for v in found.values() if v[2]),
      'changed', changed)

json.dump(seasons, open(os.path.join(DIR, '..', 'jw_seasons.json'), 'w'))
json.dump(titles, open(os.path.join(DIR, '..', 'jw_titles.json'), 'w', encoding='utf-8'), ensure_ascii=False)   # French names, for build_frtitles.py
rows = json.load(open(P, encoding='utf-8'))   # fresh copy: another refresh may have written it meanwhile
moved = jw.apply_seasons(rows, seasons, norm)
if moved is None: print('Wikidata not reached: seasons left as they were')
else:
    with open(P, 'w', encoding='utf-8') as fo:
        fo.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in rows) + "\n]\n")
    print('seasons changed', moved)

# the page loads animes-core.json and, for search only, animes-names.json: keep them in step
try:
    import split_db; split_db.main(DIR)
except ImportError:
    print("split_db.py missing next to this script: run it before publishing")
