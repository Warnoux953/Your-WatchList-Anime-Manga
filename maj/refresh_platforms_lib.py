"""JustWatch France lookup shared by refresh_platforms.py and refresh_new.py (keyless GraphQL)."""
import json, os, re, time, unicodedata, urllib.request

Q = '''query($q:String!){popularTitles(country:FR,first:6,filter:{searchQuery:$q}){edges{node{id objectType content(country:FR,language:"fr"){title originalTitle originalReleaseYear shortDescription genres{shortName}} offers(country:FR,platform:WEB){monetizationType package{clearName} standardWebURL audioLanguages} ... on Show{seasons{content(country:FR,language:"fr"){seasonNumber originalReleaseYear}}}}}}}'''
KEEP = {'Anime Digital Network', 'ADN', 'Amazon Prime Video', 'Disney Plus', 'Crunchyroll', 'Netflix', 'Apple TV'}
rom = lambda n: n.replace('ou', 'o').replace('uu', 'u').replace('oo', 'o').replace('wo', 'o').replace('aa', 'a').replace('ii', 'i').replace('ee', 'e')   # Hepburn spelling variants: Koushinryou = Koshinryo
lat = lambda s: re.search(r"[A-Za-z]", s) and all(ord(c) < 0x250 or c in "’–—…☆★♪!?" for c in s)
nm = lambda s: re.sub(r'[^0-9a-z぀-ヿ一-鿿]', '', unicodedata.normalize('NFKD', (s or '').lower()))   # keeps kana and kanji: JustWatch's original titles are often Japanese

BLOCKED = False   # JustWatch answered 429 (it allows about 100 searches per run from GitHub's servers): stop asking
def gql(q, v):
    """JustWatch's GraphQL answer (its "data"), or None if it could not be reached."""
    global BLOCKED
    b = json.dumps({"query": q, "variables": v}).encode()
    for t in range(5):
        if BLOCKED: return None
        try:
            r = urllib.request.urlopen(urllib.request.Request("https://apis.justwatch.com/graphql", data=b,
                headers={"content-type": "application/json", "User-Agent": "watchlist-builder/1.0"}), timeout=30)
            return json.loads(r.read())["data"]
        except Exception as e:
            if getattr(e, 'code', None) == 429: BLOCKED = True; return None
            time.sleep(3 + t * 6)
    return None

def search(q):
    d = gql(Q, {"q": q})
    return None if d is None else d["popularTitles"]["edges"]

# rows whose other names are close to a different anime on JustWatch (checked by hand 2026-11-30)
NOT_SAME = {'Daishikkin Helena', 'Kidou Shinseiki Gundam X', 'Chao Neng Xiao Yingxiong', 'Atom: The Beginning',
            'Eguo', 'Show By Rock!! Short!!'}     # 2026-12-03: got Orange (2016) / the main Show By Rock!! series
# JustWatch names of rows whose own names (romaji, English, AniList's Japanese title) never match it (checked by hand; the owner,
# 2026-12-03: « Nom japonais au lieu d'anglais » on My Dress-Up Darling, then « Oui, tous ceux que je trouve »)
SAME = {'Sono Bisque Doll wa Koi wo Suru': ['Sono bisuku dôru wa koi o suru']}

def similar(a, names):
    import difflib
    if not a: return False
    return a in names or any(len(n) >= 4 and difflib.SequenceMatcher(None, a, n).ratio() >= 0.85 for n in names)

def pick(edges, r):
    """The JustWatch entry that is this row: an animation (a show for TV series) whose French or original title
    matches one of the row's names, released close in time (within a year; 3 years when the name is the same).
    Never only by year: a search for a title JustWatch does not have returns other animes of the same year
    (« Sekiro: No Defeat » got Demon Slayer's summary that way before 2026-11-30)."""
    years = {y for y in (r.get('y'), r.get('y2'), (r.get('d1') or [None])[0]) if y}
    names = {nm(x) for x in [r['t']] + r.get('s', [])} - {''}
    tvonly = (r.get('c') or [0])[0] > 0
    if r.get('t') in NOT_SAME: names = {nm(r['t'])}      # its other names are too close to another anime
    names |= {nm(x) for x in SAME.get(r.get('t'), [])}
    ok = []
    for e in edges:
        n = e['node']; c = n['content'] or {}
        if 'ani' not in [g['shortName'] for g in c.get('genres') or []]: continue
        if tvonly and n['objectType'] != 'SHOW': continue
        tn = {nm(c.get('title')), nm(c.get('originalTitle'))} - {''}
        ok.append((n, c.get('originalReleaseYear'), bool(tn & names or {rom(t) for t in tn} & {rom(x) for x in names}), tn))
    best = [n for n, oy, same, tn in ok       # the same name, released during the row's years (3 years margin)
            if same and (not years or not oy or min(years) - 3 <= oy <= max(years) + 3)]
    if best:                                  # JustWatch may list a title twice: take the entry with platforms
        return max(best, key=lambda n: len(offers(n)))
    for n, oy, same, tn in ok:                # a close name, released within a year of the row
        if not same and years and oy and any(abs(oy - y) <= 1 for y in years) and any(similar(t, names) for t in tn): return n
    return None

