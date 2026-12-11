"""Validate one data file for the Brisbane site. Usage: python tools/check_data.py <file.json>
Detects the shape (places array, events array, article object) and prints problems."""
import functools
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UI = json.load(open(os.path.join(HERE, 'data', 'ui.json'), encoding='utf-8'))
TYPES = set(UI['types']); REGIONS = set(UI['regions']); SECTIONS = {'places', 'parks', 'beaches', 'lookouts', 'museums', 'art', 'entertainment', 'dining', 'shopping', 'sport'}

def bil(v, where, probs):
    if v is None:
        probs.append(f'{where}: missing')
        return
    if not isinstance(v, dict) or not v.get('en') or not v.get('pt'):
        probs.append(f'{where}: needs {{"en","pt"}} both non-empty')

# "Title, by Jane Doe" or "Title by Jane Doe, Publisher"; not "battered by Alfred's deadly winds, heavy rains"
BYLINE = re.compile(r",\s*by\s+[A-Z]|\bby\s+(?:[A-Z][^\s,]*\s+){0,2}[A-Z][^\s,]*\s*,")

def sources(v, where, probs):
    if not isinstance(v, list) or len(v) < 2:
        probs.append(f'{where}: needs at least 2 sources'); return
    for s in v:
        if not isinstance(s, dict) or not s.get('t') or not str(s.get('u', '')).startswith('http'):
            probs.append(f'{where}: bad source {s}')
        elif ' by ' in s['t'].lower() and ',' in s['t'] and BYLINE.search(s['t']):
            probs.append(f'{where}: source title looks like it names an author: {s["t"]}')

def check_place(p, probs):
    w = p.get('slug', '?')
    for k in ('slug', 'section', 'type', 'name', 'suburb', 'region', 'lat', 'lng', 'summary', 'desc', 'facts', 'sources'):
        if k not in p: probs.append(f'{w}: missing {k}')
    if not re.fullmatch(r'[a-z0-9-]+', str(p.get('slug', ''))): probs.append(f'{w}: bad slug')
    if p.get('section') not in SECTIONS: probs.append(f'{w}: bad section {p.get("section")}')
    if p.get('type') not in TYPES: probs.append(f'{w}: unknown type {p.get("type")} (allowed: {sorted(TYPES)})')
    if p.get('region') not in REGIONS: probs.append(f'{w}: unknown region {p.get("region")}')
    for s2, t2 in (p.get('also') or {}).items():  # extra sections: {section: type in that section}
        if s2 not in SECTIONS or s2 == p.get('section'): probs.append(f'{w}: bad extra section {s2}')
        if t2 not in TYPES: probs.append(f'{w}: unknown type {t2} for extra section {s2}')
    for k in ('name', 'summary', 'desc'): bil(p.get(k), f'{w}.{k}', probs)
    if isinstance(p.get('summary'), dict) and len(p['summary'].get('en', '')) > 220: probs.append(f'{w}: summary.en too long')
    if not isinstance(p.get('facts'), list) or len(p['facts']) < 2: probs.append(f'{w}: needs 2+ facts')
    for i, f in enumerate(p.get('facts') or []): bil(f, f'{w}.facts[{i}]', probs)
    pr = p.get('practical') or {}
    for k in ('hours', 'price', 'access'):
        if k in pr: bil(pr[k], f'{w}.practical.{k}', probs)
    if 'bucket' in p: bil(p['bucket'], f'{w}.bucket', probs)
    if p.get('animal_use') is True: probs.append(f'{w}: animal_use entries must be excluded')
    sources(p.get('sources'), w, probs)
    for k in ('lat', 'lng'):
        if not isinstance(p.get(k), (int, float)): probs.append(f'{w}: {k} must be a number')

def check_event(e, probs):
    w = e.get('slug', '?')
    for k in ('slug', 'kind', 'name', 'months', 'when', 'summary', 'desc', 'sources'):
        if k not in e: probs.append(f'{w}: missing {k}')
    for k in ('kind', 'name', 'when', 'summary', 'desc'): bil(e.get(k), f'{w}.{k}', probs)
    if 'venue' in e: bil(e['venue'], f'{w}.venue', probs)
    if not isinstance(e.get('months'), list) or any(not isinstance(m, int) or m < 1 or m > 12 for m in e.get('months', [])): probs.append(f'{w}: months must be a list of 1-12')
    for i, f in enumerate(e.get('facts') or []): bil(f, f'{w}.facts[{i}]', probs)
    if e.get('animal_use') is True: probs.append(f'{w}: animal_use entries must be excluded')
    sources(e.get('sources'), w, probs)

