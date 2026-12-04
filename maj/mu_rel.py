"""Highest chapter number among a series' MangaUpdates releases, for the rows whose « latest chapter » cannot be right
(the owner, 2026-12-01: « Tu n'as pas mis le nombre de chapitre pour vagabond »: its latest release is a re-release « v.1 c.2 »,
the highest chapter is 327). Only rows found by mu_fetch.py whose status gives no chapter total and whose latest chapter is
missing, under 3 per volume or under one per year running. Releases are searched by the series' MangaUpdates title and kept
only when their title is exactly that one. Resumable. No AI anywhere.
usage: python3 mu_rel.py MANGAS.json MU_OUT.json OUT.json [this year]"""
import json, os, re, sys, time, urllib.request, urllib.error
M = json.load(open(sys.argv[1], encoding='utf-8')); O = json.load(open(sys.argv[2], encoding='utf-8')); OUT = sys.argv[3]
YEAR = int(sys.argv[4]) if len(sys.argv) > 4 else time.localtime().tm_year
PAUSE = float(os.environ.get('PAUSE', '1.0'))
H = {'User-Agent': 'watchlist-builder/1.0', 'Content-Type': 'application/json'}
def post(body):
    for i in range(6):
        try:
            req = urllib.request.Request('https://api.mangaupdates.com/v1/releases/search', data=json.dumps(body).encode(), headers=H, method='POST')
            with urllib.request.urlopen(req, timeout=25) as r: out = json.load(r)
            time.sleep(PAUSE); return out
        except urllib.error.HTTPError as e:
            w = 30 * (i + 1) if e.code in (429, 500, 502, 503, 504) else 5
            print(time.strftime('%H:%M:%S'), 'HTTP', e.code, 'waiting', w, flush=True); time.sleep(w)
        except Exception as e:
            print(time.strftime('%H:%M:%S'), 'error', repr(e)[:80], flush=True); time.sleep(10)
    return None
def needs(k, v):
    raw = v.get('raw') or ''
    if re.search(r'\d+\s+Chapters?\b', raw, re.I): return False          # the status gives the chapters
    ch, vo, y = v.get('ch') or 0, v.get('vo'), (M[int(k)].get('d1') or [None])[0]
    return not ch or (vo and ch < 3 * vo) or (y and ch < YEAR - y)
def top(title, recs):
    best = None
    for x in recs:
        r = x.get('record') or {}
        if (r.get('title') or '').strip().lower() != title.strip().lower(): continue
        for n in re.findall(r'\d+', r.get('chapter') or ''):
            n = int(n)
            if n < 5000 and (best is None or n > best): best = n
    return best
out = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
todo = [k for k, v in O.items() if v and v.get('t') and M[int(k)].get('st2') in ('on', 'hi') and needs(k, v) and k not in out]
print(time.strftime('%H:%M:%S'), 'rows to look at', len(todo), flush=True)
for n, k in enumerate(todo, 1):
    t = O[k]['t']; d = post({'search': t, 'stype': 'title', 'perpage': 100})
    out[k] = top(t, (d or {}).get('results') or [])
    if n % 10 == 0 or n == len(todo):
        json.dump(out, open(OUT, 'w', encoding='utf-8'), separators=(',', ':'))
        print(time.strftime('%H:%M:%S'), 'done', n, '/', len(todo), 'with a chapter', sum(1 for x in out.values() if x), flush=True)
json.dump(out, open(OUT, 'w', encoding='utf-8'), separators=(',', ':'))
print('finished', len(out))
