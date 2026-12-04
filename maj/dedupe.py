"""Doubles of the same anime (the owner, 2026-12-03: « Fool night apparaît 3 fois », « Berserk of glutony s'appelle boushoku no
berserk 2 », « Berserk of glutony n'a pas d'affiche »). Some rows came twice from the first data (a small row with only a
title and a year next to the real one). A double gets dup = the main row: the page leaves it out of the search, Découvrir and
« Ajouter plusieurs d'un coup », and a title saved on it moves to the main row (the page does that itself).

Same title (accents, case, ou/uu and punctuation ignored); the main row is the one AniList ranks (pr), else the one most
sources list (n). A double: not ranked by AniList, at most 4 sources, years at most 1 apart, and not a new anime with an old
title (a double announced or airing while the main row is older than 2025 and not airing). A double with no year must be the
same kind (series / film / other) as the main row. Doubles found by hand: MANUAL.
The main row gets the double's names (search finds it with them), and its sprite (i), HD poster (h), French poster
(posters_fr.json) and summary (info) when it has none. Rows already marked are left as they are. Weekly-safe.
  python3 dedupe.py DIR [--apply]"""
import json, os, re, sys, unicodedata, collections, glob
DIR = sys.argv[1]
APPLY = '--apply' in sys.argv
MANUAL = {12167: 4864, 15192: 4864}     # Berserk of Gluttony: the 2023 season once more; « Boushoku no Berserk 2 » = its season 2 (April 2027)
# 2026-12-03 (the owner's comment « il est disponible sur crunchyroll »): the same 2026 anime under other spellings, found because they
# share AniList's Japanese title and JustWatch entry: Magic Repo Man (13509) and Dandivine (15534, the row with the poster and episodes)
MANUAL.update({13510: 13509, 15561: 13509, 11379: 15534, 15535: 15534, 15536: 15534})
# Fool Night (Netflix ONA, all 12 episodes out on 2026-11-26, AniList 213457): what the main row says
FIX = {9548: {'e': 12, 'd1': [2026, 11], 'd2': [2026, 11]}}
# 2026-12-03 full check (the owner: « re vérifie tous les animes … nom, affiche, plateforme … nombre d'épisodes et de saisons »):
# the same anime twice, checked against AniList (main row = the one holding the AniList entry that aired, or the one AniList ranks)
MANUAL.update({9919: 7909, 15017: 1901, 14807: 429, 14772: 4659, 14859: 4666, 14847: 4669, 14798: 4672, 4673: 16002,
               14842: 4678, 4800: 14947, 14808: 5029, 5065: 15454, 5146: 15064, 8156: 5539, 6461: 15614, 15838: 6549,
               7524: 15854, 7528: 13812, 7942: 11503, 15374: 8033, 8267: 11561, 9701: 8587, 15885: 8587, 16049: 8717,
               13994: 9678, 15844: 9678, 16097: 4657, 9712: 986, 15545: 1893, 14994: 3169, 15098: 2850, 14792: 390,
               4751: 2312, 9731: 113, 15204: 237})   # 15204: Bleach TYBW 4th part (Kashin-tan, 10 episodes, July 2026)
# Seasons / episodes found wrong on 2026-12-03 (checked against AniList): audit/caps.json, applied while still wrong
# (refresh_platforms_lib.apply_caps, also run after the weekly season count).
rows = json.load(open(os.path.join(DIR, 'animes.json'), encoding='utf-8'))
PF = os.path.join(DIR, 'posters_fr.json')
fp = json.load(open(PF, encoding='utf-8'))


def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]', '', s.replace('ou', 'o').replace('uu', 'u'))


def kind(r):
    c = r.get('c') or [0, 0, 0]
    return 'TV' if c[0] else 'FILM' if len(c) > 1 and c[1] else 'OTHER'


groups = collections.defaultdict(list)
for k, r in enumerate(rows):
    if norm(r['t']) and r.get('dup') is None: groups[norm(r['t'])].append(k)
pairs = dict(MANUAL)
for ks in groups.values():
    if len(ks) < 2: continue
    ranked = [k for k in ks if rows[k].get('pr')]
    main = min(ranked, key=lambda k: rows[k]['pr']) if ranked else max(ks, key=lambda k: (rows[k].get('n', 0), 'i' in rows[k], -k))
    M = rows[main]
    for k in ks:
        r = rows[k]
        if k == main or k in pairs or r.get('pr') or r.get('n', 0) > 4: continue
        if r.get('y') and M.get('y') and abs(r['y'] - M['y']) > 1: continue
        if r.get('st2') in ('on', 'up') and M.get('y') and M['y'] <= 2024 and M.get('st2') not in ('on', 'up', 'nx'): continue
        if kind(r) != kind(M) and (kind(M) != 'TV' or not r.get('y')): continue
        pairs[k] = main
# Rule 2, later seasons on a row of their own (the owner's « Boushoku no Berserk 2 »; Fire Force, Hell's Paradise, Classroom of the
# Elite…): a row with no AniList rank and at most 2 sources, not a film, whose title is a name of exactly one row AniList ranks
# (its title, one of its names, or its French name), a series of the same start year or before.
FRT = {}
if os.path.exists(os.path.join(DIR, 'fr_titles.json')):
    FRT = json.load(open(os.path.join(DIR, 'fr_titles.json'), encoding='utf-8'))
named, late = collections.defaultdict(set), {}
# different works under a name of a bigger row: Robotech: The Masters (not Macross), Kokuhaku (HoneyWorks), Kikkou no Quarter,
# Bakugan (2023 reboot), Tenchi Universe (its own continuity)
NOT_DUP = {11715, 12527, 15568, 15166, 14831}
for k, r in enumerate(rows):
    if not r.get('pr') or r.get('dup') is not None: continue
    for x in [r['t']] + (r.get('s') or []) + ([FRT[str(k)]] if str(k) in FRT else []):
        if norm(x): named[norm(x)].add(k)