def offers(n):
    """Subscription and free offers: the 5 main platforms first, the platform's own link over its Amazon channel.
    Each is [platform, link, note, vf, vost]: vf 1 when a French dub is listed (audioLanguages has fr), 0 if not, None if
    unknown; vost 1 when the Japanese (or Chinese, Korean) voices are listed too, i.e. VOSTFR on a French platform (the owner,
    2026-12-01: « J'aimerai que tu mettes vostfr aussi »), 0 if not, None if unknown (Netflix never lists audio languages)."""
    by, vf, vo = {}, {}, {}
    for o in n.get('offers') or []:
        name = (o['package']['clearName'] or '').strip(); u = o.get('standardWebURL') or ''
        # Apple TV (the owner, 2026-12-03: « Il faudrait Apple TV aussi »): its subscription, and its store (« achat »: buy or rent)
        store = name == 'Apple TV Store' and o['monetizationType'] in ('BUY', 'RENT')
        if o['monetizationType'] not in ('FLATRATE', 'FREE', 'ADS') and not store: continue
        if name in ('Apple TV', 'Apple TV+', 'Apple TV Plus', 'Apple TV Store'): name = 'Apple TV'
        if not u.startswith('https://'): continue
        chan = name.endswith('Amazon Channel')
        base = re.sub(r'\s+(Standard with Ads|with Ads|Amazon Channel|Basic with Ads)$', '', name)
        note = 'achat' if store else 'gratuit' if o['monetizationType'] in ('FREE', 'ADS') else ('via Amazon' if chan else '')
        al = o.get('audioLanguages')
        if al:
            vf[base] = 1 if 'fr' in al or vf.get(base) == 1 else 0
            vo[base] = 1 if any(str(l).split('-')[0] in ('ja', 'zh', 'ko') for l in al) or vo.get(base) == 1 else 0
        cur = by.get(base)
        if cur is None or (cur[2] in ('via Amazon', 'gratuit', 'achat') and note == '') or (cur[2] == 'achat' and note == 'gratuit'):
            by[base] = [base, u, note]
    return [x + [vf.get(x[0]), vo.get(x[0])] for x in sorted(by.values(), key=lambda x: x[0] not in KEEP)[:12]]

# Animes no French platform has (the owner, 2026-12-03: « ceux non disponibles en France tu mets avec un VPN sur quelle plateforme
# ils sont disponibles et dans quel pays », then « que les pays proposent la VF ou VOSTFR »): their offers in these countries,
# only where JustWatch lists French audio (VF) or French subtitles (VOSTFR). Netflix never lists its languages: never shown.
ABROAD = ['BE', 'CH', 'CA', 'US', 'GB', 'JP']
QA = ('query($id:ID!){node(id:$id){... on MovieOrShow{' + ' '.join(
      f'{c}:offers(country:{c},platform:WEB){{monetizationType package{{clearName}} standardWebURL audioLanguages subtitleLanguages}}'
      for c in ABROAD) + '}}}')
MAIN = {'Anime Digital Network', 'ADN', 'Amazon Prime Video', 'Disney Plus', 'Crunchyroll', 'Netflix', 'Apple TV'}

