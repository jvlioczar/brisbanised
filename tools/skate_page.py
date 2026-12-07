"""Brisbanised · the Skate parks and BMX tracks page: every council skate facility and BMX park in Brisbane, plus the
skate parks and BMX tracks of the neighbouring councils that have their own page on the site, in one table.

Data: tools/data/skate.json  {"intro": {en, pt}, "rows": [...], "sources": [{"t", "u"}], "checked": "YYYY-MM-DD"}
Each row:
    slug, kinds (["skate"], ["bmx"] or both), name {en, pt}, park (the park it sits in, as the council names it),
    address, suburb, region, lat, lng, page (optional: slug of a place in places/sport.json with its own page),
    src (indices into "sources")

build.py calls skate_page(lang) once per language. The helpers (page, filter_bar, chips...) are build.py's own:
this module borrows them from the running build module, so it never loads the data twice.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = 'skate'
KINDS = ('skate', 'bmx')
SKATE = json.load(open(os.path.join(HERE, 'data', 'skate.json'), encoding='utf-8'))

LBL = {
    'skate':     {'en': 'Skate', 'pt': 'Skate'},
    'bmx':       {'en': 'BMX', 'pt': 'BMX'},
    'skate_n':   {'en': 'skate spots', 'pt': 'pistas de skate'},
    'bmx_n':     {'en': 'BMX tracks', 'pt': 'pistas de BMX'},
    'all_h':     {'en': 'Every skate park and BMX track', 'pt': 'Todas as pistas de skate e BMX'},
    'kind':      {'en': 'Skate or BMX', 'pt': 'Skate ou BMX'},
    'what':      {'en': 'What', 'pt': 'O quê'},
    'park':      {'en': 'Park', 'pt': 'Parque'},
    'page':      {'en': 'Full page', 'pt': 'Página completa'},
    'n_places':  {'en': 'places', 'pt': 'lugares'},
}

# Map pin type (ui.json "types") for each mix of kinds.
TYPE_OF = {('skate',): 'skate-park', ('bmx',): 'bmx-track', ('bmx', 'skate'): 'skate-bmx'}


def _b():
    """The build module that is running (build.py as a script, or imported by the tests)."""
    m = sys.modules.get('__main__')
    if m is not None and hasattr(m, 'filter_bar') and hasattr(m, 'ROUTES'):
        return m
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import build
    return build


def lb(k, lang):
    return LBL[k][lang]


def type_of(x):
    return TYPE_OF[tuple(sorted(x['kinds']))]


def place_of(x):
    B = _b()
    return next((p for p in B.PLACES if p['slug'] == x.get('page')), None) if x.get('page') else None


def where_text(x):
    """Park and street address, without repeating the park when the address already starts with it."""
    park, addr = x.get('park', ''), x.get('address', '')
    if park and addr.startswith(park):
        return addr
    return ', '.join(s for s in (park, addr) if s)


def page_slugs():
    """Places with their own page that the table lists: data.js tags them so they show on this page's map."""
    return {x['page'] for x in SKATE['rows'] if x.get('page')}


