"""Posters of the site: posters.a.json {row: "j:<id>/<slug>" (JustWatch) or "a:<path>" (AniList)}.
New animes get their AniList cover (new_posters.json from refresh_new.py with SITE=1); rows that now have a poster in
Latin letters on JustWatch get it (chosen.json from refresh_posters.py with SITE=1), and poster_src.json remembers it.
usage: python3 site_posters.py POSTERS.a.json NEW_POSTERS.json CHOSEN.json POSTER_SRC.json"""
import json, os, re, sys
PA, NEW, CH, SRC = sys.argv[1:5]
rd = lambda p: json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
pa, new, ch, src = rd(PA), rd(NEW), rd(CH), rd(SRC)
import urllib.request
def opens(i, slug):   # the poster replaces the old one only once it is checked: it opens and is a real picture
    for t in range(3):
        try:
            b = urllib.request.urlopen(urllib.request.Request('https://images.justwatch.com/poster/%s/s592/%s.webp' % (i, slug),
                headers={'User-Agent': 'watchlist-builder/1.0'}), timeout=30).read()
            return len(b) > 6000
        except Exception as e:
            if getattr(e, 'code', None) == 404: return False
    return False
n = 0
for k, u in new.items():
    m = re.search(r'/anilistcdn/media/(.+)$', u or '')
    if m and k not in pa: pa[k] = 'a:' + m.group(1); n += 1
for k, c in ch.items():
    m = re.search(r'/poster/(\d+)/\{profile\}/([^/.]+)', c.get('u') or '')
    if m and opens(*m.groups()): pa[k] = 'j:%s/%s' % m.groups(); src[k] = c; n += 1
json.dump(pa, open(PA, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
json.dump(src, open(SRC, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('site posters:', len(new), 'new animes,', len(ch), 'JustWatch posters,', n, 'set')
