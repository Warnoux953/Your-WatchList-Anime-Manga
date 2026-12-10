"""French covers of the mangas published in France (the owner, 2026-12-10: French official covers first, volume 1 of
the series, no mention of any source on the site, so no TMDB / Google Books).
Volume 1 of the French edition is found in the BnF catalogue (dépôt légal, same search as build_tomes_bnf.py) with its
ISBN; the cover of that exact ISBN comes from Open Library (no attribution required). Volume 2 or 3 if volume 1 has none.
Checks before a cover replaces the old one: the ISBN is the French edition of that series (BnF title + volume number),
Open Library's edition of that ISBN has the same title, the picture opens, is at least 300x420 and has a book's shape.
Nothing is removed: a row without a checked cover keeps the one it has.
Writes DIR/posters.m.json {row: "o:<Open Library cover id>"}; cache STATE/covers_fr.json {row: [cover id or 0,
isbn, checked date, previous poster]}; rows never checked first, then the oldest.
usage: python3 build_covers_fr.py DIR STATE [minutes]   (DEBUG=title prints what it finds)"""
import datetime, io, json, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_tomes_bnf as bnf
UA = {'User-Agent': 'watchlist-builder/1.0 (personal project; weekly)'}
RECHECK = 30   # days before a row without a French cover is looked up again

def ol(url):
    for k in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read()
        except Exception as e:
            if getattr(e, 'code', None) == 404: return None
            time.sleep(4 * (k + 1))
    return None

def volumes(recs):
    """series title -> {volume: [ISBN, ...]} (French editions only: published in France, in French)"""
    g = {}
    for r in recs:
        lang = bnf.sub(r, '101', 'a')
        if lang and 'fre' not in lang: continue
        isbns = [re.sub(r'[^0-9X]', '', x.upper()) for x in bnf.sub(r, '010', 'a')]
        isbns = [x for x in isbns if len(x) in (10, 13)]
        if not isbns: continue
        pairs = list(zip(bnf.sub(r, '461', 't'), bnf.sub(r, '461', 'v'))) + list(zip(bnf.sub(r, '225', 'a'), bnf.sub(r, '225', 'v')))
        a = bnf.sub(r, '200', 'a'); h = bnf.sub(r, '200', 'h'); e = bnf.sub(r, '200', 'e')
        if a and h: pairs.append((a[0] + (' ' + e[0] if e else ''), h[0]))
        for t, v in pairs:
            n = bnf.num(v)
            if n is not None and 1 <= n <= 3: g.setdefault(bnf.norm(t), {}).setdefault(n, []).extend(isbns)
    return g

def series(g, q, exact):
    """the group of this title (same rule as build_tomes_bnf.best: all the title's words, the exact title first)"""
    qs = set(bnf.norm(q).split())
    if not qs: return None
    c = [k for k in g if qs <= set(k.split()) and (not exact or set(k.split()) == qs)]
    c.sort(key=lambda k: (set(k.split()) != qs, len(k)))
    return c[0] if c else None

def cover(isbn, key):
    """Open Library cover id of this ISBN, checked; 0 if none"""
    b = ol('https://openlibrary.org/isbn/%s.json' % isbn); time.sleep(0.5)
    if not b: return 0
    try: ed = json.loads(b)
    except Exception: return 0
    t = set(bnf.norm((ed.get('title') or '') + ' ' + (ed.get('subtitle') or '')).split())
    if not t & set(key.split()): return 0                 # Open Library's edition is another book
    from PIL import Image
    for cid in [c for c in ed.get('covers') or [] if isinstance(c, int) and c > 0][:2]:
        img = ol('https://covers.openlibrary.org/b/id/%d-L.jpg' % cid); time.sleep(0.5)
        if not img or len(img) < 8000: continue
        try: w, h = Image.open(io.BytesIO(img)).size
        except Exception: continue
        if w >= 300 and h >= 420 and 1.25 <= h / w <= 1.75: return cid
    return 0

def find(names, heads):
    for q in names + heads:
        recs = bnf.records(q)
        g = volumes(recs)
        key = series(g, q, exact=q not in names)
        if not key: continue
        for v in sorted(g[key]):
            for isbn in dict.fromkeys(g[key][v]):
                cid = cover(isbn, key)
                if cid: return cid, isbn
        return 0, ''
    return 0, ''

if __name__ == '__main__':
    DIR, ST = sys.argv[1], sys.argv[2]
    budget = float(sys.argv[3] if len(sys.argv) > 3 else 40) * 60; t0 = time.time()
    if os.environ.get('DEBUG'):
        q = os.environ['DEBUG']; print(q, find([q], [])); sys.exit()
    mangas = json.load(open(os.path.join(DIR, 'mangas.json'), encoding='utf-8'))
    tomes = json.load(open(os.path.join(DIR, 'tomes.json')))
    frt = json.load(open(os.path.join(DIR, 'fr_titles_m.json'), encoding='utf-8'))
    pp = os.path.join(DIR, 'posters.m.json'); posters = json.load(open(pp, encoding='utf-8'))
    cp = os.path.join(ST, 'covers_fr.json'); cache = json.load(open(cp)) if os.path.exists(cp) else {}
    today = datetime.date.today()
    old = lambda k: k not in cache or (not cache[k][0] and (today - datetime.date.fromisoformat(cache[k][2])).days >= RECHECK)
    rows = [k for k, v in tomes.items() if v[1] and int(k) < len(mangas) and old(k)]
    rows.sort(key=lambda k: (k in cache, (cache.get(k) or [0, 0, ''])[2], -(mangas[int(k)].get('n') or 0)))
    done = found = 0
    for k in rows:
        if time.time() - t0 > budget: break
        x = mangas[int(k)]
        names = [n for n in dict.fromkeys([frt.get(k), x['t']]) if n and re.search('[A-Za-z]{2}', n)]
        heads = [h for h in dict.fromkeys(n.split(':')[0].strip() for n in names if ':' in n) if len(h) >= 6 and h not in names]
        cid, isbn = find(names, heads)
        prev = (cache.get(k) or [0, '', '', posters.get(k)])[3]
        cache[k] = [cid, isbn, today.isoformat(), prev]; done += 1
        if cid: posters[k] = 'o:%d' % cid; found += 1
        if done % 50 == 0:
            print(time.strftime('%H:%M:%S'), done, 'checked,', found, 'French covers', flush=True)
            json.dump(cache, open(cp, 'w'), separators=(',', ':'))
    json.dump(cache, open(cp, 'w'), separators=(',', ':'))
    json.dump(posters, open(pp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('checked', done, '/', len(rows), '| new French covers', found, '| French covers in all',
          sum(1 for v in posters.values() if str(v).startswith('o:')), 'of', len(mangas), 'mangas')
