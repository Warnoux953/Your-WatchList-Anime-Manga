"""Episodes already out for the rows airing now or waiting for an announced season (the owner, 2026-12-01: « The Iceblade Sorcerer
Shall Rule the World a 20 épisodes, il y a écrit 24 »). The first data (manami) counted the planned episodes of a season airing or
announced, and the Monday refresh only raises e, so these rows kept a count too high.

For each row with an entry RELEASING or NOT_YET_RELEASED (AniList now, fetch_live.py), two counts of the episodes out:
  nA  its TV seasons in full.anime.json (web series when no TV season is out), like refresh_ongoing.py;
  nC  its TV / TV_SHORT / ONA (3+ episodes) seasons linked by SEQUEL / PREQUEL (seq/rel.json), never through another row.
The page adds the episodes out since the Monday airing.json itself (airedSince), so e is kept as of that Monday.
e goes down to the larger count only when both are below e and the gap is the episodes not out yet (planned − out for a season
airing, planned for an announced one, 13 when AniList has no planned count, 2 more for planned counts that changed),
or e minus exactly those episodes is one of the two counts. Nothing out: unchanged. Anything else is printed (LOOK).
  python3 decide2.py DIR live.json REL.json AIRING.json OUT.json [k=value | k=keep ...] [--apply]
k=value: a count set by hand (as of now), k=keep: left as is (731 IDOLiSH7 and 1420 Prisma Illya always are: seasons missing from
both counts). --apply writes DIR/animes.json and runs split_db.py. Weekly (Mondays): run it AFTER build_airing.py (it reads the new
airing.json: the page adds the episodes out since then itself), after fetch_live.py, then publish animes.json + animes-core.json.
2026-12-01 first run: 95 rows (One Piece 1202 -> 1180 by hand, 43=1180)."""
import json, os, re, sys, time, collections
DIR, LIVE, RELF, AIRING, OUT = sys.argv[1:6]
ARGS = [a for a in sys.argv[6:] if '=' in a]
HAND = {int(a.split('=')[0]): int(a.split('=')[1]) for a in ARGS if not a.endswith('=keep')}
SKIP = {int(a.split('=')[0]) for a in ARGS if a.endswith('=keep')} | {731, 1420}   # IDOLiSH7, Prisma Illya: seasons missing from both counts
NOT_MORE = {183423}           # « ONE PIECE: Gyojin Tou-hen » (TV, 21): a re-cut of episodes One Piece already counts
APPLY = '--apply' in sys.argv
rows = json.load(open(os.path.join(DIR, 'animes.json'), encoding='utf-8'))
full = json.load(open(os.path.join(DIR, 'full.anime.json'), encoding='utf-8'))
rel = json.load(open(RELF, encoding='utf-8'))
L = json.load(open(LIVE, encoding='utf-8'))
AIR = json.load(open(AIRING, encoding='utf-8'))['rows']
media = {int(i): m for i, m in L['media'].items()}
info = {a[0]: a for a in full}
row_of = {a[0]: a[2] for a in full}
by_row = collections.defaultdict(list)
for a in full:
    if isinstance(a[2], int) and a[2] >= 0: by_row[a[2]].append(a[0])
for k, r in enumerate(rows):
    if r.get('al'):
        row_of.setdefault(r['al'], k)
        if r['al'] not in by_row[k]: by_row[k].append(r['al'])
TV, SER = ('TV', 'TV_SHORT'), ('TV', 'TV_SHORT', 'ONA')
WEEK, now = 7 * 86400, time.time()


def fmt(i):
    m = media.get(i)
    return m['format'] if m else (info[i][3] if i in info else None)


def aired(m):
    st = m.get('status')
    if st in ('NOT_YET_RELEASED', None): return 0
    if st == 'RELEASING': return m['nextAiringEpisode']['episode'] - 1 if m.get('nextAiringEpisode') else None
    return m.get('episodes')


