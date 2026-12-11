# -*- coding: utf-8 -*-
"""Free images for every place, from Wikimedia Commons.

    python tools/images.py            # fetch images for places that have none yet
    python tools/images.py --force    # refetch everything

For each place: find its Wikipedia article (from its sources, or by a geosearch near its coordinates
whose title matches the place name), take the article's lead image restricted to free licences,
confirm the licence on Commons (CC BY, CC BY-SA, CC0 or public domain only), download a 1000 px copy,
save it as images/places/<slug>.webp and record the credit in tools/data/images.json.
Nothing from Google or any non-free source is used. Credits are shown next to every image.
"""
import html as H
import io
import json
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'tools', 'data')
OUT_DIR = os.path.join(ROOT, 'images', 'places')
CREDITS = os.path.join(DATA, 'images.json')
UA = {'User-Agent': 'FreeImageLicenceCheck/1.0 (static site build script; contact via project page)'}
FREE = re.compile(r'^(cc[- ]by(-sa)?[- ]?\d(\.\d)?.*|cc0.*|public domain|pd.*|cc by(-sa)? \d.*|attribution.*)$', re.I)
WIKI = 'https://en.wikipedia.org/w/api.php'
COMMONS = 'https://commons.wikimedia.org/w/api.php'


def api(base, **params):
    params.update(format='json', formatversion=2)
    url = base + '?' + urllib.parse.urlencode(params)
    for attempt in range(7):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:  # rate limited: wait as asked (or back off), then retry
                wait = e.headers.get('Retry-After')
                time.sleep(min(int(wait) if wait and wait.isdigit() else 8 * (attempt + 1), 90))
            else:
                time.sleep(1.5 * (attempt + 1))
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    return {}


def strip(s):
    return re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', s or ''))).strip()


def norm(s):
    s = re.sub(r'\(.*?\)', ' ', s.lower())
    s = re.sub(r'[^a-z0-9 ]+', ' ', s)
    stop = {'the', 'and', 'of', 'brisbane', 'queensland', 'park', 'qld'}
    return {w for w in s.split() if w not in stop}


def dist_km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def wiki_title(place):
    for s in place.get('sources', []):
        m = re.match(r'https?://en\.wikipedia\.org/wiki/([^#?]+)', s.get('u', ''))
        if m:
            return urllib.parse.unquote(m.group(1)).replace('_', ' ')
    if 'lat' not in place:
        return None
    r = api(WIKI, action='query', list='geosearch', gscoord=f"{place['lat']}|{place['lng']}", gsradius=1500, gslimit=20)
    want = norm(place['name']['en'])
    best, score = None, 0
    for g in r.get('query', {}).get('geosearch', []):
        have = norm(g['title'])
        if not want or not have:
            continue
        j = len(want & have) / len(want | have)
        if j > score:
            best, score = g['title'], j
    return best if score >= 0.5 else None


def lead_image(title, place):
    r = api(WIKI, action='query', prop='pageimages|coordinates', piprop='name', pilicense='free', titles=title, redirects=1)
    pages = r.get('query', {}).get('pages', [])
    if not pages or pages[0].get('missing'):
        return None, None
    pg = pages[0]
    co = (pg.get('coordinates') or [{}])[0]
    if co.get('lat') is not None and 'lat' in place and dist_km((co['lat'], co['lon']), (place['lat'], place['lng'])) > 25:
        return None, f"article coordinates {dist_km((co['lat'], co['lon']), (place['lat'], place['lng'])):.0f} km away"
    return pg.get('pageimage'), pg.get('title')


