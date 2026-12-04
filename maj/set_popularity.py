"""Popularity rank of each anime, used by the page to list well-known titles first in search.

  python3 set_popularity.py DIR [CACHE_DIR]

Reads the most popular animes on AniList (POPULARITY_DESC, 100 pages of 50 = 5000 entries, AniList's limit, one request
every 2.1 s, about 5 minutes), matches each entry to a row of DIR/animes.json (AniList id for rows added
by refresh_new, else romaji / English / native title, else a synonym) and stores pr = best rank among the
entries of that row (seasons of a series share one row). Rows not in the list lose pr.
CACHE_DIR keeps the pages (default DIR/../pop) so a second run does not ask again the same day.
"""
import json, os, re, sys, time, unicodedata, urllib.error, urllib.request

DIR = sys.argv[1]
CACHE = sys.argv[2] if len(sys.argv) > 2 else os.path.join(DIR, '..', 'pop')
P = os.path.join(DIR, 'animes.json')
PAGES = 100   # AniList serves at most 5000 entries for one query
Q = "query($p:Int){Page(page:$p,perPage:50){pageInfo{hasNextPage} media(type:ANIME,sort:POPULARITY_DESC){id popularity title{romaji english native} synonyms}}}"
norm = lambda s: re.sub(r'[^0-9a-z぀-ヿ一-鿿]', '', unicodedata.normalize('NFKD', (s or '').lower()))
os.makedirs(CACHE, exist_ok=True)
day = time.strftime('%Y%m%d')


def page(p):
    fn = os.path.join(CACHE, f'{day}-{p}.json')
    if os.path.exists(fn):
        return json.load(open(fn))
    for a in range(6):
        try:
            req = urllib.request.Request('https://graphql.anilist.co',
                                         data=json.dumps({"query": Q, "variables": {"p": p}}).encode(),
                                         headers={'Content-Type': 'application/json', 'User-Agent': 'watchlist-builder/1.0'})
            d = json.load(urllib.request.urlopen(req, timeout=40))
            json.dump(d, open(fn, 'w'))
            time.sleep(2.1)
            return d
        except urllib.error.HTTPError as e:
            if e.code == 400:
                return None                      # past the last page AniList serves
            print('retry', p, e, flush=True)
            time.sleep(10 * (a + 1))
        except Exception as e:
            print('retry', p, e, flush=True)
            time.sleep(10 * (a + 1))
    return None


entries = []
for p in range(1, PAGES + 1):
    d = page(p)
    if not d:
        break
    entries += d['data']['Page']['media']
    if not d['data']['Page']['pageInfo']['hasNextPage']:
        break
if len(entries) < 2000:
    sys.exit(f'only {len(entries)} AniList entries: popularity left as it was')

rows = json.load(open(P, encoding='utf-8'))
main, alt, by_al = {}, {}, {}
for k, r in enumerate(rows):
    main.setdefault(norm(r['t']), k)
    if r.get('al'):
        by_al[r['al']] = k
for k, r in enumerate(rows):
    for n in r.get('s') or []:
        nn = norm(n)
        if len(nn) >= 3:
            alt.setdefault(nn, k)


def row_of(m):
    if m['id'] in by_al:
        return by_al[m['id']]
    t = m['title']
    names = [t.get('romaji'), t.get('english'), t.get('native')]
    for table in (main, alt):
        for n in names:
            k = table.get(norm(n))
            if k is not None:
                return k
    for n in m.get('synonyms') or []:
        nn = norm(n)
        if len(nn) >= 4 and nn in alt:
            return alt[nn]
    return None


pr, hit = {}, 0
for rank, m in enumerate(entries, 1):
    k = row_of(m)
    if k is None:
        continue
    hit += 1
    if k not in pr:
        pr[k] = rank
changed = 0
for k, r in enumerate(rows):
    v = pr.get(k)
    if r.get('pr') != v:
        changed += 1
        if v is None:
            r.pop('pr', None)
        else:
            r['pr'] = v
with open(P, 'w', encoding='utf-8') as fo:
    fo.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in rows) + "\n]\n")
print('AniList entries', len(entries), 'matched', hit, 'rows ranked', len(pr), 'changed', changed)

# the page loads animes-core.json and, for search only, animes-names.json: keep them in step
try:
    import split_db; split_db.main(DIR)
except ImportError:
    print("split_db.py missing next to this script: run it before publishing")
