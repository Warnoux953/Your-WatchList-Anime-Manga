"""adn.json: French release times on ADN (and Crunchyroll's usual one) for the animes airing now.
ADN's public calendar (gw.api.animationdigitalnetwork.com/video/calendar?date=YYYY-MM-DD) gives, per day, the episodes
it puts online with their exact time. Each ADN show is matched to an airing row of airing.json (build_airing.py), and the
gap between the Japanese broadcast and the ADN release is kept: rows {row: [seconds after the Japanese time, "vf,vostf"]}.
The page adds that gap to the Japanese times, so tiles and the calendar show the ADN time.
usage: python3 build_adn.py DIR   (DIR holds airing.json, animes-core.json, animes-names.json); run after build_airing.py"""
import json, os, sys, time, re, unicodedata, datetime, urllib.request, statistics
DIR = sys.argv[1]
WEEK = 7 * 86400
norm = lambda s: re.sub(r'[^0-9a-z]', '', unicodedata.normalize('NFKD', (s or '').lower()).encode('ascii', 'ignore').decode())


def day(d):
    u = f'https://gw.api.animationdigitalnetwork.com/video/calendar?date={d}'
    for a in range(4):
        try:
            req = urllib.request.Request(u, headers={'Accept': 'application/json', 'User-Agent': 'watchlist-builder/1.0',
                                                     'x-target-distribution': 'fr'})
            return json.load(urllib.request.urlopen(req, timeout=30)).get('videos') or []
        except Exception as e:
            print('retry', d, e, flush=True); time.sleep(3 * (a + 1))
    return None


air = json.load(open(os.path.join(DIR, 'airing.json')))['rows']
core = json.load(open(os.path.join(DIR, 'animes-core.json'), encoding='utf-8'))
names = json.load(open(os.path.join(DIR, 'animes-names.json'), encoding='utf-8'))
cand = {}                                   # airing row -> its normalized names
for k in air:
    k = int(k)
    ns = [core[k]['t']] + (names[k] if k < len(names) and isinstance(names[k], list) else [])
    cand[k] = {n for n in (norm(x) for x in ns) if len(n) >= 4}


def row_of(show):
    ts = [norm(show.get('originalTitle')), norm(show.get('title')), norm(show.get('shortTitle'))]
    ts = [t for t in ts if len(t) >= 4]
    for t in ts:                            # same name
        for k, ns in cand.items():
            if t in ns:
                return k
    best = None                             # "Dr. STONE SCIENCE FUTURE" starts with "Dr. Stone"
    for t in ts:
        for k, ns in cand.items():
            for n in ns:
                if len(n) >= 6 and t.startswith(n) and (best is None or len(n) > best[0]):
                    best = (len(n), k)
    return best[1] if best else None


today = datetime.date.today()
vids, bad = [], 0
for i in range(-7, 8):
    v = day((today + datetime.timedelta(days=i)).isoformat())
    if v is None:
        bad += 1; continue
    vids += [x for x in v if x.get('type') == 'EPS' and isinstance(x.get('show'), dict)]
    time.sleep(0.6)
if bad > 7:
    sys.exit(f'ADN calendar unreachable ({bad} days failed): adn.json left as it was')
gaps, langs, shows = {}, {}, {}
for x in vids:
    k = row_of(x['show'])
    shows[x['show'].get('title')] = k
    if k is None:
        continue
    try:
        n = int(x.get('shortNumber') or re.sub(r'\D', '', x.get('number') or ''))
        t = datetime.datetime.fromisoformat(x['releaseDate'].replace('Z', '+00:00')).timestamp()
    except Exception:
        continue
    a = air[str(k)]
    jp = a[0] + (n - a[1]) * WEEK           # Japanese time of that episode
    g = t - jp
    if not -7200 <= g <= 8 * 86400:          # numbered differently on ADN: keep the slot in the week
        g = (g + 7200) % WEEK - 7200
    gaps.setdefault(k, []).append(g)
    langs.setdefault(k, set()).update(l for l in (x.get('languages') or []) if l in ('vf', 'vostf'))
rows = {str(k): [int(statistics.median(v)), ','.join(sorted(langs.get(k) or [])), 'adn'] for k, v in gaps.items()}
# Crunchyroll's calendar cannot be read by a robot: animes it has in France (info files of the fiche) get its usual
# delay, one hour after the Japanese broadcast (checked by the owner on Black Clover); the page says "vers" for these
import glob
cr = set()
for f in glob.glob(os.path.join(DIR, 'info', 'a*.json')):
    for k, o in json.load(open(f, encoding='utf-8')).items():
        if o and o.get('fr') and any(str(l[0]).lower().strip() == 'crunchyroll' for l in o.get('w') or []):
            cr.add(k)
for k in air:
    if k not in rows and k in cr:
        rows[k] = [3600, '', 'cr']
json.dump({'at': int(time.time()), 'rows': rows}, open(os.path.join(DIR, 'adn.json'), 'w'), separators=(',', ':'))
print('ADN episodes', len(vids), 'shows', len(shows), 'rows', len(rows), 'ADN', sum(v[2] == 'adn' for v in rows.values()))
print('not matched:', sorted(str(t) for t, k in shows.items() if k is None)[:40])
for k, v in list(rows.items())[:40]:
    print(core[int(k)]['t'][:40], round(v[0] / 3600, 2), 'h', v[1])
