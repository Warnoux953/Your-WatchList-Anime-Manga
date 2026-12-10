"""Weekly update of the site's data (every Monday, GitHub Actions, see .github/workflows/maj.yml). No AI anywhere:
AniList, JustWatch France, Wikidata, ADN, MangaUpdates. Same steps every week, nothing to do by hand.
Each step works on a copy (WORK/data); a step that fails keeps last week's files of that step. Nothing is copied back
to the site if the final checks fail.
usage: python3 maj/run.py WORK [--petite]
--petite (the other nights): only the release calendar, ADN times, announced sequels and the episodes already out."""
import glob, json, os, shutil, subprocess, sys, time
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = os.path.join(REPO, 'maj'); ST = os.path.join(T, 'donnees')
PETITE = '--petite' in sys.argv or '--plateformes' in sys.argv
PLAT = '--plateformes' in sys.argv   # every hour: only the platforms (about 60 animes a time)
W = os.path.abspath(sys.argv[1]); D = os.path.join(W, 'data'); G = os.path.join(W, 'g')
PY = sys.executable
ENV = dict(os.environ, SITE='1', PYTHONUNBUFFERED='1', JW_DONE=os.path.join(os.path.abspath(sys.argv[1]), 'jw_done.json'))
failed = []

def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)

def start(name, args, env=None, cwd=None):
    log('▶', name)
    return name, subprocess.Popen([PY, *args], env=dict(ENV, **(env or {})), cwd=cwd or W)

def wait(job, keep=(), limit=None):
    """keep: files of DIR put back as they were if the step fails; limit: minutes before the step is stopped"""
    name, p = job
    try: rc = p.wait(timeout=limit * 60 if limit else None)
    except subprocess.TimeoutExpired:
        p.kill(); p.wait(); rc = 1; log('⏱', name, 'trop long, arrêté')
    if rc != 0:
        failed.append(name); log('✗', name, 'a échoué : les fichiers de la semaine dernière sont gardés')
        for f in keep:
            b = os.path.join(W, 'snap', f)
            if os.path.exists(b): shutil.copy(b, os.path.join(D, f))
    else:
        log('✓', name)
    return rc == 0

def snap(*files):
    os.makedirs(os.path.join(W, 'snap'), exist_ok=True)
    for f in files:
        if os.path.exists(os.path.join(D, f)): shutil.copy(os.path.join(D, f), os.path.join(W, 'snap', f))

def run(name, args, keep=(), env=None, limit=40):
    snap(*keep); return wait(start(name, args, env), keep, limit)


if '--test' in sys.argv:   # « test » button: can each source be reached from GitHub?
    import urllib.request
    def tryit(name, url, data=None, h=None):
        t = time.time()
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, data=data, headers=dict({'User-Agent': 'watchlist-builder/1.0'}, **(h or {}))), timeout=30)
            log(name, r.status, '%.1fs' % (time.time() - t), r.read(120))
        except Exception as e:
            log(name, 'ÉCHEC', '%.1fs' % (time.time() - t), repr(e)[:200])
    J = {'content-type': 'application/json'}
    tryit('AniList', 'https://graphql.anilist.co', json.dumps({'query': '{Media(id:1){id}}'}).encode(), J)
    tryit('JustWatch', 'https://apis.justwatch.com/graphql', json.dumps({'query': '{popularTitles(country:FR,first:1,filter:{searchQuery:"Frieren"}){edges{node{id}}}}'}).encode(), J)
    tryit('Wikidata', 'https://query.wikidata.org/sparql?format=json&query=SELECT%20%3Fx%20WHERE%20%7B%7D%20LIMIT%201')
    tryit('ADN', 'https://gw.api.animationdigitalnetwork.com/show/catalog?limit=1')
    tryit('MangaUpdates', 'https://api.mangaupdates.com/v1/series/search', json.dumps({'search': 'Berserk'}).encode(), J)
    tryit('frwiki', 'https://fr.wikipedia.org/w/api.php?action=parse&page=L%27Attaque_des_Titans&prop=wikitext&section=0&format=json')
    tryit('mangacollec', 'https://api.mangacollec.com/v2/series')
    tryit('BnF', 'https://catalogue.bnf.fr/api/SRU?version=1.2&operation=searchRetrieve&query=bib.title%20all%20%22attaque%20des%20titans%22&maximumRecords=1')
    tryit('GoogleBooks', 'https://www.googleapis.com/books/v1/volumes?q=intitle:attaque+des+titans&langRestrict=fr')
    tryit('OpenLibrary', 'https://openlibrary.org/search.json?q=attaque+des+titans')
    tryit('Fnac', 'https://www.fnac.com/SearchResult/ResultList.aspx?Search=attaque+des+titans')
    tryit('MangaNews', 'https://www.manga-news.com/index.php/serie/L-Attaque-des-Titans')
    tryit('Nautiljon', 'https://www.nautiljon.com/mangas/l%27attaque+des+titans.html')
    tryit('JustWatch images', 'https://images.justwatch.com/poster/155725483/s592/cowboy-bebop.webp')
    # JustWatch under load (10 at a time, like the platforms step)
    import collections, concurrent.futures as cf, urllib.error
    rows = json.load(open(os.path.join(REPO, 'animes.json'), encoding='utf-8'))[:int(os.environ.get('JWN', '300'))]
    codes = collections.Counter(); t = time.time()
    def one(r):
        b = json.dumps({'query': '{popularTitles(country:FR,first:5,filter:{searchQuery:%s}){edges{node{id}}}}' % json.dumps(r['t'])}).encode()
        try: urllib.request.urlopen(urllib.request.Request('https://apis.justwatch.com/graphql', data=b, headers={'content-type': 'application/json', 'User-Agent': 'watchlist-builder/1.0'}), timeout=30); codes[200] += 1
        except urllib.error.HTTPError as e: codes[e.code] += 1
        except Exception as e: codes[type(e).__name__] += 1
    time.sleep(70)   # after the earlier test
    for th in (1, 2, 4):
        codes.clear(); t = time.time()
        with cf.ThreadPoolExecutor(th) as ex: list(ex.map(one, rows))
        log('JustWatch', len(rows), 'recherches,', th, 'à la fois :', dict(codes), '%.0fs' % (time.time() - t)); time.sleep(70)
    log('JustWatch', dict(codes), '%.0fs' % (time.time() - t))
    sys.exit()