def check_sections(a, probs):
    if not isinstance(a.get('sections'), list) or len(a['sections']) < 3: probs.append('needs 3+ sections')
    for i, s in enumerate(a.get('sections') or []):
        bil(s.get('h'), f'sections[{i}].h', probs); bil(s.get('p'), f'sections[{i}].p', probs)
        for j, x in enumerate(s.get('list') or []): bil(x, f'sections[{i}].list[{j}]', probs)

def check_article(a, probs):
    for k in ('title', 'lede'): bil(a.get(k), k, probs)
    check_sections(a, probs)
    if 'table' in a:
        rows = (a['table'] or {}).get('rows')
        if not isinstance(rows, list) or len(rows) != 12: probs.append('table.rows must have 12 rows')
        else:
            for r in rows:
                for k in ('max', 'min', 'rain', 'days'):
                    if not isinstance(r.get(k), (int, float)): probs.append(f'table row missing numeric {k}')
        bil((a['table'] or {}).get('caption'), 'table.caption', probs)
    sources(a.get('sources'), 'article', probs)

ROUTE_KEYS = set(UI['nav'])  # every route build.py generates

@functools.lru_cache(maxsize=None)
def place_slugs():
    out = set()
    for f in os.listdir(os.path.join(HERE, 'data', 'places')):
        if f.endswith('.json'):
            out |= {p['slug'] for p in json.load(open(os.path.join(HERE, 'data', 'places', f), encoding='utf-8'))}
    return out

def check_image(v, where, probs):
    if v is not None and not (isinstance(v, str) and ((v.startswith('File:') and re.search(r'\.(jpe?g|png|webp|tiff?)$', v, re.I))
                                                       or re.fullmatch(r'openverse:[0-9a-f-]{36}', v))):
        probs.append(f'{where}: image must be "File:Name.jpg" from Wikimedia Commons or "openverse:<id>"')

def check_blog(d, probs):
    for k in ('slug', 'order', 'date', 'title', 'dek', 'intro', 'items', 'sources'):
        if k not in d: probs.append(f'missing {k}')
    if not re.fullmatch(r'[a-z0-9-]+', str(d.get('slug', ''))): probs.append('bad slug')
    for k in ('title', 'dek', 'intro'): bil(d.get(k), k, probs)
    if 'outro' in d: bil(d['outro'], 'outro', probs)
    check_image(d.get('image'), 'cover', probs)
    slugs = place_slugs()
    items = d.get('items') or []
    if len(items) < 3: probs.append('needs 3+ items')
    for i, it in enumerate(items):
        w = f'items[{i}]'
        bil(it.get('title'), w + '.title', probs); bil(it.get('text'), w + '.text', probs)
        check_image(it.get('image'), w, probs)
        if it.get('place_slug') and it['place_slug'] not in slugs: probs.append(f'{w}: unknown place_slug {it["place_slug"]}')
        if not it.get('place_slug'):
            if not isinstance(it.get('sources'), list) or len(it['sources']) < 1: probs.append(f'{w}: needs sources or a place_slug')
    if 'cta' in d:
        c = d['cta']
        if c.get('route') not in ROUTE_KEYS: probs.append(f'cta.route must be one of {sorted(ROUTE_KEYS)}')
        bil(c.get('label'), 'cta.label', probs)
    if d.get('sources') or not all(it.get('sources') for it in items):  # a post whose every item cites its own sources needs no list of its own
        sources(d.get('sources'), 'post', probs)

def check_animals(d, probs):
    bil(d.get('intro'), 'intro', probs)
    n = 0
    for gi, g in enumerate(d.get('groups') or []):
        bil(g.get('name'), f'groups[{gi}].name', probs)
        for ai, a in enumerate(g.get('animals') or []):
            n += 1; w = f'groups[{gi}].animals[{ai}]'
            for k in ('name', 'text'): bil(a.get(k), f'{w}.{k}', probs)
            if not a.get('sci'): probs.append(f'{w}: missing sci')
            check_image(a.get('image'), w, probs)
            if not isinstance(a.get('sources'), list) or len(a['sources']) < 1: probs.append(f'{w}: needs sources')
    if n < 10: probs.append('needs 10+ animals')
    sources(d.get('sources'), 'animals', probs)

def check_neighbours(d, probs):
    bil(d.get('intro'), 'intro', probs)
    for i, n in enumerate(d.get('neighbours') or []):
        w = f'neighbours[{i}]'
        for k in ('name', 'lga', 'population', 'distance_km', 'lat', 'lng', 'desc', 'sources'):
            if k not in n: probs.append(f'{w}: missing {k}')
        bil(n.get('desc'), w + '.desc', probs); bil(n.get('direction'), w + '.direction', probs)
    sources(d.get('sources'), 'neighbours', probs)

