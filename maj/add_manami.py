"""Add the animes of Anime Offline Database (manami-project, ODbL 1.0) that the site doesn't have yet.

usage: python3 add_manami.py DIR MANAMI_JSON DONE_JSON [--dry]
DIR holds animes.json, mal.json, full.anime.json, posters.a.json and info/a*.json (512 rows per shard).
MANAMI_JSON: anime-offline-database(-minified).json (or .json.zst). DONE_JSON: maj/donnees/manami_done.json,
every manami entry already handled ({first source URL: row}, -1 = left out), so a title is never added twice.
For each entry not yet on the site (AniList / MyAnimeList number, then same name):
  - adult (tags hentai, pornography, erotica…) or a trailer / commercial: left out;
  - same name as a row: nothing to add;
  - linked to a row (relatedAnime) and sharing the start of its name: its names go to that row;
  - otherwise a new row, appended (row numbers never move), with its poster (MyAnimeList / AniList picture)
    and AniList's summary in English when AniList has it. Nothing is made up: what the sources don't give stays empty.
"""
import json, os, re, sys, time, html, subprocess, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DIR, SRC, DONE = sys.argv[1:4]
DRY = '--dry' in sys.argv
PER = 512
J = lambda p: json.load(open(p, encoding='utf-8'))
if SRC.endswith('.zst'):
    import zstandard
    data = json.loads(zstandard.ZstdDecompressor().stream_reader(open(SRC, 'rb')).read())['data']
else:
    data = J(SRC)['data']
rows = J(os.path.join(DIR, 'animes.json'))
done = J(DONE) if os.path.exists(DONE) else {}
norm = lambda s: re.sub(r'[^0-9a-z぀-ヿ一-鿿]', '', unicodedata.normalize('NFKD', (s or '').lower()))
ADULT = {'hentai', 'pornography', 'borderline porn', 'erotica', 'erotic game', 'plot with porn', 'erotic torture', 'eroticism'}
SKIP = re.compile(r'\b(PV|CM|CMs|Trailer|Teaser|Promotional Video|Preview|Commercial)\b', re.I)

def ids(a, site):
    return [int(m.group(1)) for s in a['sources'] for m in [re.match(r'https://%s/anime/(\d+)$' % re.escape(site), s)] if m]

# rows the site already knows by number
al2row, mal2row = {}, {}
for e in J(os.path.join(DIR, 'full.anime.json')):
    if isinstance(e[2], int): al2row[e[0]] = e[2]; mal2row.setdefault(e[1], e[2])
for k, v in J(os.path.join(DIR, 'mal.json'))['a'].items():
    if isinstance(v, int): mal2row.setdefault(int(k), v)
for k, r in enumerate(rows):
    if r.get('al'): al2row.setdefault(r['al'], k)
owner = {}
for k, r in enumerate(rows):
    if r.get('dup') is not None: continue
    for n in [r['t']] + r.get('s', []):
        nn = norm(n)
        if len(nn) >= 2 and nn not in owner: owner[nn] = k

def row_by_id(a):
    for x in ids(a, 'anilist.co'):
        if x in al2row: return al2row[x]
    for x in ids(a, 'myanimelist.net'):
        if x in mal2row: return mal2row[x]
    return None

src2row = {}
for a in data:
    k = row_by_id(a)
    if k is not None:
        for s in a['sources']: src2row[s] = k
for s, k in done.items():
    if k >= 0: src2row.setdefault(s, k)

titles = {}                                   # normalized main title -> row, for "Title: something" specials and films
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

def names(a):
    return [a['title']] + [x for x in a.get('synonyms', []) if x]

def shares_start(a, r):
    ns = {norm(n)[:6] for n in [r['t']] + r.get('s', []) if len(norm(n)) >= 6}
    return any(len(norm(n)) >= 6 and norm(n)[:6] in ns for n in names(a))

