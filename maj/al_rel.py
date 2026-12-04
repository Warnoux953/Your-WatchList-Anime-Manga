"""Sequels that are another row (the owner, 2026-11-30, idea 2: « Naruto → Naruto Shippuden » proposed for « À voir » when a title goes
to Vus). Reads AniList's SEQUEL / PREQUEL relations of every entry of full.anime.json (50 ids a request, ~30 a minute) and keeps
only anime-to-anime ones. Resumable: OUT is rewritten after each request. No AI anywhere.
usage: python3 al_rel.py full.anime.json OUT.json"""
import json, os, sys, time, urllib.request, urllib.error
FULL, OUT = sys.argv[1:3]
F = json.load(open(FULL, encoding='utf-8'))
ids = sorted({x[0] for x in F if x[2] is not None})
out = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
todo = [i for i in ids if str(i) not in out]
Q = 'query($ids:[Int]){Page(page:1,perPage:50){media(id_in:$ids,type:ANIME){id relations{edges{relationType node{id type}}}}}}'
H = {'Content-Type': 'application/json', 'Accept': 'application/json', 'User-Agent': 'watchlist-builder/1.0'}
def call(chunk):
    for i in range(8):
        try:
            req = urllib.request.Request('https://graphql.anilist.co', data=json.dumps({'query': Q, 'variables': {'ids': chunk}}).encode(), headers=H)
            with urllib.request.urlopen(req, timeout=30) as r: return json.load(r)['data']['Page']['media']
        except urllib.error.HTTPError as e:
            w = int(e.headers.get('Retry-After') or 0) + 2 if e.code == 429 else 20 * (i + 1)
            print(time.strftime('%H:%M:%S'), 'HTTP', e.code, 'waiting', w, flush=True); time.sleep(w)
        except Exception as e:
            print(time.strftime('%H:%M:%S'), 'error', repr(e)[:80], flush=True); time.sleep(15)
    raise SystemExit('AniList keeps failing')
print(time.strftime('%H:%M:%S'), 'entries', len(ids), 'to do', len(todo), flush=True)
for n in range(0, len(todo), 50):
    chunk = todo[n:n + 50]
    got = {m['id']: m for m in call(chunk)}
    for i in chunk:
        m = got.get(i)
        out[str(i)] = [[e['relationType'][0], e['node']['id']] for e in ((m or {}).get('relations') or {}).get('edges') or []
                       if e['relationType'] in ('SEQUEL', 'PREQUEL') and (e.get('node') or {}).get('type') == 'ANIME']
    json.dump(out, open(OUT, 'w', encoding='utf-8'), separators=(',', ':'))
    if (n // 50) % 20 == 0: print(time.strftime('%H:%M:%S'), 'done', n + len(chunk), '/', len(todo), flush=True)
    time.sleep(2.1)
print('finished', len(out))
