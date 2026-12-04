"""seq.json for the page: the anime row that is the sequel of another row (Naruto -> Naruto: Shippuuden), from AniList's
SEQUEL / PREQUEL relations (al_rel.py) between the entries of full.anime.json. A row's seasons are already inside the row, so
only links to another row count; the sequel entry must start after the entry it follows, the row must be over (not airing:
One Piece is not followed by its 6th film) and the sequel row must start in or after the row's last year (Nisemonogatari is
not followed by Bakemonogatari, whose row holds the later seasons; Nanatsu no Taizai not by a special aired between its
seasons). One row: the earliest sequel.
The page proposes it when an anime goes to « Vus » and it is not in the list yet (the owner, 2026-11-30, idea 2). No AI anywhere.
usage: python3 build_seq.py full.anime.json rel.json animes.json OUT.json"""
import json, sys
F = json.load(open(sys.argv[1], encoding='utf-8')); R = json.load(open(sys.argv[2], encoding='utf-8'))
A = json.load(open(sys.argv[3], encoding='utf-8')); OUT = sys.argv[4]
d3 = lambda d: tuple((list(d or []) + [0, 0, 0])[:3]) if d and d[0] else None
row = {x[0]: x[2] for x in F if x[2] is not None}
date = {x[0]: d3(x[5]) for x in F}
y1 = [(r.get('d1') or [None])[0] for r in A]
last = [None if r.get('st2') in ('on', 'up') else (r.get('d2') or r.get('d1') or [None])[0] for r in A]
best = {}
def add(a, b):                      # entry b follows entry a
    k, k2 = row.get(a), row.get(b)
    if k is None or k2 is None or k == k2 or k >= len(A) or k2 >= len(A): return
    da, db = date.get(a), date.get(b)
    if not db or (da and db < da): return
    if not last[k] or not y1[k2] or y1[k2] < last[k]: return
    if k2 not in best.setdefault(k, {}) or db < best[k][k2]: best[k][k2] = db
for a, rels in R.items():
    a = int(a)
    for t, b in rels:
        if t == 'S': add(a, b)
        elif t == 'P': add(b, a)
out = {str(k): min(v.items(), key=lambda kv: kv[1])[0] for k, v in best.items() if v}
json.dump(out, open(OUT, 'w', encoding='utf-8'), separators=(',', ':'))
print('rows with a sequel in another row', len(out))