for k, r in enumerate(rows):
    if k in pairs or r.get('pr') or r.get('n', 0) > 2 or r.get('dup') is not None or kind(r) == 'FILM': continue
    ms = named.get(norm(r['t'])) or named.get(norm(re.sub(r'\s*\((?:19|20)\d\d[^)]*\)\s*$', '', r['t']))) or set()   # « Sousou no Frieren (2027) »
    if len(ms) != 1: continue
    m = next(iter(ms)); M = rows[m]
    if m == k or kind(M) != 'TV': continue
    if r.get('y') and M.get('y') and r['y'] < M['y'] - 1: continue
    if k in NOT_DUP: continue
    if r.get('st2') in ('on', 'up') and M.get('y') and M['y'] <= 2024 and M.get('st2') not in ('on', 'up', 'nx'): continue   # a new anime of an old title (Hokuto no Ken 2027)
    late[k] = m
many = collections.Counter(late.values())
pairs.update({k: m for k, m in late.items() if many[m] <= 2})     # a row that would take 3 or more is a collection (Japan Animator Expo shorts, Pokémon shorts): left alone
pairs = {k: m for k, m in pairs.items() if rows[k].get('dup') is None and rows[m].get('dup') is None}
def end(m, seen=()):                     # a main row that is itself a double: its own main row
    while m in pairs and m not in seen: seen += (m,); m = pairs[m]
    return m
pairs = {k: end(m) for k, m in pairs.items()}
pairs = {k: m for k, m in pairs.items() if k != m}
for k, r in enumerate(rows):            # doubles marked before whose main row is now a double
    if r.get('dup') is not None and r['dup'] in pairs: r['dup'] = pairs[r['dup']]

info = {}
def chunk(n):
    if n not in info:
        f = os.path.join(DIR, 'info', f'a{n}.json')
        info[n] = [json.load(open(f, encoding='utf-8')) if os.path.exists(f) else {}, False]
    return info[n]

got = collections.Counter()
for k, m in sorted(pairs.items()):
    r, M = rows[k], rows[m]
    r['dup'] = m
    have = {norm(x) for x in [M['t']] + (M.get('s') or [])}
    for x in [r['t']] + (r.get('s') or []):
        if norm(x) and norm(x) not in have: M.setdefault('s', []).append(x); have.add(norm(x)); got['names'] += 1
    for f in ('i', 'h'):
        if f not in M and f in r: M[f] = r[f]; got[f] += 1
    if str(m) not in fp['rows'] and str(k) in fp['rows']: fp['rows'][str(m)] = fp['rows'][str(k)]; got['poster_fr'] += 1
    cm, ck = chunk(m // 512), chunk(k // 512)
    if not (cm[0].get(str(m)) or {}).get('d') and (ck[0].get(str(k)) or {}).get('d'):
        cm[0][str(m)] = ck[0][str(k)]; cm[1] = True; got['summary'] += 1
for k, f in FIX.items():
    if rows[k].get('e') is None: rows[k].update(f)     # once (2026-12-03); later data wins
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import refresh_platforms_lib
got['caps'] = refresh_platforms_lib.apply_caps(rows)
# Episodes of rows with no TV season (ONA, OVA, web series: Cyberpunk, Le Quotidien du Roi Immortel…) and of rows that
# had seasons but no episode count: the sum of their AniList entries' episodes (full.anime.json), only entries out
# before this year's summer so that no airing one counts. Never replaces a number already there.
FULL = os.path.join(DIR, 'full.anime.json')
if os.path.exists(FULL):
    import datetime
    lim = (datetime.date.today().year, datetime.date.today().month - 4)
    by = collections.defaultdict(list)
    for x in json.load(open(FULL, encoding='utf-8')): by[x[2]].append(x)
    for k, r in enumerate(rows):
        if r.get('e') or r.get('dup') is not None or r.get('st2') in ('on', 'up'): continue
        c = r.get('c') or [0, 0, 0]
        if c[0] == 0 and len(c) > 1 and c[1]: continue     # a film (its OVA / ONA are extras)
        kinds = ('TV', 'ONA', 'OVA', 'TV_SHORT') if c[0] == 0 else ('TV', 'TV_SHORT')
        ents = [x for x in by.get(k, []) if x[3] in kinds]
        if not ents or any(not x[4] or not x[5] or not x[5][0] or tuple(x[5][:2]) > lim for x in ents): continue
        if sum(x[4] for x in ents) < 2: continue          # one episode: a film-like special, nothing to count
        r['e'] = sum(x[4] for x in ents); got['episodes'] += 1
print('doubles', len(pairs), dict(got))
for k, m in sorted(pairs.items(), key=lambda x: x[1]):
    print(f"  {k} {rows[k]['t'][:40]} ({rows[k].get('y')}) -> {m} {rows[m]['t'][:40]} ({rows[m].get('y')})")
if APPLY:
    P = os.path.join(DIR, 'animes.json')
    with open(P + '.part', 'w', encoding='utf-8') as fo:
        fo.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in rows) + "\n]\n")
    os.replace(P + '.part', P)
    json.dump(fp, open(PF + '.part', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); os.replace(PF + '.part', PF)
    for n, (d, ch) in info.items():
        if ch:
            f = os.path.join(DIR, 'info', f'a{n}.json')
            json.dump(d, open(f + '.part', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); os.replace(f + '.part', f)
            print('summary file changed: info/a%d.json' % n)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # split_db.py is one folder up
    import split_db; split_db.main(DIR)