A = ('animes.json', 'animes-core.json', 'animes-names.json')
s = lambda f: os.path.join(T, f)

# --- work copy of the site's data
shutil.rmtree(W, ignore_errors=True); os.makedirs(D)
served = sorted(os.path.basename(f) for f in glob.glob(os.path.join(REPO, '*.json')))
for f in served: shutil.copy(os.path.join(REPO, f), D)
for d in ('info', 'order'): shutil.copytree(os.path.join(REPO, d), os.path.join(D, d))
for f in ('full.anime.json', 'full.manga.json'): shutil.copy(os.path.join(ST, f), D)
shutil.copy(os.path.join(ST, 'rel.json'), W)
if os.path.exists(os.path.join(ST, 'jw_done.json')): shutil.copy(os.path.join(ST, 'jw_done.json'), W)
shutil.copy(os.path.join(ST, 'poster_src.json'), W)
if os.path.exists(os.path.join(ST, 'bnf_tomes.json')): shutil.copy(os.path.join(ST, 'bnf_tomes.json'), W)
if os.path.exists(os.path.join(ST, 'covers_fr.json')): shutil.copy(os.path.join(ST, 'covers_fr.json'), W)
if '--couvertures' in sys.argv:   # « couvertures » button: French covers of the mangas out in France (BnF ISBN + Open Library)
    if run('couvertures françaises (BnF, Open Library)', [s('build_covers_fr.py'), D, W, '40'], ('posters.m.json',), limit=50):
        json.load(open(os.path.join(D, 'posters.m.json'))); shutil.copy(os.path.join(D, 'posters.m.json'), REPO)
    if os.path.exists(os.path.join(W, 'covers_fr.json')): shutil.copy(os.path.join(W, 'covers_fr.json'), ST)
    log('fini'); sys.exit(1 if failed else 0)
if '--tomes' in sys.argv:   # « tomes » button: only the French volumes from the BnF catalogue (first full pass ~3 h)
    if run('tomes France (BnF)', [s('build_tomes_bnf.py'), D, W, '230'], ('tomes.json',), limit=240):
        json.load(open(os.path.join(D, 'tomes.json'))); shutil.copy(os.path.join(D, 'tomes.json'), REPO)
    if os.path.exists(os.path.join(W, 'bnf_tomes.json')): shutil.copy(os.path.join(W, 'bnf_tomes.json'), ST)
    log('fini'); sys.exit(1 if failed else 0)
rows0 = len(json.load(open(os.path.join(D, 'animes.json'), encoding='utf-8')))
mu0 = len(json.load(open(os.path.join(D, 'mu_counts.json')))['rows'])

