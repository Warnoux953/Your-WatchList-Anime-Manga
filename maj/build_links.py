"""From full.anime.json and full.manga.json (written by build_genres.py: every AniList entry with its row), build:
- order/a<N>.json  {row: [[title, kind, year, month, episodes], ...]} (rows 4096N..4096N+4095; few files: the artifact holds at most 512) the entries of an anime row in release order
              (watch order in the fiche; kind: TV, Film, OAV, ONA, Spécial), rows with at least 2 entries
- links.json  {"a": {anime row: manga row}, "m": {manga row: anime row}}  the manga an anime adapts, and the other way
- mal.json    {"a": {MyAnimeList id: anime row}, "m": {MyAnimeList id: manga row}}  for importing a MyAnimeList list
usage: python3 build_links.py DIR"""
import json, os, sys, collections
DIR = sys.argv[1]
A = json.load(open(os.path.join(DIR, 'full.anime.json')))
Mg = json.load(open(os.path.join(DIR, 'full.manga.json')))
KIND = {'TV': 'TV', 'TV_SHORT': 'TV', 'MOVIE': 'Film', 'OVA': 'OAV', 'ONA': 'ONA', 'SPECIAL': 'Spécial'}

# ---- watch order
by_row = collections.defaultdict(list)
for i, idmal, row, fmt, eps, d, title, pop, rel in A:
    if row is None or fmt not in KIND:
        continue
    by_row[row].append((d[0] or 9999, d[1] or 13, d[2] or 32, title, KIND[fmt], eps, pop))
order = {}
for row, es in by_row.items():
    if len(es) < 2:
        continue
    es.sort()
    if len(es) > 60:                         # very long franchises: keep the series, films and the best-known extras
        keep = {id(e) for e in es if e[4] in ('TV', 'Film')}
        rest = sorted((e for e in es if id(e) not in keep), key=lambda e: -e[6])
        keep |= {id(e) for e in rest[:max(0, 60 - len(keep))]}
        es = [e for e in es if id(e) in keep][:80]
    order[str(row)] = [[e[3], e[4], e[0] if e[0] != 9999 else 0, e[1] if e[1] != 13 else 0, e[5]] for e in es]

# ---- anime <-> manga
arow = {e[0]: (e[2], e[7]) for e in A}
mrow = {e[0]: (e[2], e[7]) for e in Mg}
a2m = collections.defaultdict(collections.Counter)
m2a = collections.defaultdict(collections.Counter)
# anime -> manga: the source of the row's best-known entry that has one (SAO's source is a light novel, not in the
# manga list: no link, rather than the manga of a side film)
by_pop = sorted((e for e in A if e[2] is not None), key=lambda e: -e[7])
done = set()
for i, idmal, row, fmt, eps, d, title, pop, rel in by_pop:
    if row in done:
        continue
    ms = [nid for rt, nid, nt in rel if nt == 'MANGA']
    if not ms:
        continue
    done.add(row)
    for nid in ms:
        if nid in mrow and mrow[nid][0] is not None:
            a2m[row][mrow[nid][0]] += 1 + mrow[nid][1]
for i, idmal, row, fmt, eps, d, title, pop, rel in Mg:
    if row is None:
        continue
    for rt, nid, nt in rel:
        if nt == 'ANIME' and nid in arow and arow[nid][0] is not None:
            m2a[row][arow[nid][0]] += 1 + arow[nid][1]
links = {'a': {str(k): c.most_common(1)[0][0] for k, c in a2m.items()},
         'm': {str(k): c.most_common(1)[0][0] for k, c in m2a.items()}}

# ---- MyAnimeList ids
mal = {'a': {str(e[1]): e[2] for e in A if e[1] and e[2] is not None},
       'm': {str(e[1]): e[2] for e in Mg if e[1] and e[2] is not None}}

os.makedirs(os.path.join(DIR, 'order'), exist_ok=True)   # the page loads order/a<N>.json: rows 4096N to 4096N+4095
shards = collections.defaultdict(dict)
for k, v in order.items():
    shards[int(k) // 4096][k] = v
for n, o in shards.items():
    json.dump(o, open(os.path.join(DIR, 'order', f'a{n}.json'), 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
for name, obj in (('links.json', links), ('mal.json', mal)):
    json.dump(obj, open(os.path.join(DIR, name), 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
print('order rows', len(order), '| links anime->manga', len(links['a']), 'manga->anime', len(links['m']),
      '| MAL ids anime', len(mal['a']), 'manga', len(mal['m']))
