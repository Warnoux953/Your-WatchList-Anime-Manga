"""mu_counts.json for the page: chapters and volumes so far of the mangas still coming out, from mu_fetch.py's output.
Volumes: the first « N Volumes » of the MangaUpdates status (not a season line). Chapters: the status's own total
(« 652 Chapters (Ongoing) », Tower of God, whose latest chapter is numbered by season), else the sum of its season lines,
else latest_chapter; numbers that cannot be right are left out (Vagabond « 2 » for 37 volumes, Yotsuba « 9 » after 23 years).
A light novel gets its volumes only. A volume count far below the chapters (a foreign edition) is left out. Values only ever go up from AniList's own (the page keeps the larger one too).
With MU_REL.json (mu_rel.py: the highest chapter among the series' releases), a series whose status gives no chapter total
and whose latest chapter was left out gets that one, under the same checks (Vagabond: 327, its latest release is a re-release of chapter 2).
usage: python3 mu_counts.py MANGAS.json MU_OUT.json OUT.json [this year] [MU_REL.json]"""
import json, re, sys, time
M = json.load(open(sys.argv[1], encoding='utf-8')); O = json.load(open(sys.argv[2], encoding='utf-8')); OUT = sys.argv[3]
YEAR = next((int(a) for a in sys.argv[4:] if a.isdigit()), time.localtime().tm_year)
REL = next((json.load(open(a, encoding='utf-8')) for a in sys.argv[4:] if a.endswith('.json')), {})
SEASON = re.compile(r'^\W*(S\d|Season|Saison|Part|Arc|Book|Vol\b|Vol\.)', re.I)
NOVEL = re.compile(r'novel|roman', re.I)
def counts(k, v, r):
    vo = tot = None; seas = []
    for l in (v.get('raw') or '').split('\n'):
        l = l.strip()
        if not l: continue
        s = bool(SEASON.match(l))
        m = re.search(r'(?<![\d.])(\d+)(?:\.\d+)?\**\s+Volumes?\b', l, re.I)   # « 30.3 Chapters » is 30 (was 3), « **3** Volumes » counts
        if m and not s and vo is None: vo = int(m.group(1))
        m = re.search(r'(?<![\d.])(\d+)(?:\.\d+)?\**\s+Chapters?\b', l, re.I)
        if m:
            if s: seas.append(int(m.group(1)))
            elif tot is None: tot = int(m.group(1))
    L = v.get('ch') if isinstance(v.get('ch'), int) and v.get('ch') > 0 else None
    base = tot or (sum(seas) if seas else None)
    if base: ch = L if L and base <= L <= base * 1.5 + 20 else base
    else: ch = L
    y = (r.get('d1') or [None])[0]
    bad = lambda c: not base and (vo and c < 3 * vo or y and c < YEAR - y)
    if ch and bad(ch): ch = None
    rel = REL.get(k)
    if not base and isinstance(rel, int) and rel > (ch or 0) and not bad(rel) and not (vo and rel > 60 * vo): ch = rel
    if vo and ch and ch > 60 * vo: vo = None   # « 243 Chapters / 1 Volume (Kadokawa) »: a foreign edition, not the series' volumes
    if NOVEL.search(r.get('f') or '') or (v.get('ty') or '').lower().startswith('novel'): ch = None
    ch = ch if ch and ch > (r.get('ch') or 0) else None
    vo = vo if vo and vo > (r.get('vo') or 0) else None
    return ch, vo
rows = {}; drop = 0
for k, v in O.items():
    if not v: continue
    r = M[int(k)]
    if r.get('st2') not in ('on', 'hi'): continue
    ch, vo = counts(k, v, r)
    if v.get('ch') and not ch and not r.get('ch'): drop += 1
    if ch or vo: rows[k] = [ch, vo]
json.dump({'rows': rows}, open(OUT, 'w', encoding='utf-8'), separators=(',', ':'))
print('rows', len(rows), 'with chapters', sum(1 for x in rows.values() if x[0]), 'with volumes', sum(1 for x in rows.values() if x[1]), 'chapters left out', drop)
