"""Start date of the announced next season of each series, for "Attente d'une suite".

Usage: python3 build_next.py DIR
Reads DIR/animes.json, asks AniList (graphql.anilist.co, keyless) for the TV / TV short / web series not released yet
(status NOT_YET_RELEASED, most popular first, at most 2,500), matches each one to a row (AniList id of rows added by
refresh_new, else its titles, else its synonyms, else the titles of the season it follows: PREQUEL / PARENT),
and writes DIR/next.json = {row: [year, month, day]} (0 = not known yet), keeping the earliest date per row.
"""
import json, os, re, sys, time, unicodedata, urllib.error, urllib.request

DIR = sys.argv[1]
P = os.path.join(DIR, 'animes.json')
OUT = os.path.join(DIR, 'next.json')
norm = lambda s: re.sub(r'[^0-9a-z぀-ヿ一-鿿]', '', unicodedata.normalize('NFKD', (s or '').lower()))
T = 'id format isAdult title{romaji english native} synonyms'
Q = ('query($p:Int){Page(page:$p,perPage:50){pageInfo{hasNextPage} media(type:ANIME,status:NOT_YET_RELEASED,'
     'format_in:[TV,TV_SHORT,ONA],sort:POPULARITY_DESC){%s startDate{year month day} '
     'relations{edges{relationType node{%s}}}}}}') % (T, T)


def ask(p):
    body = json.dumps({"query": Q, "variables": {"p": p}}).encode()
    for t in range(6):
        try:
            req = urllib.request.Request('https://graphql.anilist.co', data=body, headers={
                'Content-Type': 'application/json', 'Accept': 'application/json', 'User-Agent': 'watchlist-builder/1.0'})
            return json.load(urllib.request.urlopen(req, timeout=40))['data']['Page']
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get('Retry-After') or 0) if e.code == 429 else 0
            print('retry', p, e, flush=True); time.sleep(max(wait, 10 * (t + 1)))
        except Exception as e:
            print('retry', p, e, flush=True); time.sleep(10 * (t + 1))
    return None


rows = json.load(open(P, encoding='utf-8'))
main, alt, by_al = {}, {}, {}
for k, r in enumerate(rows):
    if norm(r['t']):
        main.setdefault(norm(r['t']), k)
    if r.get('al'):
        by_al[r['al']] = k
for k, r in enumerate(rows):
    for n in r.get('s') or []:
        nn = norm(n)
        if len(nn) >= 3:
            alt.setdefault(nn, k)


def own(m):
    k = by_al.get(m['id'])
    if k is not None:
        return k
    t = m.get('title') or {}
    for table in (main, alt):
        for n in (t.get('romaji'), t.get('english'), t.get('native')):
            k = table.get(norm(n)) if norm(n) else None
            if k is not None:
                return k
    for n in m.get('synonyms') or []:
        nn = norm(n)
        if len(nn) >= 4 and nn in alt:
            return alt[nn]
    return None


def row_of(m):
    k = own(m)
    if k is None:                                    # a later season: the row of the one it follows
        for e in (m.get('relations') or {}).get('edges') or []:
            if e['relationType'] in ('PREQUEL', 'PARENT'):
                k = own(e['node'])
                if k is not None:
                    break
    return k


key = lambda d: (d[0] or 9999, d[1] or 13, d[2] or 32)
out, seen, p = {}, 0, 1
while p <= 50:
    d = ask(p)
    if d is None:
        sys.exit('AniList unreachable: next.json left as it was')
    for m in d['media']:
        seen += 1
        if m.get('isAdult'):
            continue
        k = row_of(m)
        if k is None:
            continue
        s = m.get('startDate') or {}
        v = [s.get('year') or 0, s.get('month') or 0, s.get('day') or 0]
        cur = out.get(str(k))
        if cur is None or key(v) < key(cur):
            out[str(k)] = v
    if not d['pageInfo']['hasNextPage']:
        break
    p += 1; time.sleep(2.2)                          # AniList: 30 requests a minute

if seen < 200:
    sys.exit(f'only {seen} announced series found: next.json left as it was')
json.dump(out, open(OUT, 'w'), separators=(',', ':'))
print('announced', seen, 'rows', len(out))