def check_dogs(d, probs):
    """Off-leash dog beaches and parks (dogs.json): one table row each, citing the shared source list by index."""
    bil(d.get('intro'), 'intro', probs)
    sources(d.get('sources'), 'dogs', probs)
    n, slugs = len(d.get('sources') or []), set()
    feats = {'agility', 'small-dogs', 'water', 'lights', 'shade', 'toilets', 'parking', 'swimming'}
    for i, r in enumerate(d.get('rows') or []):
        w = f'rows[{i}] {r.get("slug")}'
        if r.get('slug') in slugs: probs.append(f'{w}: duplicate slug')
        slugs.add(r.get('slug'))
        if r.get('kind') not in ('beach', 'park'): probs.append(f'{w}: kind must be beach or park')
        if r.get('region') not in REGIONS: probs.append(f'{w}: unknown region {r.get("region")}')
        if r.get('fenced') not in ('yes', 'no', 'partly'): probs.append(f'{w}: fenced must be yes, no or partly')
        if not (-29 < float(r.get('lat', 0)) < -26 and 151.5 < float(r.get('lng', 0)) < 154): probs.append(f'{w}: coordinates outside the region')
        if set(r.get('features') or []) - feats: probs.append(f'{w}: unknown features {set(r["features"]) - feats}')
        bil(r.get('name'), w + '.name', probs); bil(r.get('note'), w + '.note', probs)
        if not r.get('src') or any(not isinstance(k, int) or not 0 <= k < n for k in r['src']): probs.append(f'{w}: src must list valid source indices')
    print(f'{len(d.get("rows") or [])} rows')


# Data files this script has no checks for. Telling the shapes apart by their keys would misread them
# (facts.json has "groups" like animals.json), so they are named here instead.
UNCHECKED = {'timeline.json', 'sites.json', 'buildings.json', 'calendar.json', 'facts.json', 'education.json', 'ui.json', 'home.json',
             'images.json', 'media.json', 'suburb_images.json', 'geography.json', 'heritage.json', 'kerbside.json', 'major_events.json',
             'mayors.json', 'people_social.json'}
BUILD_CHECKED = {'people', 'suburbs'}  # build.py checks these folders every time it runs (check_people, check_subtxt)

