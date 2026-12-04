"""Episodes already out for the animes airing now (the owner, 2026-12-01: « The Iceblade Sorcerer Shall Rule the World a 20 épisodes,
il y a écrit 24 »). Step 1: fetch from AniList (graphql.anilist.co, keyless) every anime RELEASING now, then every TV / ONA
entry of the rows they belong to (rows from full.anime.json, AniList id -> row), with status, planned episodes and next episode.

  python3 fetch_live.py DIR OUT.json
DIR holds animes.json and full.anime.json. OUT.json = {"at": time, "media": {id: {...}}, "releasing": [ids]}"""
import json, os, sys, time, urllib.error, urllib.request

DIR, OUT = sys.argv[1:3]
F = 'id format status episodes nextAiringEpisode{episode airingAt} startDate{year month day} title{romaji}'
Q_REL = 'query($p:Int){Page(page:$p,perPage:50){pageInfo{hasNextPage} media(type:ANIME,status:RELEASING,sort:ID){%s}}}' % F
Q_IDS = 'query($ids:[Int]){Page(perPage:50){media(id_in:$ids,type:ANIME){%s}}}' % F


def ask(q, v):
    body = json.dumps({"query": q, "variables": v}).encode()
    for t in range(8):
        try:
            req = urllib.request.Request('https://graphql.anilist.co', data=body, headers={
                'Content-Type': 'application/json', 'Accept': 'application/json', 'User-Agent': 'watchlist-builder/1.0'})
            r = json.load(urllib.request.urlopen(req, timeout=40))['data']['Page']
            time.sleep(2.1)                      # AniList allows 30 requests a minute
            return r
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get('Retry-After') or 0) if e.code == 429 else 0
            print('retry', e, flush=True); time.sleep(max(wait + 1, 5 * (t + 1)))
        except Exception as e:
            print('retry', e, flush=True); time.sleep(5 * (t + 1))
    raise SystemExit('AniList unreachable')


rows = json.load(open(os.path.join(DIR, 'animes.json'), encoding='utf-8'))
full = json.load(open(os.path.join(DIR, 'full.anime.json'), encoding='utf-8'))
row_of = {a[0]: a[2] for a in full if isinstance(a[2], int) and a[2] >= 0}
for k, r in enumerate(rows):
    if r.get('al'): row_of.setdefault(r['al'], k)
media, releasing, p = {}, [], 1
while True:
    pg = ask(Q_REL, {"p": p})
    for m in pg['media']:
        media[m['id']] = m; releasing.append(m['id'])
    if not pg['pageInfo']['hasNextPage']: break
    p += 1
print('releasing', len(releasing), 'of them in rows', sum(1 for i in releasing if i in row_of), flush=True)
cand = {row_of[i] for i in releasing if i in row_of} | {k for k, r in enumerate(rows) if r.get('st2') in ('on', 'nx')}
need = sorted({a[0] for a in full if a[2] in cand and a[3] in ('TV', 'TV_SHORT', 'ONA')} - set(media))
for i in range(0, len(need), 50):
    for m in ask(Q_IDS, {"ids": need[i:i + 50]})['media']:
        media[m['id']] = m
print('rows', len(cand), 'entries fetched', len(need), flush=True)
json.dump({"at": int(time.time()), "media": media, "releasing": releasing, "rows": sorted(cand)},
          open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
