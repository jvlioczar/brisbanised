# -*- coding: utf-8 -*-
"""Download the photos used by blog posts, wildlife, flora and major events: Wikimedia Commons ("File:...") or Openverse ("openverse:<id>").

    python tools/media.py

Scans tools/data/blog/*.json, animals, plants, events and major events for "image": "File:..." values,
confirms on Commons that each file has a free licence (CC BY, CC BY-SA, CC0, public domain),
saves a 1000 px WebP copy to images/media/ and records the credit in tools/data/media.json.
Files that are not free are skipped and listed, and the site simply shows no photo for them.
"""
import glob
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import images as IM  # noqa: E402  (same folder: commons_info, save logic)

ROOT = IM.ROOT
DATA = IM.DATA
OUT = os.path.join(ROOT, 'images', 'media')
CREDITS = os.path.join(DATA, 'media.json')


def wanted():
    names = set()
    files = glob.glob(os.path.join(DATA, 'blog', '*.json')) + [os.path.join(DATA, n) for n in ('animals.json', 'plants.json', 'major_events.json', 'events.json', 'articles/waste.json')]
    for f in files:
        if not os.path.exists(f):
            continue
        for m in re.finditer(r'"image2?"\s*:\s*"(File:[^"]+|openverse:[0-9a-f-]{36})"', open(f, encoding='utf-8').read()):
            names.add(m.group(1))
    return sorted(names)


def safe(name):
    base = re.sub(r'^File:', '', name).rsplit('.', 1)[0]
    return re.sub(r'[^a-z0-9]+', '-', base.lower()).strip('-')[:80]


OV_LICENCES = {'cc0': 'CC0', 'by': 'CC BY', 'by-sa': 'CC BY-SA', 'pdm': 'Public domain'}


def openverse_info(ident):
    """An Openverse image (Flickr, Commons and other open collections), only under a free licence that allows reuse and changes."""
    import urllib.request
    url = f'https://api.openverse.org/v1/images/{ident}/'
    with urllib.request.urlopen(urllib.request.Request(url, headers=IM.UA), timeout=30) as r:
        d = json.load(r)
    lic = (d.get('license') or '').lower()
    if lic not in OV_LICENCES:
        return None
    label = OV_LICENCES[lic] + (f" {d['license_version']}" if d.get('license_version') and lic not in ('pdm',) else '')
    site = {'flickr': 'Flickr', 'wikimedia': 'Wikimedia Commons'}.get(d.get('source'), (d.get('source') or '').replace('_', ' ').title())
    return {'thumb': d['url'], 'license': label, 'license_url': d.get('license_url') or '', 'author': d.get('creator') or 'Unknown author',
            'source': d.get('foreign_landing_url') or url, 'site': site, 'title': d.get('title') or ''}


def main():
    credits = json.load(open(CREDITS, encoding='utf-8')) if os.path.exists(CREDITS) else {}
    todo = [n for n in wanted() if n not in credits or not os.path.exists(os.path.join(ROOT, credits[n]['src']))]
    skipped = []
    os.makedirs(OUT, exist_ok=True)
    for i, name in enumerate(todo):
        try:
            meta = openverse_info(name[10:]) if name.startswith('openverse:') else IM.commons_info(name[5:])
            if not meta:
                skipped.append(name + ' (not a free file or not found)')
                continue
            slug = safe(name)
            IM.OUT_DIR = OUT
            w, h, size = IM.save_webp(meta['thumb'], slug)
            credits[name] = {'src': f'images/media/{slug}.webp', 'w': w, 'h': h, 'author': meta['author'][:140],
                             'license': meta['license'], 'license_url': meta['license_url'], 'source': meta['source'],
                             **({'site': meta['site']} if meta.get('site') else {})}
            print(f'{i + 1:3}/{len(todo)} {slug:50} {meta["license"]:14} {size // 1024} KB')
        except Exception as e:
            skipped.append(f'{name} ({type(e).__name__}: {e})')
        time.sleep(2.5)
        if i % 10 == 0:
            json.dump(credits, open(CREDITS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(credits, open(CREDITS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'\nmedia files: {len(credits)}; skipped: {len(skipped)}')
    for s in skipped:
        print('   ', s)


if __name__ == '__main__':
    main()
