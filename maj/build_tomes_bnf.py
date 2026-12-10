"""French volumes from the BnF catalogue (dépôt légal) for mangas that French Wikipedia doesn't cover.
Merges into DIR/tomes.json {row: [Japan, France]}; cache STATE/bnf_tomes.json {row: [France, checked date]}.
usage: python3 build_tomes_bnf.py DIR STATE [minutes]   (DEBUG=title1|title2 prints the groups found)"""
import datetime, html, json, os, re, sys, time, unicodedata, urllib.parse, urllib.request
UA = {'User-Agent': 'watchlist-builder/1.0 (personal project; weekly)'}
PAUSE = float(os.environ.get('PAUSE', '0.6'))
YEAR = datetime.date.today().year

def get(url, tries=3):
    for k in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode('utf-8', 'replace')
        except Exception as e:
            print('  retry', k, e, flush=True); time.sleep(5 * (k + 1))
    return None

def norm(s):
    s = unicodedata.normalize('NFKD', html.unescape(s or '')).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\b(the|le|la|les|l)\b', ' ', re.sub(r"[^a-z0-9]+", ' ', s))
    return ' '.join(s.split())

def sub(rec, tag, code):
    out = []
    for f in re.findall(r'<(?:\w+:)?datafield[^>]*tag="%s"[^>]*>(.*?)</(?:\w+:)?datafield>' % tag, rec, re.S):
        out += re.findall(r'<(?:\w+:)?subfield[^>]*code="%s"[^>]*>(.*?)</(?:\w+:)?subfield>' % code, f, re.S)
    return [html.unescape(x).strip() for x in out]

def num(v):
    m = re.search(r'\d{1,3}', v or ''); return int(m.group()) if m else None

def records(q, pages=2):
    out = []
    for p in range(pages):
        cql = 'bib.title all "%s" and bib.doctype any "a"' % q.replace('"', ' ')
        t = get('https://catalogue.bnf.fr/api/SRU?version=1.2&operation=searchRetrieve&recordSchema=unimarcxchange&maximumRecords=50&startRecord=%d&query=%s' % (1 + 50 * p, urllib.parse.quote(cql)))
        time.sleep(PAUSE)
        if not t: break
        recs = re.findall(r'<(?:\w+:)?record\b[^>]*>.*?</(?:\w+:)?record>', t, re.S)
        recs = [r for r in recs if 'datafield' in r]
        out += recs
        n = re.search(r'numberOfRecords>(\d+)', t)
        if not recs or not n or 50 * (p + 1) >= int(n.group(1)): break
    return out

def groups(recs):
    """series title -> set of volume numbers already out"""
    g = {}
    for r in recs:
        d = sub(r, '214', 'd') + sub(r, '210', 'd')
        ys = [int(y) for y in re.findall(r'(?:19|20)\d\d', ' '.join(d))]
        if ys and min(ys) > YEAR: continue
        pairs = list(zip(sub(r, '461', 't'), sub(r, '461', 'v'))) + list(zip(sub(r, '225', 'a'), sub(r, '225', 'v')))
        a = sub(r, '200', 'a'); h = sub(r, '200', 'h'); e = sub(r, '200', 'e')
        if a and h: pairs.append((a[0] + (' ' + e[0] if e else ''), h[0]))
        for t, v in pairs:
            n = num(v)
            if n is not None and n < 400: g.setdefault(norm(t), set()).add(n)
    return g

def best(g, q, jp, exact=False):
    qs = set(norm(q).split())
    if not qs: return 0, None
    cand = [(k, v) for k, v in g.items() if qs <= set(k.split())]
    if not jp or exact: cand = [kv for kv in cand if set(kv[0].split()) == qs]   # Japan count unknown: the exact title only
    cand.sort(key=lambda kv: (set(kv[0].split()) != qs, -len(kv[1])))
    for k, v in cand:
        fr = max(v)
        if jp and fr > jp + 1: continue          # another work (light novel, other series)
        return min(fr, jp or fr), k
    return 0, None

if __name__ == '__main__':
    DIR, ST = sys.argv[1], sys.argv[2]
    budget = float(sys.argv[3] if len(sys.argv) > 3 else 40) * 60; t0 = time.time()
    if os.environ.get('DEBUG'):
        for q in os.environ['DEBUG'].split('|'):
            t, _, jp = q.partition('=')
            recs = records(t)
            if recs and q == os.environ['DEBUG'].split('|')[0]: print(recs[0][:3000])
            g = groups(recs)
            print('==', t, len(recs), 'records ->', best(g, t, int(jp or 0)))
            for k, v in sorted(g.items(), key=lambda kv: -len(kv[1]))[:8]: print('   ', k, '|', len(v), 'max', max(v))
        sys.exit()
    mangas = json.load(open(os.path.join(DIR, 'mangas.json'), encoding='utf-8'))
    tomes = json.load(open(os.path.join(DIR, 'tomes.json')))
    frt = json.load(open(os.path.join(DIR, 'fr_titles_m.json'), encoding='utf-8'))
    mup = os.path.join(DIR, 'mu_counts.json')
    mu = json.load(open(mup))['rows'] if os.path.exists(mup) else {}     # ongoing mangas: [chapters, volumes] from MangaUpdates
    jpof = lambda i: mangas[i].get('vo') or (tomes.get(str(i)) or [0])[0] or (mu.get(str(i)) or [0, 0])[1] or 0
    cp = os.path.join(ST, 'bnf_tomes.json')
    cache = json.load(open(cp)) if os.path.exists(cp) else {}
    rows = [i for i, x in enumerate(mangas) if (jpof(i) or x.get('ch') or str(i) in mu) and not (str(i) in tomes and tomes[str(i)][1])]
    rows.sort(key=lambda i: (cache.get(str(i), [0, ''])[1], -(mangas[i].get('n') or 0)))   # never checked / oldest first, popular first
    done = 0
    for i in rows:
        if time.time() - t0 > budget: break
        x = mangas[i]; jp = jpof(i)
        fr = 0
        names = [n for n in dict.fromkeys([frt.get(str(i)), x['t']]) if n and re.search('[A-Za-z]{2}', n)]
        heads = [n.split(':')[0].strip() for n in names if ':' in n]   # « Mushoku Tensei: Jobless Reincarnation » is « Mushoku Tensei » in France
        for q in names + [h for h in dict.fromkeys(heads) if len(h) >= 6 and h not in names]:
            fr, k = best(groups(records(q)), q, jp, exact=q not in names)
            if fr: break
        cache[str(i)] = [fr, datetime.date.today().isoformat()]; done += 1
        if done % 100 == 0:
            print(time.strftime('%H:%M:%S'), done, 'checked, in France', sum(1 for v in cache.values() if v[0]), flush=True)
            json.dump(cache, open(cp, 'w'), separators=(',', ':'))
    json.dump(cache, open(cp, 'w'), separators=(',', ':'))
    add = 0
    for k, (fr, _) in cache.items():
        i = int(k)
        if fr and i < len(mangas) and not (k in tomes and tomes[k][1]):
            tomes[k] = [tomes[k][0] if k in tomes and tomes[k][0] else jpof(i), fr]; add += 1
    json.dump(tomes, open(os.path.join(DIR, 'tomes.json'), 'w'), separators=(',', ':'))
    print('checked', done, '/', len(rows), '| added from BnF', add, '| tomes.json', len(tomes), 'in France', sum(1 for v in tomes.values() if v[1]))