def abroad(n):
    """[[platform, link, note, [[country, vf, vost], ...]], ...] for JustWatch node n outside France, subscription or free
    offers with VF or VOSTFR only; the main platforms when one of them has it, else the others (4 at most); None if
    JustWatch could not be reached. vf / vost: 1 when JustWatch lists French audio / French subtitles there, else 0."""
    d = gql(QA, {"id": n["id"]})
    if d is None: return None
    node = d.get("node") or {}
    by = {}
    for c in ABROAD:
        for o in node.get(c) or []:
            if o["monetizationType"] not in ("FLATRATE", "FREE", "ADS"): continue
            name = (o["package"]["clearName"] or "").strip(); u = o.get("standardWebURL") or ""
            if not u.startswith("https://"): continue
            if name in ("Apple TV+", "Apple TV Plus"): name = "Apple TV"
            chan = name.lower().endswith("amazon channel")
            base = re.sub(r"\s+(standard with ads|with ads|amazon channel|basic with ads)$", "", name, flags=re.I)
            lang = lambda key: {str(l).split("-")[0] for l in (o.get(key) or [])}
            vf, vost = int("fr" in lang("audioLanguages")), int("fr" in lang("subtitleLanguages"))
            p = by.setdefault(base, {"link": None, "chan_only": True, "free": False, "c": {}})
            if not chan and (p["link"] is None or p["chan_only"]): p["link"] = u; p["chan_only"] = False
            elif p["link"] is None: p["link"] = u
            if o["monetizationType"] in ("FREE", "ADS"): p["free"] = True
            cv = p["c"].setdefault(c, [0, 0])
            cv[0] |= vf; cv[1] |= vost
    out = []
    for base, p in by.items():
        cs = [[c, v[0], v[1]] for c, v in p["c"].items() if v[0] or v[1]]
        if not cs: continue
        note = "gratuit" if p["free"] and not p["chan_only"] else "via Amazon" if p["chan_only"] else ""
        out.append([base, p["link"], note, sorted(cs, key=lambda x: ABROAD.index(x[0]))])
    main = [x for x in out if x[0] in MAIN]
    return (main or sorted(out, key=lambda x: -len(x[3]))[:4])

def clean(t):
    import html
    t = html.unescape(re.sub(r"<[^>]+>", " ", t or ""))
    t = re.sub(r"\(Source:[^)]*\)|\[Written by[^\]]*\]|Note:.*$", "", t, flags=re.S | re.I)
    return re.sub(r"\s+", " ", t).strip()

def intro(t, cap=200):
    out = ""
    for x in re.split(r"(?<=[.!?…])\s+", t):
        if out and len(out) + 1 + len(x) > cap: break
        out = (out + " " + x).strip()
        if len(out) >= cap * 0.6: break
    if len(out) > cap + 60:
        cut = out.rfind(",", 0, cap)
        out = (out[:cut] if cut > 80 else out[:cap].rsplit(" ", 1)[0]) + "…"
    return out

def update_info(e, n, offs, ab):
    """Write JustWatch's answer for one row into its info entry e (n: node or None if JustWatch has no such title; offs:
    offers(n); ab: abroad(n), None when not fetched or not reached): platforms (w, fr), offers abroad (wx) when no French
    platform has it, and JustWatch's French summary when the row only had an English one or none (iv goes up, so the page
    writes a new accroche). Returns True if e changed."""
    old = json.dumps(e, sort_keys=True)
    if n:
        e["w"] = offs; e["fr"] = 1
        if offs: e.pop("wx", None)
        elif ab is not None:
            if ab: e["wx"] = ab
            else: e.pop("wx", None)
        desc = clean((n.get("content") or {}).get("shortDescription"))
        if desc and (e.get("en") or not e.get("d")):
            e["d"] = intro(desc)
            if len(desc) > len(e["d"]): e["f"] = desc[:2500]
            else: e.pop("f", None)
            e.pop("en", None); e["iv"] = e.get("iv", 0) + 1
    else:
        if e.get("fr"): e["w"] = []          # was in France, now nowhere
        e.pop("wx", None)
    return json.dumps(e, sort_keys=True) != old

def find(r, deep=False):
    """JustWatch node for row r; None if not in France; False if JustWatch could not be reached."""
    v = re.sub(r"\s+", " ", re.sub(r"[:;!?.]", " ", r["t"].replace("uu", "u").replace("ou", "o"))).strip()
    qs = [r["t"]] + [s for s in r.get("s", []) if lat(s)][:8 if deep else 2] + ([v] if v != r["t"] else [])   # deep: more of its other names
    failed = False
    for q in qs:
        ed = search(q)
        if ed is None: failed = True; continue
        n = pick(ed, r)
        if n: return n
    return False if failed else None

def jw_seasons(n, r):
    """Seasons the French platforms list: (all of them, only those released within the row's years)."""
    ss = [((x.get('content') or {}).get('seasonNumber'), (x.get('content') or {}).get('originalReleaseYear'))
          for x in n.get('seasons') or []]
    ss = [(no, y) for no, y in ss if no and no > 0]
    lo = (r.get('d1') or [0])[0] or 0
    hi = (r.get('d2') or [9999])[0] if not r.get('st2') else 9999
    return len(ss), len([1 for no, y in ss if not y or lo - 1 <= y <= hi + 1])

