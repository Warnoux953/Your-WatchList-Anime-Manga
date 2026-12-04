"""Add the animes that appeared on AniList since the list was built (new series, films, announced titles).

Usage: python3 refresh_new.py DIR [days=100] [--dry]
DIR holds animes.json and info/a*.json (512 rows per shard). Looks at AniList entries that started in the
last `days` days or are announced, with at least MIN_POP AniList users, and for each one:
  - already a row (same name): flag the row (on=1) if it is airing/announced again, so refresh_ongoing checks it;
  - a sequel/prequel/side story of a row: add its names to that row (and count a film), flag the row;
  - otherwise: append a new row (rows are only ever appended, so row numbers never move), with its
    French platforms and summary from JustWatch FR (or AniList's summary in English), and download its
    poster to DIR/../new_posters/<row>.webp. Upload those to the artifact asset store, then run
    set_posters.py to write each asset id into its row (field p).
Run it before refresh_ongoing.py.
"""
import json, os, re, sys, time, html, datetime, unicodedata, urllib.request, urllib.error
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

DIR = sys.argv[1]
DAYS = int(next((a for a in sys.argv[2:] if a.isdigit()), 100))
DRY = '--dry' in sys.argv
MIN_POP, MIN_POP_UP = 1500, 4000              # AniList users who list it (announced titles need more)
PER = 512
OUT_POSTERS = os.path.join(DIR, '..', 'new_posters')
P = os.path.join(DIR, 'animes.json')
rows = json.load(open(P, encoding='utf-8'))
norm = lambda s: re.sub(r'[^0-9a-z぀-ヿ一-鿿]', '', unicodedata.normalize('NFKD', (s or '').lower()))
F = ('id format status episodes nextAiringEpisode{episode} startDate{year month} endDate{year} season '
     'title{romaji english native} synonyms popularity averageScore coverImage{extraLarge large} description(asHtml:false) '
     'relations{edges{relationType node{id format status title{romaji english} synonyms}}}')
Q = ('query($p:Int,$d:FuzzyDateInt,$pop:Int,$st:[MediaStatus]){Page(page:$p,perPage:50){pageInfo{hasNextPage} '
     'media(type:ANIME,isAdult:false,startDate_greater:$d,popularity_greater:$pop,status_in:$st,sort:START_DATE){%s}}}' % F)
SEASON = {'WINTER': 1, 'SPRING': 2, 'SUMMER': 3, 'FALL': 4}
ATTACH = ('SEQUEL', 'PREQUEL', 'PARENT', 'SIDE_STORY', 'SUMMARY', 'COMPILATION')

def gql(var):
    body = json.dumps({"query": Q, "variables": var}).encode()
    for t in range(8):
        try:
            req = urllib.request.Request("https://graphql.anilist.co", data=body, headers={
                "Content-Type": "application/json", "Accept": "application/json", "User-Agent": "Mozilla/5.0"})
            return json.loads(urllib.request.urlopen(req, timeout=40).read())["data"]["Page"]
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get('Retry-After') or 0) if e.code == 429 else 0
            time.sleep(max(wait + 1, 5 + t * 5))
        except Exception:
            time.sleep(5 + t * 5)
    raise SystemExit('AniList unreachable')

def fetch(var):
    out, p = [], 1
    while True:
        pg = gql(dict(var, p=p)); out += pg['media']; time.sleep(2.1)
        if not pg['pageInfo']['hasNextPage'] or p >= 40: return out
        p += 1

since = int((datetime.date.today() - datetime.timedelta(days=DAYS)).strftime('%Y%m%d'))
cand = {a['id']: a for a in fetch({'d': since, 'pop': MIN_POP})}
for a in fetch({'pop': MIN_POP_UP, 'st': ['NOT_YET_RELEASED']}): cand.setdefault(a['id'], a)
cand = sorted(cand.values(), key=lambda a: ((a.get('startDate') or {}).get('year') or 9999,
                                            (a.get('startDate') or {}).get('month') or 99, a['id']))

owner = {}
for k, r in enumerate(rows):
    if r.get('dup') is not None: continue      # a double of another row (dedupe.py, 2026-12-03): its main row takes the new entries
    for n in [r['t']] + r.get('s', []):
        nn = norm(n)
        if nn and nn not in owner: owner[nn] = k

