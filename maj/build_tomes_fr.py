"""Volumes out in Japan and in France for each manga, from French Wikipedia (its volume tables, template TomeBD:
one row per volume with its Japanese and French release dates). Rows are matched to their French Wikipedia page through
Wikidata (AniList / MyAnimeList manga ids). No AI anywhere.
Writes DIR/tomes.json {row: [volumes out in Japan, volumes out in France]} (France 0 = not published in France).
usage: python3 build_tomes_fr.py DIR FULL_MANGA.json"""
import datetime, json, os, re, sys, time, urllib.parse, urllib.request
DIR, FULL = sys.argv[1:3]
UA = {'User-Agent': 'watchlist-builder/1.0 (personal project; weekly)'}
PAUSE = float(os.environ.get('PAUSE', '0.5'))

def get(url, tries=4):
    for t in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read().decode('utf-8')
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(5 + 15 * t)
        except Exception:
            time.sleep(5 + 15 * t)
    return None

def sparql(prop):
    q = 'SELECT ?id ?a WHERE { ?i wdt:%s ?id . ?a schema:about ?i ; schema:isPartOf <https://fr.wikipedia.org/> . }' % prop
    t = get('https://query.wikidata.org/sparql?format=json&query=' + urllib.parse.quote(q))
    out = {}
    for b in (json.loads(t)['results']['bindings'] if t else []):
        out[b['id']['value']] = urllib.parse.unquote(b['a']['value'].split('/wiki/', 1)[1]).replace('_', ' ')
    return out

MOIS = {m: i + 1 for i, m in enumerate('janvier février mars avril mai juin juillet août septembre octobre novembre décembre'.split())}
TODAY = datetime.date.today()
def out_by(s):
    """True when the date written in s is today or before (a volume only announced is not counted)"""
    s = re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>', '', s or '', flags=re.S)
    y = re.search(r'\b(19[5-9]\d|20\d\d)\b', s)
    if not y: return False
    y = int(y.group(1)); m = next((v for k, v in MOIS.items() if k in s.lower()), 1)
    d = re.search(r'\{\{date-?\|(\d{1,2})(?:er)?\|', s, re.I) or re.search(r'\b(\d{1,2})(?:er)?\s+[a-zéû]+\s+\d{4}', s)
    try: return datetime.date(y, m, int(d.group(1)) if d else 1) <= TODAY
    except ValueError: return datetime.date(y, m, 1) <= TODAY

def count(text):
    """[Japan, France]: the highest volume number already out in each country, for the first series of the page (the
    numbers start again at 1 for a spin-off further down), or None when the page has no volume table"""
    heads = [m.start() for m in re.finditer(r'\{\{\s*TomeBD/Ent[êe]te', text)]
    if not heads: return None
    nxt = re.search(r'\{\{\s*TomeBD\s*\n', text[heads[0]:])           # the header ends where the first volume starts
    head = text[heads[0]:heads[0] + (nxt.start() if nxt else 2000)]
    langs = dict(re.findall(r'langue_(\d)\s*=\s*([^\n|]+)', head))
    ja = next((n for n, l in langs.items() if 'japon' in l.lower()), '1')
    fr = next((n for n, l in langs.items() if 'fran' in l.lower()), None)
    j = f = last = 0
    for b in re.split(r'\{\{\s*TomeBD\s*\n', text[heads[0]:])[1:]:
        v = re.search(r'\|\s*volume\s*=\s*(\d+)', b)
        if not v: continue
        v = int(v.group(1))
        if v < last and v <= 1: break                      # a spin-off series starts
        last = max(last, v)
        if out_by((re.search(r'sortie_%s\s*=([^\n]*)' % ja, b) or [None, ''])[1] or (re.search(r'sortie\s*=([^\n]*)', b) or [None, ''])[1]): j = max(j, v)
        if fr and out_by((re.search(r'sortie_%s\s*=([^\n]*)' % fr, b) or [None, ''])[1]): f = max(f, v)
    return [j, f] if j or f else None

def volumes(t):
    """the volume table of an article: its own, or its list page, or the last part of a list cut in several pages"""
    lst = re.search(r'liste_volumes\s*=\s*\[?\[?([^\]\n|]+)', t)
    if lst and lst.group(1).strip():
        t2 = raw(lst.group(1).strip()); time.sleep(PAUSE)
        if t2:
            parts = re.findall(r'\[\[(Liste des [^\]|]*\(\d+(?:e|re|ère)? partie\))', t2)
            if parts and not count(t2):
                t3 = raw(parts[-1]); time.sleep(PAUSE)
                if t3 and count(t3): return count(t3)
            if count(t2): return count(t2)
    return count(t)

raw = lambda t: get('https://fr.wikipedia.org/w/index.php?action=raw&title=' + urllib.parse.quote(t.replace(' ', '_')))

full = json.load(open(FULL, encoding='utf-8'))
mangas = json.load(open(os.path.join(DIR, 'mangas.json'), encoding='utf-8'))
al, mal = sparql('P8731'), sparql('P4087')
print('Wikidata pages', len(al), len(mal), flush=True)
pages, used = {}, set()
for x in sorted(full, key=lambda x: -(x[7] or 0)):          # the most popular entry of each row
    k = x[2]
    if not isinstance(k, int) or str(k) in pages: continue
    p = al.get(str(x[0])) or mal.get(str(x[1]))
    if p and p not in used: pages[str(k)] = p; used.add(p)
res = {}
for i, (k, p) in enumerate(pages.items()):
    t = raw(p); time.sleep(PAUSE)
    if not t: continue
    c = volumes(t)
    vo = (mangas[int(k)].get('vo') if int(k) < len(mangas) else None)
    if c and vo and abs(c[0] - vo) > 2: c = None          # another work's page (light novel, other edition): not used
    if c: res[k] = c
    if (i + 1) % 200 == 0: print(time.strftime('%H:%M:%S'), i + 1, '/', len(pages), 'with volumes', len(res), flush=True)
json.dump(res, open(os.path.join(DIR, 'tomes.json'), 'w'), separators=(',', ':'))
print('pages', len(pages), 'with volumes', len(res), 'in France', sum(1 for v in res.values() if v[1]))