def commons_info(fname):
    r = api(COMMONS, action='query', prop='imageinfo', titles='File:' + fname, iiprop='url|extmetadata|size|mime', iiurlwidth=1280)
    pages = r.get('query', {}).get('pages', [])
    if not pages or pages[0].get('missing') or not pages[0].get('imageinfo'):
        return None
    ii = pages[0]['imageinfo'][0]
    md = ii.get('extmetadata', {})
    lic = strip(md.get('LicenseShortName', {}).get('value', ''))
    if not FREE.match(lic):
        return None
    if ii.get('mime') not in ('image/jpeg', 'image/png', 'image/webp', 'image/tiff'):
        return None
    # Wikimedia throttles downloads of originals and of non-standard sizes: always ask for a
    # standard thumbnail width that is smaller than the original (https://w.wiki/GHai)
    w0 = ii.get('width') or 0
    std = next((s for s in (1280, 960, 500, 330) if s < w0), None)
    thumb = ii.get('thumburl')
    if std and std != 1280:
        r2 = api(COMMONS, action='query', prop='imageinfo', titles='File:' + fname, iiprop='url', iiurlwidth=std)
        p2 = r2.get('query', {}).get('pages', [{}])
        thumb = ((p2[0].get('imageinfo') or [{}])[0]).get('thumburl') or thumb
    return {
        'thumb': thumb or ii.get('url'),
        'license': lic,
        'license_url': strip(md.get('LicenseUrl', {}).get('value', '')),
        'author': strip(md.get('Artist', {}).get('value', '')) or strip(md.get('Credit', {}).get('value', '')) or 'Unknown author',
        'source': ii.get('descriptionurl'),
        'file': fname,
        'w': ii.get('width'), 'h': ii.get('height'),
    }


def save_webp(url, slug, out_dir=None, quality=76):
    """Download a picture, fit it to 1000 px wide and save it as WebP; returns width, height and file size."""
    out_dir = out_dir or OUT_DIR
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        im = Image.open(io.BytesIO(r.read()))
        im.load()
    if im.mode not in ('RGB', 'L'):
        im = im.convert('RGB')
    if im.width > 1000:
        im = im.resize((1000, round(im.height * 1000 / im.width)), Image.LANCZOS)
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, slug + '.webp')
    im.save(path, 'WEBP', quality=quality, method=6)
    return im.width, im.height, os.path.getsize(path)


def main():
    force = '--force' in sys.argv
    places = []
    for f in sorted(os.listdir(os.path.join(DATA, 'places'))):
        if f.endswith('.json'):
            places += json.load(open(os.path.join(DATA, 'places', f), encoding='utf-8'))
    only = [a for a in sys.argv[1:] if not a.startswith('--')]  # optional: just these slugs
    if only:
        places = [p for p in places if p['slug'] in only]
    credits = json.load(open(CREDITS, encoding='utf-8')) if os.path.exists(CREDITS) else {}
    log = {'ok': 0, 'no_article': [], 'no_free_image': [], 'skipped': [], 'errors': []}
    for i, p in enumerate(places):
        slug = p['slug']
        if p.get('no_photo'):  # the only free photo found shows something else
            credits.pop(slug, None); continue
        if slug in credits and not force and os.path.exists(os.path.join(OUT_DIR, slug + '.webp')):
            log['ok'] += 1
            continue
        try:
            title = wiki_title(p)
            if p.get('photo'):  # a Commons file chosen by hand when the article has no free lead image
                fname, info = p['photo'], None
                title = title or p['name']['en']
            elif not title:
                log['no_article'].append(slug); continue
            else:
                fname, info = lead_image(title, p)
            if not fname:
                (log['skipped'] if info else log['no_free_image']).append(f'{slug} ({info or title})'); continue
            if fname.startswith('openverse:'):  # a Flickr or other open-collection photo found through Openverse
                import media
                meta = media.openverse_info(fname[10:])
            else:
                meta = commons_info(fname)
            if not meta:
                log['no_free_image'].append(f'{slug} ({fname}: not a free Commons file)'); continue
            w, h, size = save_webp(meta['thumb'], slug)
            credits[slug] = {'src': f'images/places/{slug}.webp', 'w': w, 'h': h, 'author': meta['author'][:140],
                             'license': meta['license'], 'license_url': meta['license_url'], 'source': meta['source'],
                             **({'site': meta['site']} if meta.get('site') else {}),
                             'article': f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"}
            log['ok'] += 1
            print(f'{i + 1:3}/{len(places)} {slug:40} {meta["license"]:14} {size // 1024} KB')
        except Exception as e:
            log['errors'].append(f'{slug}: {type(e).__name__} {e}')
        time.sleep(0.2)
        if i % 10 == 0:
            json.dump(credits, open(CREDITS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(credits, open(CREDITS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\nwith image:', log['ok'], 'of', len(places))
    for k in ('no_article', 'no_free_image', 'skipped', 'errors'):
        print(f'{k}: {len(log[k])}')
        for x in log[k]:
            print('   ', x)


if __name__ == '__main__':
    main()
