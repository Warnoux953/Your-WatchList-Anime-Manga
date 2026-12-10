"""Check sheet of the French manga covers (old cover | new cover), for an eye check: « verif » button of the workflow.
usage: python3 check_covers.py OUT_DIR [max]   → OUT_DIR/couvertures-N.png (the most recent first)"""
import io, json, os, sys, urllib.request, concurrent.futures as cf
from PIL import Image, ImageDraw
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1]; MAX = int(sys.argv[2]) if len(sys.argv) > 2 else 300
os.makedirs(OUT, exist_ok=True)
c = json.load(open(os.path.join(R, 'maj', 'donnees', 'covers_fr.json')))
m = json.load(open(os.path.join(R, 'mangas.json'), encoding='utf-8')); ft = json.load(open(os.path.join(R, 'fr_titles_m.json'), encoding='utf-8'))
ks = sorted((k for k, v in c.items() if v[0]), key=lambda k: c[k][2], reverse=True)[:MAX]
def get(u):
    try: return Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'watchlist-builder/1.0'}), timeout=40).read())).convert('RGB').resize((110, 156))
    except Exception: return Image.new('RGB', (110, 156), (90, 0, 0))
def pair(k):
    o = c[k][3] or ''
    ou = 'https://s4.anilist.co/file/anilistcdn/media/' + o[2:] if o.startswith('a:') else None
    return k, (get(ou) if ou else Image.new('RGB', (110, 156))), get('https://covers.openlibrary.org/b/id/%d-M.jpg' % c[k][0])
with cf.ThreadPoolExecutor(6) as ex: P = list(ex.map(pair, ks))
for s in range(0, len(P), 30):
    sh = Image.new('RGB', (5 * 232, 6 * 172), (255, 255, 255)); d = ImageDraw.Draw(sh)
    for i, (k, o, n) in enumerate(P[s:s + 30]):
        x, y = (i % 5) * 232, (i // 5) * 172; sh.paste(o, (x, y + 14)); sh.paste(n, (x + 112, y + 14))
        d.text((x + 2, y), f'{k} {(ft.get(k) or m[int(k)]["t"])[:30]}', fill=(0, 0, 0))
    sh.save(os.path.join(OUT, 'couvertures-%d.png' % (s // 30)))
print(len(P), 'covers')
