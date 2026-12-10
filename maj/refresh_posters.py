"""Weekly poster refresh, step of the Monday task (the owner, 2026-11-30: « Affiches à jour chaque lundi »).
Rows that still show a Japanese poster (announced animes, AniList covers, JustWatch France entries whose poster is
Japan's own) are looked up again on JustWatch. When France or the USA now has a poster in Latin letters, it goes
into new poster sheets; the uploaded sheets are never touched.
Rules = choose_en.py: the US poster when France's is Japan's, or when France and the USA use the same name, or when
the USA keeps the romaji name and the shown name is not French; else the French one. A row JustWatch France does not
have: the US poster unless it is Japan's (strict name match, refresh_platforms_lib.pick).
SRC (poster_src.json {row: {"u": posterUrl, "jp": true when it is the poster Japan's JustWatch shows too}}) = rows that
already show a JustWatch poster. Checked: rows not in SRC (announced, airing, next season announced, or popular), and
rows whose poster is Japan's ("jp"), in case JustWatch now has a localized one. A row with no JustWatch poster takes
the French one even when Japan shows the same (as in v80); JustWatch often uses one poster for every country.
Writes WORK/new/<row>.webp, WORK/sheets/F<n>.webp + WORK/sheets/rows_new.json {row: place},
WORK/chosen.json {row: {"u", "jp"}} to merge into SRC once the sheets are uploaded.
usage: python3 refresh_posters.py ANIMES.json FR_TITLES.json POSTERS_FR.json DONE.json WORK [MAX]"""
import io, json, os, re, sys, threading, time, unicodedata, urllib.request, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # refresh_platforms_lib.py
import refresh_platforms_lib as jw
AJ, FT, PFJ, DJ, WORK = sys.argv[1:6]
MAX = int(sys.argv[6]) if len(sys.argv) > 6 else 1200
A = json.load(open(AJ, encoding='utf-8')); FRT = json.load(open(FT, encoding='utf-8'))
PF = json.load(open(PFJ)); DONE = json.load(open(DJ)) if os.path.exists(DJ) else {}
os.makedirs(os.path.join(WORK, 'new'), exist_ok=True)
pid = lambda u: (re.search(r'/poster/(\d+)/', u or '') or [None, None])[1]
nm = lambda s: re.sub(r'[^0-9a-z]', '', unicodedata.normalize('NFKD', (s or '').lower()))
FRW = re.compile(r"(^|[\s'’])(le|la|les|l|un|une|des|du|de|d|et|à|au|aux|mon|ma|mes|ton|ta|tes|son|sa|ses|moi|toi|quand|je|tu|il|elle|nous|vous|sur|dans|pour|qui|que|ne|pas|est|sont|avec|sans|chez|vers|ce|cette|ces|nos|vos|notre|votre|leur|leurs)(?=[\s'’,!?.:]|$)|[éèêàùçôîœâû]", re.I)
shown = lambda k: FRT.get(str(k)) or A[k]['t']
H = {'content-type': 'application/json', 'User-Agent': 'watchlist-builder/1.0'}
def gql(q, v=None):   # through refresh_platforms_lib: stops at JustWatch's « too many requests »
    d = jw.gql(q, v or {})
    return None if d is None else (d or {})
LOC = {'fr': 'country:FR,language:"fr"', 'us': 'country:US,language:"en"', 'jp': 'country:JP,language:"ja"'}
NODE = '{id ' + ' '.join(f'... on {t}{{{a}:content({l}){{posterUrl title originalTitle}}}}' for t in ('Show', 'Movie') for a, l in LOC.items()) + '}'
QUS = '''query($q:String!){popularTitles(country:US,first:6,filter:{searchQuery:$q}){edges{node{id objectType content(country:US,language:"en"){title originalTitle originalReleaseYear posterUrl genres{shortName}} jp:content(country:JP,language:"ja"){posterUrl}}}}}'''