if not PETITE:
    # 1. new animes, doubles
    run('nouveaux animes (AniList)', [s('refresh_new.py'), D, '100'], A)
    run('doublons', [s('dedupe.py'), D, '--apply'], A + ('posters_fr.json', 'fr_titles.json'))
    # animes of Anime Offline Database (manami-project, ODbL) not on the site yet: each entry is handled once (manami_done.json)
    try:
        import urllib.request
        urllib.request.urlretrieve('https://github.com/manami-project/anime-offline-database/releases/latest/download/anime-offline-database-minified.json.zst', os.path.join(W, 'manami.json.zst'))
        shutil.copy(os.path.join(ST, 'manami_done.json'), W)
        snap('posters.a.json')
        if run('animes manquants (Anime Offline Database)', [s('add_manami.py'), D, os.path.join(W, 'manami.json.zst'), os.path.join(W, 'manami_done.json')], A + ('posters.a.json',), limit=30):
            shutil.copy(os.path.join(W, 'manami_done.json'), os.path.join(W, 'manami_done.ok.json'))
    except Exception as e:
        failed.append('animes manquants (téléchargement)'); log('✗ Anime Offline Database', repr(e)[:200])

    # 2. ongoing animes (1 h) while the genres (on a copy) and the manga chapters run
    os.makedirs(G); [shutil.copy(os.path.join(D, f), G) for f in ('animes.json', 'mangas.json')]
    snap(*A); on = start('animes en cours (AniList, ~1 h)', [s('refresh_ongoing.py'), D])
    ga = start('genres animes (AniList)', [s('build_genres.py'), G, '30000'], {'ONLY': 'ANIME', 'PAUSE': '3'})
    gm = start('genres mangas (AniList)', [s('build_genres.py'), G, '26000'], {'ONLY': 'MANGA', 'PAUSE': '3'})
    snap('mu_counts.json')
    mu = start('chapitres mangas (MangaUpdates)', [s('mu_fetch.py'), os.path.join(D, 'mangas.json'), '-', os.path.join(W, 'mu_out.json'), '', os.path.join(ST, 'mu_ids.json')], {'PAUSE': '0.4'})
    wait(on, A, 100)

    # 3. platforms (JustWatch France, Wikidata), ADN, French names, platform lists, popularity
    run('tomes Japon / France (Wikipédia)', [s('build_tomes_fr.py'), D, os.path.join(ST, 'full.manga.json')], ('tomes.json',), limit=60)
    run('popularité (AniList)', [s('set_popularity.py'), D, os.path.join(W, 'pop')], A)

    # 4. manga chapters
    if wait(mu, limit=60):
        ok = run('chapitres mangas (sorties)', [s('mu_rel.py'), os.path.join(D, 'mangas.json'), os.path.join(W, 'mu_out.json'), os.path.join(W, 'mu_rel.json')], env={'PAUSE': '1.0'})
        if run('chapitres mangas (comptes)', [s('mu_counts.py'), os.path.join(D, 'mangas.json'), os.path.join(W, 'mu_out.json'), os.path.join(D, 'mu_counts.json')] + ([os.path.join(W, 'mu_rel.json')] if ok else []), ('mu_counts.json',)):
            if len(json.load(open(os.path.join(D, 'mu_counts.json')))['rows']) < mu0 / 2:
                failed.append('chapitres mangas (trop peu)'); shutil.copy(os.path.join(W, 'snap', 'mu_counts.json'), D)

    # 5. genres, watch order, links
    if wait(ga, limit=60) & wait(gm, limit=60):
        for f in ('genres.anime.json', 'genres.manga.json', 'full.anime.json', 'full.manga.json'): shutil.copy(os.path.join(G, f), D)
        run('genres', [s('build_genres.py'), D], ('genres.json',), {'MERGE': '1'})
        run('ordre de visionnage, liens', [s('build_links.py'), D], ('links.json', 'mal.json'))
    else:
        for f in ('full.anime.json', 'full.manga.json'): shutil.copy(os.path.join(ST, f), D)

# platforms (JustWatch allows about 100 searches a run from GitHub: the new and airing animes first), release calendar, ADN times, announced sequels (every night)
run('plateformes (JustWatch, Wikidata)', [s('refresh_platforms.py'), D], A, limit=60 if PETITE else 120)
run('ADN', [s('add_adn.py'), D])
run('plateformes vues à la main', [s('add_manual.py'), D])
run('noms français', [s('build_frtitles.py'), D, os.path.join(W, 'jw_titles.json'), os.path.join(W, 'adn_titles.json')], ('fr_titles.json',))
run('listes des plateformes', [s('build_plats.py'), D], ('plats.json',))
if not PETITE:
    # 6. posters in Latin letters (JustWatch) and covers of the new animes
    if run('affiches (JustWatch)', limit=45, args=[s('refresh_posters.py'), os.path.join(D, 'animes.json'), os.path.join(D, 'fr_titles.json'), os.path.join(D, 'posters_fr.json'), os.path.join(W, 'poster_src.json'), os.path.join(W, 'posters')]) or os.path.exists(os.path.join(W, 'new_posters.json')):
        run('affiches du site', [s('site_posters.py'), os.path.join(D, 'posters.a.json'), os.path.join(W, 'new_posters.json'), os.path.join(W, 'posters', 'chosen.json'), os.path.join(W, 'poster_src.json')], ('posters.a.json',))