def main(path):
    folder, name = os.path.basename(os.path.dirname(os.path.abspath(path))), os.path.basename(path)
    try:
        data = json.load(open(path, encoding='utf-8'))
    except Exception as e:
        print('INVALID JSON:', e); sys.exit(1)
    if name in UNCHECKED or folder in BUILD_CHECKED:
        print(f'{name}: valid JSON, no other checks here' + (' (build.py checks this folder when it runs)' if folder in BUILD_CHECKED else ''))
        sys.exit(0)
    probs = []
    if name == 'numbers.json':  # Brisbane in numbers: links to facts, History and neighbours are checked by build.py (check_numbers)
        bil(data.get('intro'), 'intro', probs); sources(data.get('sources'), 'numbers', probs)
        for x in data.get('names', []) + data.get('tiles', []):
            for k in ('kind', 'text', 't', 'n'):
                if k in x:
                    bil(x[k], k, probs)
    elif name == 'history.json':  # intro and sources of the history timeline (the entries are in timeline.json)
        bil(data.get('intro'), 'intro', probs); sources(data.get('sources'), 'history', probs)
    elif name in ('about.json', 'privacy.json'):  # About and Privacy: titles come from the menu and they cite no sources
        bil(data.get('lede'), 'lede', probs); check_sections(data, probs)
    elif isinstance(data, dict) and 'items' in data and 'dek' in data:
        check_blog(data, probs)
    elif name == 'awards.json':  # Awards page: every award bilingual, two sources, a status, an official or archived link
        bil(data.get('intro'), 'intro', probs)
        slugs = set()
        for g in data.get('groups', []):
            bil(g.get('name'), f'{g.get("id")} name', probs)
            for a in g.get('awards', []):
                s = a.get('slug')
                if s in slugs: probs.append(f'{s} listed twice')
                slugs.add(s)
                for k in ('name', 'what', 'org'): bil(a.get(k), f'{s} {k}', probs)
                for k in ('who', 'prize', 'when'):
                    if a.get(k): bil(a[k], f'{s} {k}', probs)
                if a.get('status') not in ('active', 'discontinued'): probs.append(f'{s}: status must be active or discontinued')
                if not a.get('url', '').startswith('https://'): probs.append(f'{s}: no link')
                sources(a.get('sources'), s, probs)
        print(f'{len(slugs)} awards')
    elif name == 'timelines.json':  # themed timelines: every theme and entry bilingual, every entry with two sources
        bil(data.get('intro'), 'intro', probs)
        n = 0
        for th in data.get('themes', []):
            t = th.get('slug')
            for k in ('name', 'lede', 'criterion'): bil(th.get(k), f'{t} {k}', probs)
            for e in th.get('entries', []):
                n += 1
                w = f'{t} {e.get("year")}'
                if not isinstance(e.get('year'), int): probs.append(f'{w}: year must be a number')
                for k in ('title', 'text'): bil(e.get(k), f'{w} {k}', probs)
                sources(e.get('sources'), w, probs)
        print(f'{len(data.get("themes", []))} timelines, {n} entries')
    elif name == 'instagram.json':  # Follow on Instagram: named groups of handles, no handle twice, Brisbanised first in Guides
        seen = set()
        for g in data.get('groups', []):
            bil(g.get('name'), f'{g.get("id")} name', probs); bil(g.get('desc'), f'{g.get("id")} desc', probs)
            for a in g.get('accounts', []):
                h = a.get('h', '')
                if not re.fullmatch(r'[a-z0-9._]{1,30}', h): probs.append(f'bad handle {h!r}')
                if h in seen: probs.append(f'{h} listed twice')
                seen.add(h)
                if not a.get('n'): probs.append(f'{h}: no name')
        if [a['h'] for g in data.get('groups', []) if g['id'] == 'guides' for a in g['accounts']][:1] != ['brisbanised']: probs.append('Brisbanised must open Guides')
        bil(data.get('note'), 'note', probs)
        print(f'{len(seen)} accounts')
    elif isinstance(data, dict) and 'groups' in data:
        check_animals(data, probs)
    elif name == 'dogs.json':
        check_dogs(data, probs)
    elif name == 'music.json':  # Music artists page: the checks live next to the page (tools/music_page.py)
        sys.path.insert(0, HERE)
        from music_page import check_music
        sources(data.get('sources'), 'music', probs)
        probs += check_music(data)
        print(f'{len(data.get("rows") or [])} rows')
    elif name == 'skate.json':  # Skate parks and BMX tracks page: the checks live next to the page (tools/skate_page.py)
        sys.path.insert(0, HERE)
        from skate_page import check_skate
        sources(data.get('sources'), 'skate', probs)
        probs += check_skate(data)
        print(f'{len(data.get("rows") or [])} rows')
    elif name == 'itineraries.json':  # Itineraries: the checks live next to the page (tools/itineraries_page.py)
        sys.path.insert(0, HERE)
        from itineraries_page import check_itineraries
        probs += check_itineraries(data)
        print(f'{len(data.get("tours") or [])} tours')
    elif name == 'roadtrip.json':  # Australian road-trip calendar: the checks live next to the page (tools/roadtrip_page.py)
        sys.path.insert(0, HERE)
        from roadtrip_page import check_roadtrip
        probs += check_roadtrip(data)
        print(f'{len(data.get("months") or [])} months')
    elif name == 'itinerary_routes.json':  # walking routes written by tools/itinerary_routes.py
        for slug, r in data.items():
            if not isinstance(r, dict):
                probs.append(f'{slug}: old format, run tools/itinerary_routes.py --all')
                continue
            for k in ('legs', 'from', 'back'):
                for i, lg in enumerate(r.get(k) or []):
                    if not (isinstance(lg.get('min'), int) and lg.get('segs') and all(len(sg.get('line') or []) >= 2 for sg in lg['segs'])):
                        probs.append(f'{slug} {k} {i + 1}: needs min and a line')
        print(f'{len(data)} tours')
    elif name == 'redirects.json':  # moved addresses: old page path -> new page path, both .html, no chains
        pages = data.get('pages', {})
        for old, new in pages.items():
            if not (old.endswith('.html') and new.endswith('.html')) or old == new: probs.append(f'redirect {old}: bad paths')
            if new in pages: probs.append(f'redirect {old}: chain through {new}')
        print(f'{len(pages)} redirects')
    elif name == 'au_map.json':  # Australia outline for the road-trip map
        if sorted(data.get('states', {})) != sorted(['WA', 'NT', 'SA', 'QLD', 'NSW', 'VIC', 'TAS', 'ACT']): probs.append('au_map: states missing')
    elif isinstance(data, dict) and 'neighbours' in data:
        check_neighbours(data, probs)
    elif isinstance(data, list):
        slugs = set()
        for it in data:
            if it.get('slug') in slugs: probs.append(f'duplicate slug {it.get("slug")}')
            slugs.add(it.get('slug'))
            (check_event if 'months' in it or 'kind' in it else check_place)(it, probs)
        print(f'{len(data)} items')
    else:
        check_article(data, probs)
    for p in probs: print('PROBLEM', p)
    print('OK' if not probs else f'{len(probs)} problems')
    sys.exit(1 if probs else 0)

if __name__ == '__main__':
    main(sys.argv[1])