def wd_seasons(rows, norm):
    """Number of seasons per row from Wikidata (anime TV series, property P2437), matched by name and year."""
    import urllib.parse
    q = """SELECT ?s ?n ?l ?y ?z WHERE { ?s wdt:P31 wd:Q63952888; wdt:P2437 ?n.
      ?s rdfs:label ?l FILTER(lang(?l) IN ("fr","en","ja"))
      OPTIONAL{?s wdt:P580 ?d} BIND(YEAR(?d) AS ?y) OPTIONAL{?s wdt:P582 ?f} BIND(YEAR(?f) AS ?z) }"""
    u = 'https://query.wikidata.org/sparql?query=' + urllib.parse.quote(q)
    for t in range(4):
        try:
            b = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={
                "User-Agent": "watchlist-refresh/1.0 (personal anime list)",
                "Accept": "application/sparql-results+json"}), timeout=120).read())['results']['bindings']
            break
        except Exception:
            time.sleep(10 + t * 20)
    else:
        return None
    by = {}                                   # normalized name -> rows with that name
    for k, r in enumerate(rows):
        if (r.get('c') or [0])[0] <= 0: continue
        for x in [r['t']] + r.get('s', []):
            nn = norm(x)
            if nn: by.setdefault(nn, set()).add(k)
    series = {}
    for x in b:
        e = series.setdefault(x['s']['value'], {'n': 0, 'l': set(), 'y': None, 'z': None})
        e['n'] = max(e['n'], int(float(x['n']['value'])))
        e['l'].add(x['l']['value'])
        if 'y' in x: e['y'] = int(x['y']['value'])
        if 'z' in x: e['z'] = int(x['z']['value'])
    starts = {}                               # normalized title -> start years of TV rows
    for k, r in enumerate(rows):
        if (r.get('c') or [0])[0] > 0 and r.get('d1'): starts.setdefault(norm(r['t']), []).append((k, r['d1'][0]))
    out = {}
    for e in series.values():
        if not 0 < e['n'] < 100: continue
        cand = set()
        for l in e['l']: cand |= by.get(norm(l), set())
        if e['y']: cand = {k for k in cand if abs(((rows[k].get('d1') or [e['y']])[0]) - e['y']) <= 1}
        if len(cand) != 1: continue
        k = cand.pop(); base = norm(rows[k]['t'])
        if e['y'] and e['z'] and len(base) >= 6 and any(      # its later seasons are rows of their own here
                j != k and e['y'] < y < e['z'] for t, ys in starts.items() if t != base and t.startswith(base) for j, y in ys):
            continue
        out[k] = e['n']
    return out

def season_count(r, wd, jw_all, jw_in):
    """Seasons to show. Wikidata gives the usual French/Japanese split (Inazuma Eleven: 3) but may count an
    announced season; the platforms only list aired seasons but sometimes put several in one."""
    if r.get('st2') == 'up': return None
    if wd:
        if r.get('st2') == 'nx' and wd > jw_all: return max(1, jw_all, wd - 1)   # the announced one is counted
        return wd
    return jw_in or None

def apply_seasons(rows, seasons, norm):
    """Set field ss on the TV rows reached on JustWatch (seasons: row -> (all, within years)).
    Returns the number of rows changed, or None if Wikidata could not be reached."""
    wd = wd_seasons(rows, norm)
    if wd is None: return None
    moved = 0
    for k, r in enumerate(rows):
        if (r.get('c') or [0])[0] <= 0 or k not in seasons: continue
        n = season_count(r, wd.get(k), *seasons[k])
        if n and n != r.get('ss'):              # no answer this week: keep the count we had
            r['ss'] = n; moved += 1
    apply_caps(rows)
    return moved

CAPS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'donnees', 'caps.json')
def apply_caps(rows, path=CAPS):
    """Numbers found wrong in the 2026-12-03 full check (the owner: « re vérifie tous les animes … nombre d'épisodes et de
    saisons »), checked against AniList: {row: {field: [wrong, right]}}. A value is replaced only while it is still the
    wrong one, so a new season that airs later (more episodes, one more season) is never held back. Wikidata counts
    announced seasons (Konosuba 4, Oshi no Ko 4) and manami counted planned episodes. Returns the number of changes."""
    import os
    if not os.path.exists(path): return 0
    n = 0
    for k, f in json.load(open(path, encoding='utf-8')).items():
        r = rows[int(k)]
        for a, (wrong, right) in f.items():
            if r.get(a) == wrong and r.get(a) != right:
                if right is None: r.pop(a, None)
                else: r[a] = right
                n += 1
    return n