if not PLAT: run('calendrier (AniList)', [s('build_airing.py'), D], ('airing.json',))
if not PLAT: run('horaires ADN', [s('build_adn.py'), D], ('adn.json',))
if not PLAT: run('suites annoncées (AniList)', [s('build_next.py'), D], ('next.json',))

# 7. sequels that are another row (Mondays), episodes already out (every night)
if not PETITE:
    if run('suites (AniList)', [s('al_rel.py'), os.path.join(D, 'full.anime.json'), os.path.join(W, 'rel.json')]):
        run('suites', [s('build_seq.py'), os.path.join(D, 'full.anime.json'), os.path.join(W, 'rel.json'), os.path.join(D, 'animes.json'), os.path.join(D, 'seq.json')], ('seq.json',))
if not PLAT and run('épisodes sortis (AniList)', [s('fetch_live.py'), D, os.path.join(W, 'live.json')]):
    run('épisodes sortis', [s('decide2.py'), D, os.path.join(W, 'live.json'), os.path.join(W, 'rel.json'), os.path.join(D, 'airing.json'), os.path.join(W, 'eps.json'), '--apply'], A)
# French volumes from the BnF catalogue for the mangas French Wikipedia doesn't cover (oldest checked first, the whole catalogue in about a week)
if not PLAT: run('tomes France (BnF)', [s('build_tomes_bnf.py'), D, W, '60' if PETITE else '40'], ('tomes.json',), limit=70)
# French covers of the mangas out in France, volume 1 (BnF ISBN + Open Library), new mangas and oldest checked first
if not PLAT: run('couvertures françaises (BnF, Open Library)', [s('build_covers_fr.py'), D, W, '60' if PETITE else '20'], ('posters.m.json',), limit=70)
run('découpage', [s('split_db.py'), D], A)

# --- checks before anything goes to the site
def j(f): return json.load(open(os.path.join(D, f), encoding='utf-8'))
errs = []
for f in served + [os.path.relpath(x, D) for x in glob.glob(os.path.join(D, 'info', '*.json')) + glob.glob(os.path.join(D, 'order', '*.json'))]:
    try: j(f)
    except Exception as e: errs.append(f'{f} illisible ({e})')
if not errs:
    rows = j('animes.json')
    if len(rows) < rows0: errs.append(f'animes.json a perdu des lignes ({rows0} → {len(rows)})')
    for f in ('animes-core.json', 'animes-names.json'):
        if len(j(f)) != len(rows): errs.append(f'{f} n\'a pas le même nombre de lignes que animes.json')
    if len(j('airing.json')['rows']) < 20: errs.append('airing.json presque vide')
    if len(j('next.json')) < 100: errs.append('next.json presque vide')
    if not (rows[43].get('t') or '').startswith('One Piece'): errs.append('ligne 43 n\'est plus One Piece')
    if j('fr_titles.json').get('45') != "L'Attaque des Titans": errs.append('nom français de L\'Attaque des Titans perdu')
log('étapes en échec :', ', '.join(failed) or 'aucune')
if errs:
    log('CONTRÔLES EN ÉCHEC, rien n\'est mis sur le site :'); [log(' -', e) for e in errs]; sys.exit(1)

# --- copy back: the site's own files, and what next week starts from
for f in served: shutil.copy(os.path.join(D, f), REPO)
for d in ('info', 'order'): shutil.copytree(os.path.join(D, d), os.path.join(REPO, d), dirs_exist_ok=True)
for f in ('full.anime.json', 'full.manga.json'): shutil.copy(os.path.join(D, f), ST)
shutil.copy(os.path.join(W, 'rel.json'), ST)
shutil.copy(os.path.join(W, 'poster_src.json'), ST)
if os.path.exists(os.path.join(W, 'manami_done.ok.json')): shutil.copy(os.path.join(W, 'manami_done.ok.json'), os.path.join(ST, 'manami_done.json'))
if os.path.exists(os.path.join(W, 'jw_done.json')): shutil.copy(os.path.join(W, 'jw_done.json'), ST)
if os.path.exists(os.path.join(W, 'bnf_tomes.json')): shutil.copy(os.path.join(W, 'bnf_tomes.json'), ST)
if os.path.exists(os.path.join(W, 'covers_fr.json')): shutil.copy(os.path.join(W, 'covers_fr.json'), ST)
log('fini')
if len(failed) > 3: sys.exit(2)   # many sources down: the job shows red so the owner gets an e-mail
