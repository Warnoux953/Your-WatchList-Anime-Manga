"""Add ADN from ADN's own catalog (gw.api.animationdigitalnetwork.com/show/catalog, public, ~600 shows) to the
platforms of the rows it has, when JustWatch missed it: a show matches a row when its French or original title
is one of the row's names (or very close) and its first year falls within the row's years (1 year margin).
The ADN offer gets the show's link, vf (1 when ADN lists a French dub, else 0) and vost (1 when ADN lists « vostf », else 0).
usage: python3 add_adn.py DIR [CATALOG.json] [--dry]   (downloads the catalog when no file is given)"""
import difflib, json, os, re, sys, time, unicodedata, urllib.request
DIR = sys.argv[1]
CAT = next((a for a in sys.argv[2:] if a.endswith('.json')), None)
DRY = '--dry' in sys.argv
PER = 512
nm = lambda s: re.sub(r'[^0-9a-z぀-ヿ一-鿿]', '', unicodedata.normalize('NFKD', (s or '').lower()))


def catalog():
    H = {'Accept': 'application/json', 'x-target-distribution': 'fr', 'User-Agent': 'watchlist-builder/1.0'}
    out, off = [], 0
    while True:
        u = f'https://gw.api.animationdigitalnetwork.com/show/catalog?offset={off}&limit=100&maxAgeCategory=18'
        for t in range(4):
            try:
                sh = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=30).read()).get('shows') or []
                break
            except Exception:
                time.sleep(5 + 10 * t)
        else:
            raise SystemExit('ADN catalog not reached: platforms left as they were')
        out += sh
        if len(sh) < 100: return out
        off += 100; time.sleep(0.5)


shows = json.load(open(CAT, encoding='utf-8')) if CAT else catalog()
rows = json.load(open(os.path.join(DIR, 'animes.json'), encoding='utf-8'))
by = {}
for k, r in enumerate(rows):
    for x in [r['t']] + r.get('s', []):
        n = nm(x)
        if len(n) >= 3: by.setdefault(n, set()).add(k)
keys = list(by)


def years(r):
    ys = [y for y in (r.get('y'), r.get('y2'), (r.get('d1') or [None])[0], (r.get('d2') or [None])[0]) if y]
    return (min(ys), max(ys)) if ys else None


hits = {}
for s in shows:
    if not s.get('url', '').startswith('https://animationdigitalnetwork.com/'): continue
    fy = s.get('firstReleaseYear')
    cand = set()
    for t in (s.get('title'), s.get('originalTitle'), s.get('shortTitle')):
        n = nm(t)
        if len(n) < 3: continue
        cand |= by.get(n, set())
        if not cand and len(n) >= 8:
            for m in difflib.get_close_matches(n, keys, n=3, cutoff=0.92): cand |= by[m]
    ok = []
    for k in cand:
        r = rows[k]; c = r.get('c') or [0, 0, 0]
        if (s.get('type') == 'MOV') != (c[0] == 0 and c[1] > 0): continue   # a film only for a film row, a series for a series
        yr = years(r)
        if not fy or not yr or yr[0] - 1 <= fy <= yr[1] + 1: ok.append(k)
    if len(ok) > 1:                           # several rows have this name: keep the one whose main title it is
        tn = {nm(t) for t in (s.get('title'), s.get('originalTitle'), s.get('shortTitle'))}
        ok = [k for k in ok if nm(rows[k]['t']) in tn]
        if len(ok) != 1: continue
    for k in ok:
        vf = 1 if 'vf' in (s.get('languages') or []) else 0
        vo = 1 if any(str(l).lower().startswith('vost') for l in (s.get('languages') or [])) else 0
        prev = hits.get(k)
        hits[k] = [s['url'], max(vf, prev[1]) if prev else vf, s.get('title'), max(vo, prev[3]) if prev else vo]

shards, added, vfset = {}, [], 0
for k, (url, vf, title, vo) in sorted(hits.items()):
    n = k // PER
    if n not in shards:
        p = os.path.join(DIR, 'info', f'a{n}.json')
        shards[n] = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
    e = shards[n].setdefault(str(k), {})
    w = e.setdefault('w', [])
    cur = next((x for x in w if x[0] in ('Anime Digital Network', 'ADN')), None)
    if cur is None:
        w.insert(0, ['Anime Digital Network', url, '', vf, vo]); e['fr'] = 1
        added.append((k, rows[k]['t'], years(rows[k]), (rows[k].get('c') or [])[:2], title, url))
    else:
        if len(cur) < 4 or cur[3] is None:
            while len(cur) < 4: cur.append(None)
            cur[3] = vf; vfset += 1
        if len(cur) < 5 or cur[4] is None:     # VOSTFR from ADN's own list when JustWatch gave no audio languages
            while len(cur) < 5: cur.append(None)
            cur[4] = vo
json.dump({str(k): v[2] for k, v in hits.items()}, open(os.path.join(DIR, '..', 'adn_titles.json'), 'w', encoding='utf-8'), ensure_ascii=False)
print('ADN shows', len(shows), 'rows matched', len(hits), 'ADN added', len(added), 'vf set', vfset)
for x in added: print('  +', *x, sep=' | ')
if not DRY:
    for n, sh in shards.items():
        json.dump(sh, open(os.path.join(DIR, 'info', f'a{n}.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
