"""French names of the animes, as French platforms show them, for « Découvrir »: JustWatch France's title, else ADN's
own title (adn_titles.json from add_adn.py; ADN's show is sometimes one arc: « ONE PIECE Log: Fish-Man Island Saga ») (jw_titles.json from refresh_platforms.py,
or a recheck_jw.py result). Only names that differ from the row's title are kept.
Writes DIR/fr_titles.json {row: name}.
usage: python3 build_frtitles.py DIR JW_TITLES ADN_TITLES"""
import json, os, re, sys, unicodedata
DIR, JW, ADN = sys.argv[1:4]
rows = json.load(open(os.path.join(DIR, 'animes.json'), encoding='utf-8'))
nm = lambda s: re.sub(r'[^0-9a-z぀-ヿ一-鿿]', '', unicodedata.normalize('NFKD', (s or '').lower()))
jw = json.load(open(JW, encoding='utf-8'))
jw = {k: (v[1] if isinstance(v, list) else v) for k, v in jw.items() if v}       # recheck_jw.py rows are lists
adn = json.load(open(ADN, encoding='utf-8')) if os.path.exists(ADN) else {}
out, src = {}, {'adn': 0, 'jw': 0}
for k, r in enumerate(rows):
    for name, s in ((jw.get(str(k)), 'jw'), (adn.get(str(k)), 'adn')):
        name = re.sub(r'\s+', ' ', name or '').strip()
        if not name or re.search(r'[぀-ヿ一-鿿]', name): continue     # no Japanese script
        if nm(name) != nm(r['t']): out[str(k)] = name; src[s] += 1
        break
# names French Wikipedia uses when they are one of the row's own names (wp_compare.py; the owner picked « Vérifier les noms
# avec Wikipédia » on 2026-11-30): {row: name}; a name equal to the row's title just removes the French name
WPF = os.environ.get('WP_NAMES', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'donnees', 'wp_names.json'))
if os.path.exists(WPF):
    for k, v in json.load(open(WPF, encoding='utf-8')).items():
        if nm(v) == nm(rows[int(k)]['t']): out.pop(k, None)
        else: out[k] = v
# AniList's official English title for rows still showing a long Japanese title and no French name (the owner, 2026-12-03:
# « Kaguya-sama wa Kokurasetai… BAH LE NOM »; he prefers the English name to the Japanese one, v109): en_names.json {row: name}
ENF = os.environ.get('EN_NAMES', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'donnees', 'en_names.json'))
if os.path.exists(ENF):
    for k, v in json.load(open(ENF, encoding='utf-8')).items():
        if k not in out and nm(v) != nm(rows[int(k)]['t']): out[k] = v
# names JustWatch France gives that people in France don't use (the owner approved 2026-11-30): ADN / Crunchyroll's name, or the title itself
if os.environ.get('SITE'):   # on GitHub JustWatch is only reached for some rows each night: keep the other names
    old = json.load(open(os.path.join(DIR, 'fr_titles.json'), encoding='utf-8'))
    old.update(out); out = old
NAME_FIX ={'43': None, '142': None, '1365': None, '2108': None, '2214': None, '305': 'Cardcaptor Sakura', '1593': 'Yu-Gi-Oh! Duel Monsters', '2280': 'Immoral Guild', 
           # 2026-12-05 (the owner: « le nom de l'anime et pas de la saga / arc »): arc, edition or other series names from ADN / JustWatch
           '55': 'Oshi no Ko', '321': 'The Seven Deadly Sins', '894': None,
           # the owner, 2026-12-03 (« Mauvais nom Shinmai Ossan Boukensha… »): the start of its official English title (JustWatch FR has the whole one)
           '959': 'The Ossan Newbie Adventurer',
           # the owner, 2026-12-03 (« Nom japonais au lieu d'anglais »): JustWatch France says « Cette poupée en biscuit est amoureuse »;
           # AniList's English title, the name the owner uses
           '117': 'My Dress-Up Darling',
           # 2026-12-03 full check: later seasons / other series that showed the same name as another row (JustWatch France
           # groups them under one name); AniList's English title, else the row's own title
           '214': 'Noragami Aragoto', '270': 'Little Busters! Refrain', '793': 'Sora no Otoshimono Forte',
           '1264': 'Haiyore! Nyaruko-san W', '3422': 'Haiyoru! Nyaruani', '1234': 'Inazuma Eleven Go: Chrono Stone',
           '1843': 'Inazuma Eleven Go: Galaxy', '3568': 'Mini Hama: Minimum Hamatora',
           '5175': 'THE IDOLM@STER CINDERELLA GIRLS Theater', '1619': 'Beyblade: Metal Masters', '2240': 'Beyblade: Metal Fusion',
           '1788': 'Kiss Him, Not Me', '2790': "Queen's Blade 2: The Evil Eye", '3319': "Queen's Blade Rebellion",
           '3481': "Queen's Blade: The Exiled Virgin", '5171': 'Beyblade V-Force',
           '1047': 'The Seven Deadly Sins: Signs of Holy War', '1330': 'Nogizaka Haruka no Himitsu: Purezza',
           '1604': 'Tenchi in Tokyo', '9732': 'Wata-nare : Next Shine!', '4934': 'To Be Heroine',
           # capital letters of the official English title
           '2226': 'I Left My A-Rank Party to Help My Former Students Reach the Dungeon Depths!', '843': 'Remake Our Life!',
           '2044': 'Battle Game in 5 Seconds'}
for k, v in NAME_FIX.items():
    if v: out[k] = v
    else: out.pop(k, None)
json.dump(out, open(os.path.join(DIR, 'fr_titles.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('French names', len(out), src)