def names(a):
    t = a.get('title') or {}
    return [x for x in [t.get('romaji'), t.get('english'), t.get('native')] + (a.get('synonyms') or []) if x]

def own(a):
    for n in names(a):
        k = owner.get(norm(n))
        if k is not None: return k
    return None

titles = {}                                   # normalized main title -> row, for "Title: something" specials
for k, r in enumerate(rows):
    nt = norm(r['t'])
    if len(nt) >= 8 and r.get('dup') is None: titles.setdefault(nt, k)

def by_prefix(a):                             # the row whose title starts this entry's name (longest wins)
    best = None
    for n in names(a)[:2]:
        nn = norm(n)
        for L in range(len(nn) - 1, 7, -1):
            if nn[:L] in titles:
                if best is None or L > best[0]: best = (L, titles[nn[:L]])
                break
    return best and best[1]

def shares_start(a, r):                       # same first 6 letters as one of the row's names
    ns = [norm(n)[:6] for n in [r['t']] + r.get('s', []) if len(norm(n)) >= 6]
    return any(len(norm(n)) >= 6 and norm(n)[:6] in ns for n in names(a))

def flag(r, a):
    if a.get('status') in ('RELEASING', 'NOT_YET_RELEASED', 'HIATUS'): r['on'] = 1

def aired(a):
    st = a.get('status')
    if st == 'NOT_YET_RELEASED': return 0
    if st == 'RELEASING' and a.get('nextAiringEpisode'): return a['nextAiringEpisode']['episode'] - 1
    return a.get('episodes') or 0

def clean(t):
    t = html.unescape(re.sub(r'<[^>]+>', ' ', t or ''))
    t = re.sub(r'\(Source:[^)]*\)|\[Written by[^\]]*\]|Note:.*$', '', t, flags=re.S | re.I)
    return re.sub(r'\s+', ' ', t).strip()

def intro(t, cap=200):                        # first sentences, up to ~200 characters
    out = ''
    for s in re.split(r'(?<=[.!?…])\s+', t):
        if out and len(out) + 1 + len(s) > cap: break
        out = (out + ' ' + s).strip()
        if len(out) >= cap * 0.6: break
    if len(out) > cap + 60:
        cut = out.rfind(',', 0, cap)
        out = (out[:cut] if cut > 80 else out[:cap].rsplit(' ', 1)[0]) + '…'
    return out

import refresh_platforms_lib as jw          # JustWatch FR search shared with refresh_platforms.py

