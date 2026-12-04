"""Posters of the site: posters.a.json {row: "j:<id>/<slug>" (JustWatch) or "a:<path>" (AniList)}.
New animes get their AniList cover (new_posters.json from refresh_new.py with SITE=1); rows that now have a poster in
Latin letters on JustWatch get it (chosen.json from refresh_posters.py with SITE=1), and poster_src.json remembers it.
usage: python3 site_posters.py POSTERS.a.json NEW_POSTERS.json CHOSEN.json POSTER_SRC.json"""
import json, os, re, sys
PA, NEW, CH, SRC = sys.argv[1:5]
rd = lambda p: json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
pa, new, ch, src = rd(PA), rd(NEW), rd(CH), rd(SRC)
n = 0
for k, u in new.items():
    m = re.search(r'/anilistcdn/media/(.+)$', u or '')
    if m and k not in pa: pa[k] = 'a:' + m.group(1); n += 1
for k, c in ch.items():
    m = re.search(r'/poster/(\d+)/\{profile\}/([^/.]+)', c.get('u') or '')
    if m: pa[k] = 'j:%s/%s' % m.groups(); src[k] = c; n += 1
json.dump(pa, open(PA, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
json.dump(src, open(SRC, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('site posters:', len(new), 'new animes,', len(ch), 'JustWatch posters,', n, 'set')
