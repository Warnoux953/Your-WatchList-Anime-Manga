"""Current chapters and volumes of the mangas still coming out, from MangaUpdates (the owner, 2026-11-30: « On ne voit pas le
nombre de chapitre et de tome actuel pour les manga en cours »; AniList leaves them empty until a series ends).
For each manga row whose st2 is on/hi (the owner's rows first, then by AniList members): search MangaUpdates by the row's title
(then by one other Latin-script name), keep a result only if its title or the name it matched is one of the row's names and
its year is the row's start year ±1, and the types agree (a novel is not a manga); then read the series: latest_chapter and
« N Volumes » from its status. With IDS (a row -> series id map from an earlier run) only the series are read again.
Resumable: OUT is rewritten every 20 rows. No AI anywhere.
usage: python3 mu_fetch.py MANGAS.json NAMES.json OUT.json [FIRST_ROWS comma list] [IDS.json]
NAMES.json « - »: the other names are the rows' own « s » (mangas.json, the master file)."""
import json, os, re, sys, time, unicodedata, urllib.request
MJ, NJ, OUT = sys.argv[1:4]
FIRST = [int(x) for x in (sys.argv[4] if len(sys.argv) > 4 else '').split(',') if x.strip()]
IDS = json.load(open(sys.argv[5], encoding='utf-8')) if len(sys.argv) > 5 else None
M = json.load(open(MJ, encoding='utf-8')); N = [r.get('s') for r in M] if NJ == '-' else json.load(open(NJ, encoding='utf-8'))
names_of = lambda k: [M[k]['t']] + list((N[k] if isinstance(N, list) else N.get(str(k))) or [])
nm = lambda s: re.sub(r'[^0-9a-z぀-ヿ一-鿿가-힯]', '', unicodedata.normalize('NFKD', (s or '').lower()))
UA = {'User-Agent': 'watchlist-builder/1.0', 'Content-Type': 'application/json'}
PAUSE = float(os.environ.get('PAUSE', '0.6'))
def call(url, body=None):
    for i in range(6):
        try:
            req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, headers=UA, method='POST' if body is not None else 'GET')
            with urllib.request.urlopen(req, timeout=25) as r: out = json.load(r)
            time.sleep(PAUSE); return out
        except urllib.error.HTTPError as e:
            if e.code == 404: time.sleep(PAUSE); return None
            w = 30 * (i + 1) if e.code in (429, 500, 502, 503, 504) else 5
            print(time.strftime('%H:%M:%S'), 'HTTP', e.code, url[-40:], 'waiting', w, flush=True); time.sleep(w)
        except Exception as e:
            print(time.strftime('%H:%M:%S'), 'error', repr(e)[:80], 'waiting 10', flush=True); time.sleep(10)
    return None
NOVEL = re.compile(r'novel|roman', re.I)
def kind_ok(row, typ):
    f = row.get('f') or ''
    return bool(NOVEL.search(f)) == (typ or '').lower().startswith('novel')
def find(k):
    r = M[k]; ns = names_of(k); keys = {nm(x) for x in ns if nm(x)}; y = (r.get('d1') or [None])[0]
    tries = [r['t']] + [x for x in ns[1:] if re.fullmatch(r"[\x20-\x7e]+", x or '') and nm(x) != nm(r['t'])][:1]
    for q in tries:
        d = call('https://api.mangaupdates.com/v1/series/search', {'search': q, 'perpage': 10})
        best = None
        for x in (d or {}).get('results', []):
            rec = x.get('record') or {}
            if nm(rec.get('title')) not in keys and nm(x.get('hit_title')) not in keys: continue
            try: yy = int(rec.get('year') or 0)
            except ValueError: yy = 0
            if y and yy and abs(yy - y) > 1: continue
            if not kind_ok(r, rec.get('type')): continue
            sc = (nm(rec.get('title')) in keys) * 2 + (yy == y)
            if not best or sc > best[0]: best = (sc, rec['series_id'])
        if best: return best[1]
    return None
def vols(st):
    m = re.search(r'(\d+)\s+Volumes?', st or '', re.I); return int(m.group(1)) if m else None
out = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
rows = [k for k, r in enumerate(M) if r.get('st2') in ('on', 'hi')]
rows.sort(key=lambda k: (k not in FIRST, -(M[k].get('n') or 0)))
if IDS is not None: rows = [k for k in rows if str(k) in IDS]
todo = [k for k in rows if str(k) not in out or IDS is not None]
print(time.strftime('%H:%M:%S'), 'rows', len(rows), 'to do', len(todo), flush=True)
done = 0
for k in todo:
    sid = IDS.get(str(k)) if IDS is not None else find(k)
    if not sid: out[str(k)] = None
    else:
        s = call('https://api.mangaupdates.com/v1/series/%d' % sid) or {}
        st = s.get('status') or ''
        out[str(k)] = {'id': sid, 'ch': s.get('latest_chapter'), 'vo': vols(st), 'end': bool(s.get('completed')),
                       'st': 'hiatus' if re.search(r'hiatus', st, re.I) else 'ongoing' if re.search(r'ongoing', st, re.I) else 'complete' if re.search(r'complete', st, re.I) else '',
                       't': s.get('title'), 'y': s.get('year'), 'raw': st[:400], 'ty': s.get('type')}
    done += 1
    if done % 20 == 0 or done == len(todo):
        json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        ok = sum(1 for v in out.values() if v)
        print(time.strftime('%H:%M:%S'), 'done', done, '/', len(todo), 'found', ok, flush=True)
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('finished', sum(1 for v in out.values() if v), 'of', len(out))
