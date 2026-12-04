"""Refresh the animes that are still airing or announced: episodes, TV seasons, start/end years, status.

Usage: python3 refresh_ongoing.py DIR [max_rows | rows.json]
DIR holds animes.json (rows: t title, s other names, c=[tv seasons, films, others], e episodes,
d1/d2 [year, season?], st2 'on' airing / 'up' announced / 'nx' finished but a sequel is announced,
on=1 to look at). Source: AniList GraphQL (30 requests a minute, so ~2 s a row, ~1 h for ~1,500 rows).
Only rows flagged on/st2 are looked at. Episodes and seasons only ever go up, so a name we fail
to match never removes anything. Rewrites DIR/animes.json in place.
"""
import json, os, re, sys, time, unicodedata, urllib.request, urllib.error

DIR = sys.argv[1]
ARG = sys.argv[2] if len(sys.argv) > 2 else ''
ONLY = set(json.load(open(ARG))) if ARG.endswith('.json') else None   # test: a list of row indices
LIMIT = int(ARG) if ARG.isdigit() else 10 ** 9
P = os.path.join(DIR, 'animes.json')
rows = json.load(open(P, encoding='utf-8'))
norm = lambda s: re.sub(r'[^0-9a-z぀-ヿ一-鿿]', '', unicodedata.normalize('NFKD', (s or '').lower()))
TV = ('TV', 'TV_SHORT')
F = 'id format status episodes nextAiringEpisode{episode} startDate{year} endDate{year} title{romaji english} synonyms'
Q = 'query($q:String){Page(perPage:15){media(search:$q,type:ANIME,isAdult:false){%s relations{edges{relationType node{%s}}}}}}' % (F, F)

owner = {}                                   # normalized name -> row index
for k, r in enumerate(rows):
    for n in [r['t']] + r.get('s', []):
        nn = norm(n)
        if nn and nn not in owner: owner[nn] = k

def names(a):
    return [a['title'].get('romaji'), a['title'].get('english')] + (a.get('synonyms') or [])

def ask(q):
    body = json.dumps({"query": Q, "variables": {"q": q}}).encode()
    for t in range(8):
        try:
            req = urllib.request.Request("https://graphql.anilist.co", data=body, headers={
                "Content-Type": "application/json", "Accept": "application/json", "User-Agent": "Mozilla/5.0"})
            return json.loads(urllib.request.urlopen(req, timeout=30).read())["data"]["Page"]["media"]
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get('Retry-After') or 0) if e.code == 429 else 0
            time.sleep(max(wait + 1, 5 + t * 5))
        except Exception:
            time.sleep(5 + t * 5)
    return None

def aired(a):                                # episodes already out
    st = a.get('status')
    if st == 'NOT_YET_RELEASED': return 0
    if st == 'RELEASING' and a.get('nextAiringEpisode'): return a['nextAiringEpisode']['episode'] - 1
    return a.get('episodes') or 0

def chain(mine, k, base):
    """Add the TV seasons linked by sequel/prequel that are this row's (not another row's)."""
    todo = list(mine.values())
    while todo:
        a = todo.pop()
        for e in (a.get('relations') or {}).get('edges') or []:
            b = e['node']
            if e['relationType'] not in ('SEQUEL', 'PREQUEL') or b['id'] in mine or b.get('format') not in TV: continue
            ns = [norm(n) for n in names(b) if n]
            if any(n in owner and owner[n] != k for n in ns): continue      # belongs to another row
            if any(owner.get(n) == k or n.startswith(base) for n in ns):
                mine[b['id']] = b; todo.append(b)

todo = [k for k, r in enumerate(rows) if (r.get('on') or r.get('st2') in ('on', 'up', 'nx'))
        and (ONLY is None or k in ONLY)][:LIMIT]
changed = reached = 0
for i, k in enumerate(todo):
    r = rows[k]; tv = (r.get('c') or [0])[0] > 0
    res = ask(r['t'])
    time.sleep(2.1)                          # AniList allows 30 requests a minute
    if res is None: continue
    reached += 1
    mine = {a['id']: a for a in res if any(owner.get(norm(n)) == k for n in names(a) if n)}
    chain(mine, k, norm(r['t']))
    es = [a for a in mine.values() if a.get('format') in (TV + ('ONA',) if tv else TV + ('ONA', 'OVA', 'MOVIE', 'SPECIAL'))]
    if not es: continue
    before = json.dumps(r, sort_keys=True); was = r.get('st2')
    rel = [a for a in es if a.get('status') != 'NOT_YET_RELEASED']
    if not rel:
        r['st2'] = 'up'; r.pop('d2', None); r['on'] = 1
    else:
        ys = [a['startDate']['year'] for a in rel if (a.get('startDate') or {}).get('year')]
        old = (r.get('d1') or [None])[0]
        if ys and (old is None or min(ys) < old): r['d1'] = [min(ys)]
        if any(a.get('status') in ('RELEASING', 'HIATUS') for a in rel):
            r['st2'] = 'on'; r.pop('d2', None); r['on'] = 1
        elif all(a.get('status') in ('FINISHED', 'CANCELLED') for a in rel):
            ends = [(a.get('endDate') or {}).get('year') or (a.get('startDate') or {}).get('year') for a in rel]
            ends = [y for y in ends if y]
            if ends:
                end = max(ends + [(r.get('d2') or [0])[0]])
                if (r.get('d2') or [None])[0] != end: r['d2'] = [end]
            if len(rel) < len(es):           # finished for now, next season announced
                r['st2'] = 'nx'; r['on'] = 1
            elif ends:
                r.pop('st2', None); r.pop('on', None)
    if tv and (was or r.get('st2')):         # episodes: TV seasons (web series only if there is no TV one);
                                             # only for series airing or announced, not old ones flagged by mistake
        c = list(r.get('c') or [0, 0, 0]); c[0] = max(c[0], len([a for a in rel if a.get('format') in TV])); r['c'] = c
        ep = [a for a in es if a.get('format') in TV]
        if not any(a in rel for a in ep): ep = es
        n = sum(aired(a) for a in ep)
        if n > (r.get('e') or 0): r['e'] = n
    if json.dumps(r, sort_keys=True) != before: changed += 1
    if (i + 1) % 100 == 0: print(i + 1, 'changed', changed, flush=True)

with open(P, 'w', encoding='utf-8') as fo:
    fo.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in rows) + "\n]\n")
print('looked at', len(todo), 'reached', reached, 'changed', changed)

# the page loads animes-core.json and, for search only, animes-names.json: keep them in step
try:
    import split_db; split_db.main(DIR)
except ImportError:
    print("split_db.py missing next to this script: run it before publishing")
