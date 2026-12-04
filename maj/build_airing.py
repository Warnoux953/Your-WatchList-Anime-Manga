"""Next episode of the animes airing now, for the page's release calendar.

Usage: python3 build_airing.py DIR
Reads DIR/animes.json, asks AniList (graphql.anilist.co, keyless) for every episode airing in the next 8 days
(airingSchedules), matches each AniList entry to a row (AniList id of rows added by refresh_new, else its titles,
else its synonyms, else the titles of the season it follows: PREQUEL / PARENT), and writes DIR/airing.json:
  {"at": fetch time (s), "rows": {row: [airingAt (s, Japanese broadcast), episode number in that season,
                                        episodes left after it in that season (-1 unknown)]}}
Only the earliest episode per row is kept. The page repeats it weekly until the next refresh (Mondays).
"""
import json, os, re, sys, time, unicodedata, urllib.error, urllib.request

DIR = sys.argv[1]
P = os.path.join(DIR, 'animes.json')
OUT = os.path.join(DIR, 'airing.json')
norm = lambda s: re.sub(r'[^0-9a-z぀-ヿ一-鿿]', '', unicodedata.normalize('NFKD', (s or '').lower()))
T = 'id format episodes isAdult title{romaji english native} synonyms'
Q = ('query($p:Int,$a:Int,$b:Int){Page(page:$p,perPage:50){pageInfo{hasNextPage} '
     'airingSchedules(airingAt_greater:$a,airingAt_lesser:$b,sort:TIME){airingAt episode media{%s '
     'relations{edges{relationType node{%s}}}}}}}') % (T, T)


def ask(p, a, b):
    body = json.dumps({"query": Q, "variables": {"p": p, "a": a, "b": b}}).encode()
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


now = int(time.time())
a, b = now - 1, now + 8 * 86400
out, seen, miss, p = {}, 0, [], 1
while True:
    d = ask(p, a, b)
    if d is None:
        sys.exit('AniList unreachable: airing.json left as it was')
    for s in d['airingSchedules']:
        m = s['media']; seen += 1
        if m.get('isAdult') or m.get('format') not in ('TV', 'TV_SHORT', 'ONA'):
            continue
        k = row_of(m)
        if k is None:
            miss.append((m.get('title') or {}).get('romaji')); continue
        left = (m['episodes'] - s['episode']) if m.get('episodes') else -1
        cur = out.get(str(k))
        if cur is None or s['airingAt'] < cur[0]:
            out[str(k)] = [s['airingAt'], s['episode'], left]
    if not d['pageInfo']['hasNextPage']:
        break
    p += 1; time.sleep(2.2)                          # AniList: 30 requests a minute

if seen < 50:
    sys.exit(f'only {seen} episodes found: airing.json left as it was')
json.dump({"at": now, "rows": out}, open(OUT, 'w'), separators=(',', ':'))
print('episodes', seen, 'rows', len(out), 'unmatched', len(miss), '(', ', '.join(m for m in miss[:15] if m), ')')