stats = {'déjà': 0, 'adulte': 0, 'pub': 0, 'même nom': 0, 'rattaché': 0, 'nouveau': 0}
new, posters = [], {}
for a in data:
    key = a['sources'][0]
    if key in done: continue
    if row_by_id(a) is not None: stats['déjà'] += 1; done[key] = row_by_id(a); continue
    if set(a.get('tags', [])) & ADULT: stats['adulte'] += 1; done[key] = -1; continue
    if SKIP.search(a['title']) or a['type'] == 'UNKNOWN' and not a.get('episodes'): stats['pub'] += 1; done[key] = -1; continue
    k = next((owner[norm(n)] for n in names(a) if len(norm(n)) >= 4 and norm(n) in owner), None)
    if k is not None: stats['même nom'] += 1; done[key] = k; continue
    link = next((src2row[s] for s in a.get('relatedAnime', []) if s in src2row and shares_start(a, rows[src2row[s]])), None)
    if link is None and a['type'] in ('MOVIE', 'OVA', 'SPECIAL', 'ONA', 'UNKNOWN'): link = by_prefix(a)
    if link is not None:
        r = rows[link]; stats['rattaché'] += 1
        for n in names(a)[:4]:
            if len(norm(n)) >= 2 and norm(n) not in owner: r.setdefault('s', []).append(n); owner[norm(n)] = link
        c = list(r.get('c') or [0, 0, 0])
        if a['type'] == 'MOVIE': c[1] += 1
        elif a['type'] in ('OVA', 'SPECIAL'): c[2] += 1
        r['c'] = c; done[key] = link
        for s in a['sources']: src2row[s] = link
        continue
    # a new anime
    t = a['title']; typ = a['type']; y = (a.get('animeSeason') or {}).get('year')
    ss = (a.get('animeSeason') or {}).get('season')
    r = {'t': t, 'n': 1, 's': list(dict.fromkeys(n for n in a.get('synonyms', []) if n and n != t))[:20]}
    if y: r['y'] = r['y2'] = y; r['d1'] = [y] + ([{'WINTER': 1, 'SPRING': 2, 'SUMMER': 3, 'FALL': 4}[ss]] if ss in ('WINTER', 'SPRING', 'SUMMER', 'FALL') else [])
    if typ in ('TV', 'ONA') and (a.get('episodes') or 0) != 1:
        r['c'] = [1, 0, 0]
        if a.get('episodes') and a['status'] == 'FINISHED': r['e'] = a['episodes']
    else:
        r['c'] = [0, 1, 0] if typ == 'MOVIE' else [0, 0, 1]
        if a.get('episodes', 0) > 1: r['e'] = a['episodes']
    sc = (a.get('score') or {}).get('arithmeticMean')
    if sc: r['sc'] = round(sc, 1)
    st = a['status']
    if st == 'FINISHED' and y: r['d2'] = [y]
    elif st == 'ONGOING': r['st2'] = 'on'; r['on'] = 1
    elif st == 'UPCOMING': r['st2'] = 'up'; r['on'] = 1
    al = ids(a, 'anilist.co')
    if al: r['al'] = al[0]
    k = len(rows); rows.append(r); new.append((k, a)); stats['nouveau'] += 1; done[key] = k
    for s in a['sources']: src2row[s] = k
    for n in [t] + r['s']:
        if len(norm(n)) >= 2 and norm(n) not in owner: owner[norm(n)] = k
    p = a.get('picture') or ''
    m = re.match(r'https://cdn\.myanimelist\.net/images/anime/(\d+/\d+)\.(jpg|webp)$', p)
    if m: posters[str(k)] = 'm:' + m.group(1)
    else:
        m = re.match(r'https://s4\.anilist\.co/file/anilistcdn/media/(anime/cover/[\w/.-]+)$', p)
        if m: posters[str(k)] = 'a:' + m.group(1)
print(stats, 'affiches', len(posters))
if DRY: raise SystemExit

# summaries in English from AniList (50 at a time)
def clean(t):
    t = html.unescape(re.sub(r'<[^>]+>', ' ', t or ''))
    t = re.sub(r'\(Source:[^)]*\)|\[Written by[^\]]*\]|Note:.*$', '', t, flags=re.S | re.I)
    return re.sub(r'\s+', ' ', t).strip()
def intro(t, cap=200):
    out = ''
    for s in re.split(r'(?<=[.!?…])\s+', t):
        if out and len(out) + 1 + len(s) > cap: break
        out = (out + ' ' + s).strip()
        if len(out) >= cap * 0.6: break
    if len(out) > cap + 60:
        cut = out.rfind(',', 0, cap)
        out = (out[:cut] if cut > 80 else out[:cap].rsplit(' ', 1)[0]) + '…'
    return out
Q = 'query($i:[Int]){Page(perPage:50){media(id_in:$i,type:ANIME){id isAdult genres description(asHtml:false) coverImage{extraLarge large}}}}'
want = {rows[k]['al']: k for k, a in new if rows[k].get('al')}
info, adult = {}, set()
ids_ = list(want)
for i in range(0, len(ids_), 50):
    for t in range(5):
        try:
            o = subprocess.run(['curl', '-s', '-m', '60', '-X', 'POST', 'https://graphql.anilist.co', '-H', 'Content-Type: application/json', '-H', 'Accept: application/json',
                                '-d', json.dumps({'query': Q, 'variables': {'i': ids_[i:i + 50]}})], capture_output=True, text=True).stdout
            ms = json.loads(o)['data']['Page']['media']; break
        except Exception:
            time.sleep(30); ms = []
    for m in ms:
        k = want[m['id']]
        if m.get('isAdult') or 'Hentai' in (m.get('genres') or []): adult.add(k); continue
        ci = m.get('coverImage') or {}
        u = ci.get('extraLarge') or ci.get('large') or ''
        if str(k) not in posters and '/anilistcdn/media/' in u: posters[str(k)] = 'a:' + u.split('/anilistcdn/media/', 1)[1]
        d = clean(m.get('description'))
        if d: info[k] = {'d': intro(d), 'en': 1, **({'f': d[:2500]} if len(d) > len(intro(d)) else {})}
    time.sleep(2.2)
# AniList says adult although manami had no adult tag: the row stays (row numbers never move) but becomes a hidden double-free stub
for k in adult:
    rows[k] = {'t': rows[k]['t'], 'n': 0, 's': [], 'c': [0, 0, 0], 'dup': -1}
    posters.pop(str(k), None); info.pop(k, None)
print('résumés AniList', len(info), 'adultes selon AniList', len(adult))

for s in sorted({k // PER for k in info}):
    p = os.path.join(DIR, 'info', f'a{s}.json')
    shard = J(p) if os.path.exists(p) else {}
    for k, e in info.items():
        if k // PER == s: shard[str(k)] = e
    json.dump(shard, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
pa = J(os.path.join(DIR, 'posters.a.json')); pa.update(posters)
json.dump(pa, open(os.path.join(DIR, 'posters.a.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
with open(os.path.join(DIR, 'animes.json'), 'w', encoding='utf-8') as fo:
    fo.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in rows) + "\n]\n")
json.dump(done, open(DONE, 'w'), separators=(',', ':'))
import split_db; split_db.main(DIR)