REFUSED = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'donnees', 'posters_refuses.json')))
STAT = {}   # row: the language of the JustWatch poster it ends with (counts)
def choose(k):
    """{"u": posterUrl, "jp": bool} to use for row k, or None (nothing better than what it shows)."""
    r = A[k]; french = bool(FRW.search(shown(k))); cur = (DONE.get(str(k)) or {}).get('u')
    n = jw.find(r)
    if n:
        d = gql('{n:node(id:' + json.dumps(n['id']) + ')' + NODE + '}')
        e = (d or {}).get('n') or {}
        fr, us, jp = (e.get(a) or {} for a in ('fr', 'us', 'jp'))
        f, u, j = pid(fr.get('posterUrl')), pid(us.get('posterUrl')), pid(jp.get('posterUrl'))
        no = REFUSED.get(str(k), [])               # posters checked by eye and refused (fan edits, Japanese text, other season)
        if f in no: f = None
        if u in no: u = None
        pick = None   # the owner, 2026-12-10: French official poster first, then English, Japanese last
        if f and f != j:
            pick = {'u': fr['posterUrl'], 'jp': False}
        elif u and u != j:
            pick = {'u': us['posterUrl'], 'jp': False}
        elif f and not cur:                        # no JustWatch poster yet: France's, even when it is Japan's too
            pick = {'u': fr['posterUrl'], 'jp': True}
        if pick: pick['fr'] = pick['u'] == fr.get('posterUrl') and f != j
        STAT[k] = 'fr' if f and f != j and pid((pick or {}).get('u') or cur) == f else 'us' if u and u != j and pid((pick or {}).get('u') or cur) == u else 'jp' if (pick or cur) else '-'
        if pick and pid(pick['u']) != pid(cur): return pick
        return None
    if n is False or cur: return None              # not reached (try next week), or already a JustWatch poster
    v = re.sub(r"\s+", " ", re.sub(r"[:;!?.]", " ", r["t"].replace("uu", "u").replace("ou", "o"))).strip()
    for q in dict.fromkeys([r['t']] + [s for s in r.get('s', []) if jw.lat(s)][:2] + [v]):
        d = gql(QUS, {'q': q})
        ed = ((d or {}).get('popularTitles') or {}).get('edges')
        if not ed: continue
        m = jw.pick(ed, r)
        if m:
            c = m.get('content') or {}
            if c.get('posterUrl') and pid(c['posterUrl']) != pid((m.get('jp') or {}).get('posterUrl')): return {'u': c['posterUrl'], 'jp': False}
            return None
    return None

def fit(b):
    from PIL import Image
    im = Image.open(io.BytesIO(b)).convert('RGB')
    w, h = im.size; s = max(420 / w, 595 / h); im = im.resize((round(w * s), round(h * s)), Image.LANCZOS)
    x, y = (im.width - 420) // 2, (im.height - 595) // 2
    return im.crop((x, y, x + 420, y + 595))
def download(k, url):
    u = 'https://images.justwatch.com' + url.replace('{profile}', 's592').replace('{format}', 'webp')
    for t in range(4):
        try:
            b = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'watchlist-builder/1.0'}), timeout=40).read()
            fit(b).save(os.path.join(WORK, 'new', f'{k}.webp'), 'WEBP', quality=75, method=6); return True
        except Exception:
            time.sleep(2 + 4 * t)
    return False

# ALL=1: every row with French platforms, a JustWatch poster or in AniList's top 5000, to put the French poster first (2026-12-10)
ALL = set()
if os.environ.get('ALL'):
    PL = json.load(open(os.path.join(os.path.dirname(AJ), 'plats.json')))
    ALL = {k for v in PL.values() for k in v} | {int(k) for k in DONE} | {k for k, r in enumerate(A) if (r.get('pr') or 10 ** 9) <= 5000 or r.get('st2')}
cand = [k for k, r in enumerate(A) if k in ALL or (str(k) not in DONE and (r.get('st2') in ('up', 'nx', 'on') or (r.get('pr') or 10 ** 9) <= 2500))
        or (DONE.get(str(k)) or {}).get('jp')]
cand = sorted(cand, key=lambda k: (A[k].get('pr') or 10 ** 9, k))[:MAX]
chosen, lock = {}, threading.Lock()
def job(k):
    c = choose(k)
    if c and (os.environ.get('SITE') or download(k, c['u'])):
        with lock: chosen[str(k)] = c
with cf.ThreadPoolExecutor(6) as ex:
    for i, _ in enumerate(ex.map(job, cand)):
        if (i + 1) % 200 == 0: print(time.strftime('%H:%M:%S'), i + 1, '/', len(cand), 'new posters', len(chosen), flush=True)
json.dump(chosen, open(os.path.join(WORK, 'chosen.json'), 'w', encoding='utf-8'), ensure_ascii=False)
json.dump(STAT, open(os.path.join(WORK, 'stat.json'), 'w'))
if os.environ.get('SITE'):
    print('checked', len(cand), 'new posters', len(chosen)); sys.exit()
from PIL import Image
# new sheets after the last uploaded one (same as build_fr_replace.py): the most popular first
out = os.path.join(WORK, 'sheets'); os.makedirs(out, exist_ok=True)
start = len(PF['sheets']) * 16; order = sorted((int(k) for k in chosen), key=lambda k: (A[k].get('pr') or 10 ** 9, k)); place = {}
for n in range(0, len(order), 16):
    sheet = Image.new('RGB', (1680, 2380), (17, 24, 39))
    for j, k in enumerate(order[n:n + 16]):
        sheet.paste(Image.open(os.path.join(WORK, 'new', f'{k}.webp')).convert('RGB'), ((j % 4) * 420, (j // 4) * 595)); place[str(k)] = start + n + j
    sheet.save(os.path.join(out, f'F{(start + n) // 16}.webp'), 'WEBP', quality=75, method=6)
json.dump(place, open(os.path.join(out, 'rows_new.json'), 'w'), separators=(',', ':'))
print('checked', len(cand), 'new posters', len(chosen), 'new sheets', (len(order) + 15) // 16, 'first sheet F%d' % (start // 16) if order else '')