def skate_page(lang):
    """Skate parks and BMX tracks: one filterable, sortable table (region, skate or BMX) and a map of every row."""
    B = _b()
    esc, T = B.esc, B.T
    key = KEY
    path = B.ROUTES[key][lang]
    rel = B.rel_prefix(path)
    title, desc = B.page_title(key, lang), T(B.UI['section_lede'][key], lang)
    src = SKATE.get('sources', [])
    items = sorted(SKATE['rows'], key=lambda x: (B.UI_REGION_ORDER.get(x.get('region'), 9), T(x['name'], lang).lower()))
    rows = ''
    for x in items:
        kinds = [k for k in KINDS if k in x['kinds']]
        p = place_of(x)
        name = f'<b>{esc(T(x["name"], lang))}</b>'
        if p:
            name = f'<a href="{rel}{B.path_of("place", p, lang)}">{name}</a>'
        links = ' '.join(f'<a href="{esc(src[i]["u"])}" rel="noopener nofollow" target="_blank" title="{esc(src[i]["t"])}">[{i + 1}]</a>'
                         for i in x.get('src', []) if i < len(src))
        osm = f'https://www.openstreetmap.org/?mlat={x["lat"]}&amp;mlon={x["lng"]}#map=17/{x["lat"]}/{x["lng"]}'
        what = ' + '.join(lb(k, lang) for k in kinds)
        rows += (f'<tr class="card" id="{esc(x["slug"])}" data-region="{esc(x.get("region", "brisbane"))}" data-kind="{" ".join(kinds)}"'
                 f' data-name="{esc((T(x["name"], lang) + " " + x.get("park", "") + " " + x.get("suburb", "")).lower())}">'
                 f'<td data-v="{esc(T(x["name"], lang))}">{name}<small>{esc(where_text(x))}</small></td>'
                 f'<td data-v="{esc(x.get("suburb", ""))}">{B.suburb_link(x.get("suburb", ""), lang, rel)}<small>{esc(B.region_label(x.get("region", "brisbane"), lang))}</small></td>'
                 f'<td data-v="{esc(what)}">{esc(what)}</td>'
                 f'<td><a href="{osm}" rel="noopener nofollow" target="_blank">{esc(B.L("dog_map_link", lang))} ↗</a> <small class="src-n">{links}</small></td></tr>')
    groups = []
    regions = [r for r in B.UI['regions'] if any(x.get('region') == r for x in items)]
    if len(regions) > 1:
        groups.append(B.chips(lang, 'region', [(r, B.region_label(r, lang)) for r in regions], B.L('region', lang)))
    groups.append(B.chips(lang, 'kind', [(k, lb(k, lang)) for k in KINDS], lb('kind', lang)))
    th = B.sort_heads([B.L('mayor_name', lang), B.L('edu_where', lang), lb('what', lang)]) + f'<th>{esc(B.L("dog_links", lang))}</th>'
    ns = sum('skate' in x['kinds'] for x in items)
    nb = sum('bmx' in x['kinds'] for x in items)
    stats = (f'<p class="stats"><span><b>{ns}</b> {esc(lb("skate_n", lang))}</span><span><b>{nb}</b> {esc(lb("bmx_n", lang))}</span>'
             f'<a href="{rel}{B.ROUTES["map"][lang]}#{KEY}">{esc(B.L("open_map", lang))} →</a></p>')
    body = (B.page_head(lang, path, key, esc(B.nav_label(key, lang)), esc(desc), stats)
            + f'<section class="wrap article">{B.paras(SKATE.get("intro"), lang)}</section>'
            + f'<section class="wrap block"><h2 class="line-h">{esc(B.L("on_the_map", lang))}</h2><div class="secmap" data-map-section="{KEY}" role="application" aria-label="Map"></div></section>'
            + '<div data-fscope>'
            + f'<div class="wrap sec-h" id="all"><h2>{esc(lb("all_h", lang))}</h2>'
            f'<p class="count"><b data-count>{len(items)}</b> {esc(lb("n_places", lang))} · {esc(B.L("sort_hint", lang))}</p></div>'
            + B.filter_bar(lang, groups)
            + f'<section class="wrap tbl-wrap"><table class="geo edu-t dog-t sk-t sortable"><thead><tr>{th}</tr></thead><tbody data-cards>{rows}</tbody></table></section>'
            f'<p class="wrap empty" data-empty hidden>{esc(B.L("no_results", lang))}</p></div>'
            + f'<section class="wrap article">{B.sources_block(src, lang)}{B.checked_line(SKATE.get("checked", B.TODAY), lang)}</section>')
    ld = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': title, 'url': B.BASE + path, 'numberOfItems': len(items),
          'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'item': {'@type': 'SportsActivityLocation', 'name': T(x['name'], lang),
                               'geo': {'@type': 'GeoCoordinates', 'latitude': x['lat'], 'longitude': x['lng']}}} for i, x in enumerate(items)]}
    B.page(lang, path, key, title, desc, body, ld, B.LEAFLET)


def skate_map_items():
    """Map points for data.js. Rows with their own place page are already on the map as places (tagged via page_slugs)."""
    B = _b()
    out = []
    for x in SKATE['rows']:
        if x.get('page'):
            continue
        out.append({'slug': 'sk-' + x['slug'], 's': KEY, 't': type_of(x), 'n': x['name'], 'sub': x.get('suburb', ''), 'lat': x['lat'], 'lng': x['lng'],
                    'u': {lg: f"{B.ROUTES[KEY][lg]}#{x['slug']}" for lg in B.LANGS}, 'sum': {lg: where_text(x) for lg in B.LANGS}})
    return out


def skate_index(lang, add):
    """Feed the search box: add(group, name, kind, path, extra). Rows with their own page are found as places."""
    B = _b()
    for x in SKATE['rows']:
        if not x.get('page'):
            add('skate', B.T(x['name'], lang), B.type_label(type_of(x), lang), f"{B.ROUTES[KEY][lang]}#{x['slug']}", x.get('suburb', ''))


def skate_llms():
    """Lines for llms.txt."""
    B = _b()
    out = [f"\n## {B.nav_label(KEY, 'en')} ({B.BASE}{B.ROUTES[KEY]['en']})\n"]
    out += [f"- {B.T(x['name'], 'en')} ({' and '.join(LBL[k]['en'] for k in KINDS if k in x['kinds'])}, {x.get('suburb', '')}): {where_text(x)}"
            for x in SKATE['rows']]
    return out


def check_skate(data=None):
    """Problems in skate.json (or in the data given), for build.py's warnings and tools/check_data.py."""
    data = SKATE if data is None else data
    out, seen = [], set()
    n_src = len(data.get('sources', []))
    if not all((data.get('intro') or {}).get(lg) for lg in ('en', 'pt')):
        out.append('skate: intro missing a language')
    for s in data.get('sources', []):
        if not s.get('t') or not s.get('u'):
            out.append(f'skate: source without title or URL: {s}')
    for x in data.get('rows', []):
        sl = x.get('slug', '?')
        if sl in seen:
            out.append(f'skate {sl}: duplicate slug')
        seen.add(sl)
        if not x.get('kinds') or any(k not in KINDS for k in x['kinds']):
            out.append(f'skate {sl}: kinds must be skate and/or bmx')
        if not all((x.get('name') or {}).get(lg) for lg in ('en', 'pt')):
            out.append(f'skate {sl}: name missing a language')
        if not isinstance(x.get('lat'), (int, float)) or not isinstance(x.get('lng'), (int, float)):
            out.append(f'skate {sl}: no coordinates')
        elif not (-28.2 < x['lat'] < -26.8 and 152.3 < x['lng'] < 153.6):
            out.append(f'skate {sl}: coordinates outside Greater Brisbane')
        if not x.get('src') or any(not isinstance(i, int) or i >= n_src for i in x['src']):
            out.append(f'skate {sl}: bad or missing src')
    return out