def since(k):                        # = the page's airedSince(r) now
    a = AIR.get(str(k))
    if not a or a[0] > now: return 0
    n = int((now - a[0]) // WEEK) + 1
    return min(n, a[2] + 1) if a[2] >= 0 else n


def chain(k, seeds):
    seen, todo = set(seeds), list(seeds)
    while todo:
        i = todo.pop()
        for t, j in rel.get(str(i)) or []:
            if j in seen or j in NOT_MORE or row_of.get(j, k) != k: continue
            seen.add(j); todo.append(j)
    return [i for i in seen if fmt(i) in SER and not (fmt(i) == 'ONA' and ((media.get(i) or {}).get('episodes') or (info.get(i) or [0] * 5)[4] or 0) < 3)]


def total(ids):
    ms = [media.get(i) for i in ids]
    if not ms or any(m is None for m in ms): return None, []
    v = [aired(m) for m in ms]
    return (None if any(x is None for x in v) else sum(v)), ms


fix, look, keep = {}, [], 0
for k in L['rows']:
    r, e = rows[k], rows[k].get('e') or 0
    if k in SKIP: keep += 1; continue
    mine = [i for i in by_row[k] if i in media and i not in NOT_MORE]
    tv = [i for i in mine if fmt(i) in TV]
    if not any(media[i]['status'] != 'NOT_YET_RELEASED' for i in tv): tv += [i for i in mine if fmt(i) == 'ONA']
    nA, msA = total(tv)
    live_ids = [i for i in L['releasing'] if row_of.get(i) == k and fmt(i) in SER]
    nC, msC = total(chain(k, live_ids or tv))
    ms = {m['id']: m for m in msA + msC}
    if not ms or (nA is None and nC is None): keep += 1; continue
    later = [m for m in ms.values() if m['status'] in ('RELEASING', 'NOT_YET_RELEASED')]
    if not later: keep += 1; continue
    s = since(k) if any(m['status'] == 'RELEASING' for m in later) else 0
    pA = None if nA is None else nA - s
    pC = None if nC is None else nC - s
    cands = [p for p in (pA, pC) if p is not None]
    best = max(cands)
    if k in HAND:
        fix[k] = dict(k=k, t=r['t'], st2=r.get('st2'), e=e, new=HAND[k] - s, why='by hand'); continue
    if best >= e or best <= 0: keep += 1; continue
    D, unk = 0, 0
    for m in later:
        out_m = (aired(m) or 0) - (s if m['status'] == 'RELEASING' else 0)
        if m.get('episodes'): D += max(0, m['episodes'] - out_m)
        else: unk += 1
    rec = dict(k=k, t=r['t'], st2=r.get('st2'), e=e, nA=pA, nC=pC, D=D, unk=unk, since=s,
               ents=' ; '.join(f"{m['format']} {m['status'][:4]} {m.get('episodes')} nx{(m.get('nextAiringEpisode') or {}).get('episode')}" for m in ms.values()))
    if e - best <= D + 13 * unk + 2: rec.update(new=best, why='gap = not out yet'); fix[k] = rec
    elif not unk and e - D in cands: rec.update(new=e - D, why='e minus not out yet'); fix[k] = rec
    else: look.append(rec)

# Seasons out (the owner, 2026-12-01 « Vas-y »: The Iceblade Sorcerer said « 1 saison » with its season 2 airing; Wikidata, where ss
# comes from, is late). For a row airing that shows a season count: its TV seasons out (TV, TV_SHORT; web shorts such as
# « Maomao no Hitorigoto » are not seasons), linked by SEQUEL / PREQUEL (as nC); a « Part 2 » or second cour counts with its
# season, entries starting the same day (companion shorts) count once. Only raises what the page shows (ss, else c[0]), never
# lowers it, and never adds a count to a row that shows none.
SPLIT = re.compile(r'(?i)\bpart\s*(?:[2-9]|ii+|two)\b|\b(?:2nd|second)\s+cour\b|\bcour\s*2\b|第\s*2\s*クール')
ssfix = {}
for k in L['rows']:
    r = rows[k]
    if r.get('st2') != 'on' or k in SKIP: continue
    mine = [i for i in by_row[k] if i in media and i not in NOT_MORE]
    tv = [i for i in mine if fmt(i) in TV]
    live_ids = [i for i in L['releasing'] if row_of.get(i) == k and fmt(i) in SER]
    shown = r.get('ss') or (r.get('c') or [0])[0] or 0
    if not shown: continue
    out = [media[i] for i in chain(k, live_ids or tv) if i in media and media[i].get('format') in TV
           and media[i].get('status') not in ('NOT_YET_RELEASED', None)]
    out = [m for m in out if not SPLIT.search((m.get('title') or {}).get('romaji') or '')]
    day = lambda m: tuple((m.get('startDate') or {}).get(x) for x in ('year', 'month', 'day'))
    n = len({day(m) if all(day(m)) else m['id'] for m in out})
    if n > shown:
        ssfix[k] = dict(k=k, t=r['t'], old=shown, new=n, ents=' ; '.join(
            f"{m['format']} {m['status'][:4]} {day(m)} {(m.get('title') or {}).get('romaji', '')[:40]}" for m in out))
print('seasons', len(ssfix))
for x in sorted(ssfix.values(), key=lambda x: x['k']):
    print('SEASONS', x['k'], x['t'][:40], x['old'], '->', x['new'], '|', x['ents'])
print('fix', len(fix), 'look', len(look), 'keep', keep)
for x in sorted(fix.values(), key=lambda x: x['k']):
    print('FIX ', x['k'], x['t'][:40], x['st2'], x['e'], '->', x['new'], x['why'], 'A', x.get('nA'), 'C', x.get('nC'), 'D', x.get('D'), 'unk', x.get('unk'), f"(page +{x.get('since')})" if x.get('since') else '')
for x in look:
    print('LOOK', x['k'], x['t'][:40], x['st2'], x['e'], 'A', x['nA'], 'C', x['nC'], 'D', x['D'], 'unk', x['unk'], '|', x['ents'])
json.dump({'fix': fix, 'look': look}, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)

if APPLY:
    for k, x in fix.items():
        rows[k]['e'] = x['new']
    for k, x in ssfix.items():
        rows[k]['ss'] = x['new']
    P = os.path.join(DIR, 'animes.json')
    with open(P + '.part', 'w', encoding='utf-8') as fo:
        fo.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in rows) + "\n]\n")
    os.replace(P + '.part', P)
    print('applied', len(fix), 'episode counts and', len(ssfix), 'season counts')
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        import split_db; split_db.main(DIR)
    except ImportError:
        print("split_db.py missing next to this script: run it before publishing")
