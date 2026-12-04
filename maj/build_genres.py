"""Genres of the animes and mangas (AniList), for the genre filter of the "Ajouter" search.

Usage: python3 build_genres.py DIR [max_entries_per_type]
Reads DIR/animes.json and DIR/mangas.json, asks AniList (graphql.anilist.co, keyless) for the animes and mangas by
popularity (going past AniList's 5,000 limit with popularity_lesser), matches each entry to a row (AniList id of rows
added by refresh_new, else its titles, else its synonyms, else the titles of the season it follows), and writes
DIR/genres.json = {"names": [French genre names], "anime": {row: [genre indexes]}, "manga": {row: [...]}}.
A row gets the genres of its most popular matched entry (the main series, not a spin-off or a special).
"""
import json, os, re, sys, time, unicodedata, urllib.error, urllib.request

DIR = sys.argv[1]
MAX = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
ONLY = os.environ.get('ONLY')            # ANIME or MANGA: fetch one type into genres.<type>.json (run both at once, then MERGE=1)
OUT = os.path.join(DIR, 'genres.json')
norm = lambda s: re.sub(r'[^0-9a-z぀-ヿ一-鿿]', '', unicodedata.normalize('NFKD', (s or '').lower()))
FR = {"Action": "Action", "Adventure": "Aventure", "Comedy": "Comédie", "Drama": "Drame", "Ecchi": "Ecchi",
      "Fantasy": "Fantasy", "Horror": "Horreur", "Mahou Shoujo": "Magical girl", "Mecha": "Mecha", "Music": "Musique",
      "Mystery": "Mystère", "Psychological": "Psychologique", "Romance": "Romance", "Sci-Fi": "Science-fiction",
      "Slice of Life": "Tranche de vie", "Sports": "Sport", "Supernatural": "Surnaturel", "Thriller": "Thriller"}
NAMES = list(FR.values())
IDX = {k: NAMES.index(v) for k, v in FR.items()}
T = 'id idMal popularity isAdult format episodes chapters startDate{year month day} title{romaji english native} synonyms genres'
Q = ('query($p:Int,$lt:Int,$t:MediaType){Page(page:$p,perPage:50){pageInfo{hasNextPage} '
     'media(type:$t,sort:POPULARITY_DESC,popularity_lesser:$lt){%s relations{edges{relationType node{id type title{romaji english native} synonyms}}}}}}') % T


def ask(t, p, lt):
    body = json.dumps({"query": Q, "variables": {"p": p, "lt": lt, "t": t}}).encode()
    for a in range(8):
        try:
            req = urllib.request.Request('https://graphql.anilist.co', data=body, headers={
                'Content-Type': 'application/json', 'Accept': 'application/json', 'User-Agent': 'watchlist-builder/1.0'})
            return json.load(urllib.request.urlopen(req, timeout=40))['data']['Page']
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get('Retry-After') or 0) if e.code == 429 else 0
            print('retry', t, p, e.code, wait, flush=True); time.sleep(max(wait + 1, 5 * (a + 1)))
        except Exception as e:
            print('retry', t, p, e, flush=True); time.sleep(5 * (a + 1))
    return None


def fetch(t):
    out, seen, lt, p = [], set(), 10 ** 9, 1
    while len(out) < MAX:
        d = ask(t, p, lt)
        if d is None:
            break
        ms = d['media']
        for m in ms:
            if m['id'] not in seen and not m.get('isAdult'):
                seen.add(m['id']); out.append(m)
        if not ms:
            break
        if p >= 95 or not d['pageInfo']['hasNextPage']:
            if not d['pageInfo']['hasNextPage']:
                break
            lt = ms[-1]['popularity']; p = 1
        else:
            p += 1
        if len(out) % 2500 < 50:
            print(t, len(out), flush=True)
        time.sleep(float(os.environ.get('PAUSE', '0.4')))
    return out


def matcher(rows):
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
        if k is None:
            for e in (m.get('relations') or {}).get('edges') or []:
                if e['relationType'] in ('PREQUEL', 'PARENT'):
                    k = own(e['node'])
                    if k is not None:
                        break
        return k
    return row_of


res = {"names": NAMES}
if os.environ.get('MERGE'):
    for t in ('anime', 'manga'):
        res[t] = json.load(open(os.path.join(DIR, f'genres.{t}.json')))
    json.dump(res, open(OUT, 'w'), separators=(',', ':')); print('merged', OUT); sys.exit()
for t, f in (('ANIME', 'animes.json'), ('MANGA', 'mangas.json')):
    if ONLY and t != ONLY:
        continue
    rows = json.load(open(os.path.join(DIR, f), encoding='utf-8'))
    row_of = matcher(rows)
    ents = fetch(t)
    json.dump([[m['id'], m.get('popularity') or 0, m.get('genres') or []] for m in ents],
              open(os.path.join(DIR, f'genres_raw.{t.lower()}.json'), 'w'), separators=(',', ':'))
    # every entry with its row, for build_links.py (watch order, anime <-> manga, MyAnimeList ids)
    def sd(m):
        d = m.get('startDate') or {}
        return [d.get('year') or 0, d.get('month') or 0, d.get('day') or 0]
    full = []
    for m in ents:
        tt = m.get('title') or {}
        rel = [[e['relationType'], e['node']['id'], e['node'].get('type')] for e in (m.get('relations') or {}).get('edges') or []
               if e['relationType'] in ('SOURCE', 'ADAPTATION')]
        full.append([m['id'], m.get('idMal') or 0, row_of(m), m.get('format') or '', m.get('episodes') or m.get('chapters') or 0,
                     sd(m), tt.get('romaji') or tt.get('english') or '', m.get('popularity') or 0, rel])
    json.dump(full, open(os.path.join(DIR, f'full.{t.lower()}.json'), 'w'), separators=(',', ':'))
    best = {}                                    # the row's most popular entry (its main series, not a spin-off or special)
    for m in ents:
        k = row_of(m)
        if k is None:
            continue
        if k not in best or (m.get('popularity') or 0) > best[k][0]:
            best[k] = ((m.get('popularity') or 0), m.get('genres') or [])
    g = {str(k): sorted({IDX[x] for x in v[1] if x in IDX}) for k, v in best.items()}
    g = {k: v for k, v in g.items() if v}
    print(t, 'entries', len(ents), 'rows with genres', len(g), 'of', len(rows), flush=True)
    if len(g) < len(rows) // 5:
        sys.exit(f'only {len(g)} {t} rows with genres: genres.json left as it was')
    res[t.lower()] = g
    if ONLY:
        json.dump(g, open(os.path.join(DIR, f'genres.{t.lower()}.json'), 'w'), separators=(',', ':')); sys.exit()
json.dump(res, open(OUT, 'w'), separators=(',', ':'))
print('written', OUT)
