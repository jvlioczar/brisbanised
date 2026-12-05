"""Photos for suburb (locality) pages and neighbouring cities, from each place's English Wikipedia article.

For every locality in data/geography.json (and every neighbour in data/neighbours.json) it looks up the article
"<Name>, Queensland" (or the neighbour's Wikipedia source), checks that the article's coordinates are near the
locality, and takes the lead image when it is a free Commons photo; otherwise the first free photo in the article
that is not a map, logo or flag. Saves images/suburbs/<slug>.webp and credits in data/suburb_images.json.

    python tools/suburb_images.py            # only localities without a photo yet
    python tools/suburb_images.py --force    # redo all
    python tools/suburb_images.py Toowong    # only these names
A locality can carry "photo": "<Commons file name>" in geography.json to choose the picture by hand,
or "no_photo": true to keep it without one.
"""
import json
import os
import re
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import images as I  # noqa: E402  (api, commons_info, dist_km)
from PIL import Image  # noqa: E402
import io  # noqa: E402
import urllib.request  # noqa: E402

ROOT = I.ROOT
DATA = I.DATA
OUT_DIR = os.path.join(ROOT, 'images', 'suburbs')
CREDITS = os.path.join(DATA, 'suburb_images.json')
SKIP = re.compile(r'(map|locator|location|locality|lga|boundar|logo|flag|coat[_ ]of[_ ]arms|seal|icon|crest|diagram|chart|graph|plan\b|\.svg$|\.gif$)', re.I)
MAX_KM = 12


def slug_of(name):  # same as build.py _slug
    import unicodedata
    s = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def plain(name):
    return re.sub(r'<[^>]+>', '', name)


def page_info(title):
    r = I.api(I.WIKI, action='query', prop='pageimages|coordinates|images', piprop='name', pilicense='free',
              imlimit=50, titles=title, redirects=1)
    pages = r.get('query', {}).get('pages', [])
    if not pages or pages[0].get('missing'):
        return None
    return pages[0]


def save(url, slug):
    with urllib.request.urlopen(urllib.request.Request(url, headers=I.UA), timeout=60) as r:
        im = Image.open(io.BytesIO(r.read()))
        im.load()
    if im.mode not in ('RGB', 'L'):
        im = im.convert('RGB')
    if im.width > 1000:
        im = im.resize((1000, round(im.height * 1000 / im.width)), Image.LANCZOS)
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, slug + '.webp')
    im.save(path, 'WEBP', quality=74, method=6)
    return im.width, im.height


def titles_for(x):
    name = plain(x['name'])
    base = re.sub(r'\s*\(.*?\)', '', name).strip()
    out = []
    if x.get('wiki'):
        out.append(urllib.parse.unquote(x['wiki'].rsplit('/', 1)[-1]).replace('_', ' '))
    for s in x.get('sources', []) or []:
        m = re.match(r'https?://en\.wikipedia\.org/wiki/([^#?]+)', s.get('u', ''))
        if m:
            out.append(urllib.parse.unquote(m.group(1)).replace('_', ' '))
    qual = re.search(r'\((.*?)\)', name)
    if qual:
        out.append(f'{base}, Queensland ({qual.group(1)})')
    out += [f'{base}, Queensland', base]
    return list(dict.fromkeys(out))


def pick(x):
    """Return (commons file, article title, how) or (None, reason, None)."""
    if x.get('photo'):
        return x['photo'], None, 'chosen'
    for t in titles_for(x):
        pg = page_info(t)
        if not pg:
            continue
        co = (pg.get('coordinates') or [{}])[0]
        if x.get('lat') is not None and co.get('lat') is not None:
            if I.dist_km((co['lat'], co['lon']), (x['lat'], x['lng'])) > MAX_KM:
                continue
        elif x.get('lat') is not None and t == re.sub(r'\s*\(.*?\)', '', plain(x['name'])).strip():
            continue  # a bare name without coordinates could be anywhere in the world
        title = pg['title']
        cands = []
        if pg.get('pageimage') and not SKIP.search(pg['pageimage']):
            cands.append((pg['pageimage'], 'lead'))
        for im in pg.get('images', []):
            f = im['title'].split(':', 1)[1]
            if not SKIP.search(f) and re.search(r'\.(jpe?g|png|webp)$', f, re.I) and f not in [c[0] for c in cands]:
                cands.append((f, 'article'))
        for f, how in cands[:6]:
            meta = I.commons_info(f)
            if meta and (meta.get('w') or 0) >= 500:
                return f, title, how
            time.sleep(0.2)
        return None, f'{title}: no free photo', None
    return None, 'no article found', None


def main():
    force = '--force' in sys.argv
    only = [a for a in sys.argv[1:] if not a.startswith('--')]
    geo = json.load(open(os.path.join(DATA, 'geography.json'), encoding='utf-8'))
    nbs_path = os.path.join(DATA, 'neighbours.json')
    nbs = json.load(open(nbs_path, encoding='utf-8')) if os.path.exists(nbs_path) else {}
    items = list(geo['localities']) + list((nbs or {}).get('neighbours', nbs.get('cities', [])) if isinstance(nbs, dict) else [])
    credits = json.load(open(CREDITS, encoding='utf-8')) if os.path.exists(CREDITS) else {}
    log = {'ok': 0, 'missing': [], 'errors': []}
    for i, x in enumerate(items):
        slug = x.get('slug') or slug_of(x['name'])
        if only and plain(x['name']) not in only:
            continue
        if x.get('no_photo'):
            credits.pop(slug, None)
            continue
        if slug in credits and not force and os.path.exists(os.path.join(OUT_DIR, slug + '.webp')):
            log['ok'] += 1
            continue
        try:
            fname, title, how = pick(x)
            if not fname:
                log['missing'].append(f"{x['name']} ({title})")
                continue
            meta = I.commons_info(fname)
            if not meta:
                log['missing'].append(f"{x['name']} ({fname}: not a free Commons file)")
                continue
            w, h = save(meta['thumb'], slug)
            credits[slug] = {'src': f'images/suburbs/{slug}.webp', 'w': w, 'h': h, 'author': meta['author'][:140],
                             'license': meta['license'], 'license_url': meta['license_url'], 'source': meta['source'],
                             'file': fname, 'how': how,
                             'article': f"https://en.wikipedia.org/wiki/{urllib.parse.quote((title or '').replace(' ', '_'))}" if title else ''}
            log['ok'] += 1
            print(f"{i + 1:3}/{len(items)} {x['name']:32} {how:8} {fname[:60]}", flush=True)
        except Exception as e:
            log['errors'].append(f"{x['name']}: {type(e).__name__} {e}")
        time.sleep(0.4)
        if i % 10 == 0:
            json.dump(credits, open(CREDITS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(credits, open(CREDITS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\nwith photo:', log['ok'], 'of', len(items))
    for k in ('missing', 'errors'):
        print(f'{k}: {len(log[k])}')
        for s in log[k]:
            print('   ', s)


if __name__ == '__main__':
    main()
