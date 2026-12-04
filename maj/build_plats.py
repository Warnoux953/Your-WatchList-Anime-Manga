"""plats.json: which anime rows each of the 6 platforms (Apple TV since 2026-12-03) has in France, from the fiche info files (info/a*.json).
Used by the « Ajouter » platform filter. Run after refresh_platforms.py (Mondays).
Also « VF » (rows dubbed in French on one of the 5, from JustWatch's audio languages: offer[3] == 1) and « VF <platform> »
(dubbed in French on that platform), for the « VF » filter of « Ajouter » and « Découvrir » (the owner, 2026-11-30, idea 4).
« VOSTFR » and « VOSTFR <platform> » (the owner, 2026-12-01: « J'aimerai que tu mettes vostfr aussi »): the Japanese voices are listed
(offer[4] == 1), or the offer has no French dub (offer[3] == 0) and nothing says the voices are missing: a French platform
subtitles what it does not dub. Netflix never lists its languages, so it is in neither list.
usage: python3 build_plats.py DIR   (DIR holds info/)"""
import json, os, sys, glob
DIR = sys.argv[1]
KEEP = {"anime digital network": "ADN", "adn": "ADN", "amazon prime video": "Amazon Prime", "prime video": "Amazon Prime",
        "amazon": "Amazon Prime", "disney plus": "Disney+", "disney+": "Disney+", "crunchyroll": "Crunchyroll", "netflix": "Netflix",
        "apple tv": "Apple TV"}       # Apple TV since 2026-12-03 (the owner: « Il faudrait Apple TV aussi »): subscription or store (« achat »)
P5 = ("Netflix", "Crunchyroll", "ADN", "Amazon Prime", "Disney+", "Apple TV")
out = {k: [] for k in P5 + ("VF",) + tuple("VF " + p for p in P5) + ("VOSTFR",) + tuple("VOSTFR " + p for p in P5)}
vost = lambda l: (len(l) > 4 and l[4] == 1) or (len(l) > 3 and l[3] == 0 and (len(l) < 5 or l[4] is None))
n = 0
for f in glob.glob(os.path.join(DIR, 'info', 'a*.json')):
    for k, o in json.load(open(f, encoding='utf-8')).items():
        if not o or not o.get('fr'):
            continue
        n += 1
        ws = [(KEEP.get(str(l[0]).lower().strip()), len(l) > 3 and l[3] == 1, vost(l)) for l in o.get('w') or [] if l]
        for p in {p for p, _, _ in ws} - {None}:
            out[p].append(int(k))
        for lang, i in (("VF", 1), ("VOSTFR", 2)):
            ps = {x[0] for x in ws if x[0] and x[i]}
            for p in ps:
                out[lang + " " + p].append(int(k))
            if ps:
                out[lang].append(int(k))
for p in out:
    out[p].sort()
json.dump(out, open(os.path.join(DIR, 'plats.json'), 'w'), separators=(',', ':'))
print('rows with French data', n, {p: len(v) for p, v in out.items()})