stats = {'known': 0, 'flagged': 0, 'attached': 0, 'new': 0}
new_info, posters, report = {}, {}, []
for a in cand:
    if a.get('format') == 'MUSIC' or re.search(r'\b(PV|CM|Trailer|Teaser)\b', ' '.join(names(a)[:2])): continue
    k = own(a)
    if k is not None:
        stats['known'] += 1
        before = rows[k].get('on')
        flag(rows[k], a)
        if rows[k].get('on') != before: stats['flagged'] += 1; report.append(('flag', a['title']['romaji'], rows[k]['t']))
        continue
    link = None
    for e in (a.get('relations') or {}).get('edges') or []:
        if e['relationType'] in ATTACH:
            k = own(e['node'])
            if k is not None and (e['relationType'] in ('SEQUEL', 'PREQUEL') or shares_start(a, rows[k])):
                link = k; break
    if link is None and a.get('format') in (None, 'MOVIE', 'OVA', 'SPECIAL', 'ONA', 'TV_SHORT'):
        link = by_prefix(a)                   # e.g. "One Piece Film: X" with no relation filled in yet
    if link is not None:
        r = rows[link]; stats['attached'] += 1
        for n in names(a)[:2] + (a.get('synonyms') or [])[:3]:
            if norm(n) and norm(n) not in owner:
                r.setdefault('s', []).append(n); owner[norm(n)] = link
        c = list(r.get('c') or [0, 0, 0]); f = a.get('format')
        if f == 'MOVIE': c[1] += 1
        elif f in ('OVA', 'SPECIAL') or (f == 'ONA' and c[0] == 0): c[2] += 1
        r['c'] = c; flag(r, a)
        report.append(('attach', a['title']['romaji'], r['t']))
        continue
    # a new anime
    t = a['title']['romaji']; f = a.get('format'); sd = a.get('startDate') or {}
    eps = a.get('episodes')
    series = f in ('TV', 'TV_SHORT') or (f == 'ONA' and (eps is None or eps >= 6))
    r = {'t': t, 'n': 10 if a['popularity'] >= 50000 else 8 if a['popularity'] >= 10000 else 5,
         's': list(dict.fromkeys(n for n in names(a) if n != t))}
    if sd.get('year'): r['y'] = r['y2'] = sd['year']
    if series:
        r['c'] = [1, 0, 0]
        if aired(a): r['e'] = aired(a)
    else:
        r['c'] = [0, 1, 0] if f == 'MOVIE' else [0, 0, 1]
    if a.get('averageScore'): r['sc'] = round(a['averageScore'] / 10, 1)
    if sd.get('year'):
        r['d1'] = [sd['year']] + ([SEASON[a['season']]] if a.get('season') in SEASON else [])
    st = a.get('status')
    if st == 'FINISHED':
        r['d2'] = [(a.get('endDate') or {}).get('year') or sd.get('year')] if sd.get('year') else None
        if not r['d2']: r.pop('d2')
    elif st in ('RELEASING', 'HIATUS'): r['st2'] = 'on'; r['on'] = 1
    elif st == 'NOT_YET_RELEASED': r['st2'] = 'up'; r['on'] = 1
    elif st == 'CANCELLED': continue
    r['al'] = a['id']
    k = len(rows); rows.append(r); stats['new'] += 1
    for n in [t] + r['s']:
        if norm(n) and norm(n) not in owner: owner[norm(n)] = k
    # info: French platforms + summary from JustWatch, else AniList's summary
    e = {}
    if not DRY:
        node = jw.find(r)
        if node:
            e['w'] = jw.offers(node); e['fr'] = 1
            fd = clean((node.get('content') or {}).get('shortDescription'))
            if fd: e['d'] = intro(fd); e['f'] = fd[:2500] if len(fd) > len(e['d']) else None
        if not e.get('d'):
            ed = clean(a.get('description'))
            if ed: e['d'] = intro(ed); e['f'] = ed[:2500] if len(ed) > len(e['d']) else None; e['en'] = 1
        e = {x: v for x, v in e.items() if v is not None}
        new_info[k] = e
        ci = a.get('coverImage') or {}
        u = ci.get('extraLarge') or ci.get('large')     # extraLarge is about 460 px wide, large only 230
        if u and u.startswith('https://'): posters[k] = u
    report.append(('new', t, str(f) + ' ' + str(st) + ' ' + str(sd.get('year')) + ' pop ' + str(a['popularity'])))

for x in report: print(*x, sep=' | ')
print(len(cand), 'AniList entries;', stats)
if DRY: raise SystemExit

# posters: 420x595 webp (sharp on phones), uploaded afterwards by Claude to the asset store
if posters and os.environ.get('SITE'):
    json.dump(posters, open(os.path.join(DIR, '..', 'new_posters.json'), 'w'))
elif posters:
    from PIL import Image
    import io
    os.makedirs(OUT_POSTERS, exist_ok=True)
    for k, u in posters.items():
        try:
            raw = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
            im = Image.open(io.BytesIO(raw)).convert('RGB')
            w, h = im.size; tw = min(w, round(h * 420 / 595)); th = min(h, round(w * 595 / 420))
            im = im.crop(((w - tw) // 2, (h - th) // 2, (w - tw) // 2 + tw, (h - th) // 2 + th)).resize((420, 595), Image.LANCZOS)
            im.save(os.path.join(OUT_POSTERS, f'a{k}.webp'), quality=82, method=6)
        except Exception as ex:
            print('poster failed', k, ex)

for s in sorted({k // PER for k in new_info}):
    p = os.path.join(DIR, 'info', f'a{s}.json')
    shard = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
    for k, e in new_info.items():
        if k // PER == s and e: shard[str(k)] = e
    json.dump(shard, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

with open(P, 'w', encoding='utf-8') as fo:
    fo.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in rows) + "\n]\n")
print('posters to upload:', len(os.listdir(OUT_POSTERS)) if os.path.isdir(OUT_POSTERS) else 0)

# the page loads animes-core.json and, for search only, animes-names.json: keep them in step
try:
    import split_db; split_db.main(DIR)
except ImportError:
    print("split_db.py missing next to this script: run it before publishing")
