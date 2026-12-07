"""Brisbanised · Itineraries: ready-made days out in Brisbane, each with three to five stops close enough to do on the
same day, in a sensible order, with the walk (or ferry) between them, a map and a route to open in Google Maps.

Every stop is a place that already has its own page on the site, so its facts (hours, prices, access) and their
sources live in tools/data/places/*.json and are shown here as they are. The tour adds only the order, a tip per
stop, how to get from one stop to the next, and when to go.

Data: tools/data/itineraries.json
    {"intro": {en, pt}, "sources": [{t, u}], "checked": "YYYY-MM-DD", "tours": [...]}
Each tour:
    slug, title {en, pt}, lede {en, pt}, area {en, pt}, tags [THEMES], length (half | full | evening),
    when {en, pt} (best day or time), cost (free | extras),
    stops [{place: <place slug>, stay {en, pt}, tip {en, pt}}]                     (3 to 5)
    legs  [{mode: walk | citycat | bus | train, text {en, pt} (optional)}]          (one fewer than stops)
    start {en, pt} and end {en, pt} (optional: how to get to the first stop and home from the last one;
          by default the first and last place's own "access" text)
Walking legs: tools/data/itinerary_routes.json, made by tools/itinerary_routes.py from OpenStreetMap routing
    {tour slug: [{km, min, line: [[lat, lng], ...]} or null per leg]}
"""
import json
import os
import sys
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = 'itineraries'
KIND = 'itinerary'
DATA = json.load(open(os.path.join(HERE, 'data', 'itineraries.json'), encoding='utf-8'))
_RP = os.path.join(HERE, 'data', 'itinerary_routes.json')
ROUTES_FILE = json.load(open(_RP, encoding='utf-8')) if os.path.exists(_RP) else {}
TOURS = DATA['tours']
THEMES = ('first-time', 'free', 'family', 'rainy', 'nature', 'river', 'heritage', 'markets', 'art', 'bayside', 'night')
LENGTHS = ('half', 'full', 'evening')
MODES = ('walk', 'citycat', 'bus', 'train')

LBL = {
    'first-time': {'en': 'First visit', 'pt': 'Primeira visita'},
    'free':       {'en': 'Free', 'pt': 'De graça'},
    'family':     {'en': 'With kids', 'pt': 'Com crianças'},
    'rainy':      {'en': 'Rainy day', 'pt': 'Dia de chuva'},
    'nature':     {'en': 'Nature', 'pt': 'Natureza'},
    'river':      {'en': 'River', 'pt': 'Rio'},
    'heritage':   {'en': 'Heritage', 'pt': 'Patrimônio'},
    'markets':    {'en': 'Markets', 'pt': 'Feiras'},
    'art':        {'en': 'Art', 'pt': 'Arte'},
    'bayside':    {'en': 'Bayside', 'pt': 'Baía'},
    'night':      {'en': 'After dark', 'pt': 'À noite'},
    'half':       {'en': 'Half a day', 'pt': 'Meio dia'},
    'full':       {'en': 'A full day', 'pt': 'Dia inteiro'},
    'evening':    {'en': 'An evening', 'pt': 'Uma noite'},
    'theme':      {'en': 'Theme', 'pt': 'Tema'},
    'length':     {'en': 'How long', 'pt': 'Duração'},
    'stops':      {'en': 'stops', 'pt': 'paradas'},
    'on_foot':    {'en': 'on foot', 'pt': 'a pé'},
    'n_tours':    {'en': 'itineraries', 'pt': 'roteiros'},
    'all_h':      {'en': 'Pick a day out', 'pt': 'Escolha um passeio'},
    'when':       {'en': 'Best time', 'pt': 'Melhor hora'},
    'cost_free':  {'en': 'Free from start to finish', 'pt': 'De graça do começo ao fim'},
    'cost_extras': {'en': 'Free to walk, with paid extras', 'pt': 'Grátis para andar, com extras pagos'},
    'start':      {'en': 'Getting there', 'pt': 'Como chegar'},
    'end':        {'en': 'Getting back', 'pt': 'Como voltar'},
    'stay':       {'en': 'Allow', 'pt': 'Reserve'},
    'hours':      {'en': 'Hours', 'pt': 'Horário'},
    'price':      {'en': 'Price', 'pt': 'Preço'},
    'more':       {'en': 'Full page', 'pt': 'Página completa'},
    'route':      {'en': 'Open the route in Google Maps', 'pt': 'Abrir o trajeto no Google Maps'},
    'walk':       {'en': 'Walk', 'pt': 'A pé'},
    'citycat':    {'en': 'CityCat', 'pt': 'CityCat'},
    'bus':        {'en': 'Bus', 'pt': 'Ônibus'},
    'train':      {'en': 'Train', 'pt': 'Trem'},
    'min':        {'en': 'min', 'pt': 'min'},
    'walk_note':  {'en': 'Walking times are estimates from OpenStreetMap routing on flat ground; allow longer for hills, heat and stops.',
                   'pt': 'Os tempos a pé são estimativas do roteamento do OpenStreetMap em terreno plano; conte mais tempo para ladeiras, calor e paradas.'},
    'map_t':      {'en': 'Map of the stops', 'pt': 'Mapa das paradas'},
    'others':     {'en': 'More itineraries', 'pt': 'Mais roteiros'},
    'stop_src':   {'en': 'Each stop\'s facts, with their sources, are on its own page.', 'pt': 'Os dados de cada parada, com as fontes, estão na página dela.'},
}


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


def places_of(B, t):
    return [B.PLACE_BY_SLUG[s['place']] for s in t['stops']]


def legs_of(t):
    """Each leg with its walking figures (from itinerary_routes.json) merged in."""
    r = ROUTES_FILE.get(t['slug']) or []
    return [dict(lg, **(r[i] if i < len(r) and r[i] else {})) for i, lg in enumerate(t['legs'])]


def walk_km(t):
    return sum(lg.get('km', 0) for lg in legs_of(t) if lg['mode'] == 'walk')


def fmt_km(v, lang):
    s = f'{v:.1f}'
    return s.replace('.', ',') if lang == 'pt' else s


def cover(B, t):
    for s in [t.get('cover')] + [x['place'] for x in t['stops']]:
        if s and B.place_img(s):
            return B.place_img(s)
    return None


def gmaps_url(B, t):
    ps = places_of(B, t)
    ll = lambda p: f"{p['lat']},{p['lng']}"  # noqa: E731
    u = f'https://www.google.com/maps/dir/?api=1&origin={ll(ps[0])}&destination={ll(ps[-1])}'
    if len(ps) > 2:
        u += '&waypoints=' + quote('|'.join(ll(p) for p in ps[1:-1]), safe=',')
    if all(lg['mode'] == 'walk' for lg in t['legs']):
        u += '&travelmode=walking'
    return u


def meta_line(B, t, lang):
    esc = B.esc
    km = walk_km(t)
    bits = [f'<span><b>{len(t["stops"])}</b> {esc(lb("stops", lang))}</span>']
    if km:
        bits.append(f'<span><b>{fmt_km(km, lang)} km</b> {esc(lb("on_foot", lang))}</span>')
    bits.append(f'<span>{esc(lb(t["length"], lang))}</span>')
    return ''.join(bits)


def tags_html(B, t, lang):
    return ''.join(f'<span class="it-tag t-{g}">{B.esc(lb(g, lang))}</span>' for g in t['tags'])


def tour_card(B, t, lang, path):
    esc, T = B.esc, B.T
    rel = B.rel_prefix(path)
    name = T(t['title'], lang)
    return (f'<article class="card it-card" data-theme="{" ".join(t["tags"])}" data-length="{t["length"]}"'
            f' data-name="{esc((name + " " + T(t["area"], lang) + " " + " ".join(T(p["name"], lang) for p in places_of(B, t))).lower())}">'
            f'<a href="{rel}{B.path_of(KIND, t, lang)}">{B.card_media(cover(B, t), name, rel)}'
            f'<div class="card-body"><div class="card-top"><span class="typ">{esc(T(t["area"], lang))}</span>'
            f'{"<span class=\"free\">" + esc(B.L("free_tag", lang)) + "</span>" if t["cost"] == "free" else ""}</div>'
            f'<h3>{esc(name)}</h3><p class="it-meta">{meta_line(B, t, lang)}</p>'
            f'<ol class="it-mini">{"".join(f"<li>{esc(T(p["name"], lang))}</li>" for p in places_of(B, t))}</ol></div></a></article>')


def itineraries_page(lang):
    """The index: every itinerary as a card, filterable by theme and length."""
    B = _b()
    esc, T = B.esc, B.T
    path = B.ROUTES[KEY][lang]
    title, desc = B.page_title(KEY, lang), T(B.UI['section_lede'][KEY], lang)
    used = [g for g in THEMES if any(g in t['tags'] for t in TOURS)]
    groups = [B.chips(lang, 'theme', [(g, lb(g, lang)) for g in used], lb('theme', lang)),
              B.chips(lang, 'length', [(g, lb(g, lang)) for g in LENGTHS if any(t['length'] == g for t in TOURS)], lb('length', lang))]
    cards = ''.join(tour_card(B, t, lang, path) for t in TOURS)
    nfree = sum(t['cost'] == 'free' for t in TOURS)
    stats = (f'<p class="stats"><span><b>{len(TOURS)}</b> {esc(lb("n_tours", lang))}</span>'
             f'<span><b>{nfree}</b> {esc(lb("cost_free", lang).lower())}</span></p>')
    body = (B.page_head(lang, path, KEY, esc(B.nav_label(KEY, lang)), esc(desc), stats)
            + f'<section class="wrap article">{B.paras(DATA.get("intro"), lang)}</section>'
            + '<div data-fscope>'
            + f'<div class="wrap sec-h" id="all"><h2>{esc(lb("all_h", lang))}</h2><p class="count"><b data-count>{len(TOURS)}</b> {esc(lb("n_tours", lang))}</p></div>'
            + B.filter_bar(lang, groups)
            + f'<section class="wrap block"><div class="grid cards it-grid" data-cards>{cards}</div>'
            f'<p class="empty" data-empty hidden>{esc(B.L("no_results", lang))}</p></section></div>'
            + f'<section class="wrap article">{B.sources_block(DATA.get("sources", []), lang)}{B.checked_line(DATA.get("checked", B.TODAY), lang)}</section>')
    ld = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': title, 'url': B.BASE + path, 'numberOfItems': len(TOURS),
          'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': T(t['title'], lang), 'url': B.BASE + B.path_of(KIND, t, lang)}
                              for i, t in enumerate(TOURS)]}
    B.page(lang, path, KEY, title, desc, body, ld)


def leg_html(B, lg, lang):
    esc, T = B.esc, B.T
    if lg['mode'] == 'walk' and lg.get('min') is not None:
        head = f'{esc(lb("walk", lang))} · {lg["min"]} {esc(lb("min", lang))} · {fmt_km(lg["km"], lang)} km'
    else:
        head = esc(lb(lg['mode'], lang))
    txt = f' <span>{esc(T(lg["text"], lang))}</span>' if lg.get('text') else ''
    return f'<li class="it-leg m-{lg["mode"]}"><b>{head}</b>{txt}</li>'


def tour_page(t, lang):
    B = _b()
    esc, T = B.esc, B.T
    path = B.path_of(KIND, t, lang)
    rel = B.rel_prefix(path)
    name = T(t['title'], lang)
    ps = places_of(B, t)
    legs = legs_of(t)
    items = []
    for i, (s, p) in enumerate(zip(t['stops'], ps)):
        pr = p.get('practical') or {}
        rows = ''
        if s.get('stay'):
            rows += f'<li><b>{esc(lb("stay", lang))}</b> {esc(T(s["stay"], lang))}</li>'
        for k in ('hours', 'price'):
            if T(pr.get(k), lang):
                rows += f'<li><b>{esc(lb(k, lang))}</b> {esc(T(pr[k], lang))}</li>'
        im = B.place_img(p['slug'])
        pic = f'<a class="it-pic" href="{rel}{B.path_of("place", p, lang)}">{B.img_tag(im, T(p["name"], lang), rel)}</a>' if im else ''
        items.append(f'<li class="it-stop" id="s{i + 1}"><span class="it-n">{i + 1}</span><div class="it-sb">{pic}'
                     f'<p class="it-typ">{esc(B.type_label(p["type"], lang))} · {esc(p.get("suburb", ""))}</p>'
                     f'<h2><a href="{rel}{B.path_of("place", p, lang)}">{esc(T(p["name"], lang))}</a></h2>'
                     f'<p>{esc(T(s["tip"], lang))}</p><ul class="it-prac">{rows}</ul>'
                     f'<a class="it-more" href="{rel}{B.path_of("place", p, lang)}">{esc(lb("more", lang))} →</a></div></li>')
        if i < len(legs):
            items.append(leg_html(B, legs[i], lang))
    start = T(t.get('start'), lang) or T((ps[0].get('practical') or {}).get('access'), lang)
    end = T(t.get('end'), lang) or T((ps[-1].get('practical') or {}).get('access'), lang)
    pts = [[p['lat'], p['lng'], T(p['name'], lang)] for p in ps]
    lines = [lg.get('line') or [[a['lat'], a['lng']], [b['lat'], b['lng']]] for lg, a, b in zip(legs, ps, ps[1:])]
    dashed = [lg['mode'] != 'walk' for lg in legs]
    mapdata = esc(json.dumps({'p': pts, 'l': lines, 'd': dashed}, ensure_ascii=False, separators=(',', ':')))
    side = (f'<aside class="it-side"><div class="it-map" data-tour-map="{mapdata}" role="application" aria-label="{esc(lb("map_t", lang))}"></div>'
            f'<p><a class="btn" href="{esc(gmaps_url(B, t))}" target="_blank" rel="noopener">{esc(lb("route", lang))} ↗</a></p>'
            f'<dl class="it-dl"><dt>{esc(lb("when", lang))}</dt><dd>{esc(T(t["when"], lang))}</dd>'
            f'<dt>{esc(lb("start", lang))}</dt><dd>{esc(start)}</dd><dt>{esc(lb("end", lang))}</dt><dd>{esc(end)}</dd>'
            f'<dt>{esc(lb("price", lang))}</dt><dd>{esc(lb("cost_" + t["cost"], lang))}</dd></dl></aside>')
    srcs = list(DATA.get('sources', [])) + [x for p in ps for x in p.get('sources', [])]
    others = [x for x in TOURS if x['slug'] != t['slug']]
    k = TOURS.index(t)
    nxt = (others[k:] + others[:k])[:3]
    kicker = f'<p class="it-kick">{tags_html(B, t, lang)}</p>'
    body = (B.page_head(lang, path, KEY, esc(name), esc(T(t['lede'], lang)), f'<p class="stats it-stats">{meta_line(B, t, lang)}</p>', name, kicker)
            + f'<section class="wrap it-wrap"><ol class="it-list">{"".join(items)}</ol>{side}</section>'
            + f'<section class="wrap article"><p class="note small">{esc(lb("walk_note", lang))} {esc(lb("stop_src", lang))}</p>'
            f'{B.sources_block(srcs, lang)}{B.checked_line(DATA.get("checked", B.TODAY), lang)}</section>'
            + f'<section class="wrap block"><h2 class="line-h">{esc(lb("others", lang))}</h2><div class="grid cards it-grid">{"".join(tour_card(B, x, lang, path) for x in nxt)}</div></section>')
    ld = {'@context': 'https://schema.org', '@type': 'TouristTrip', 'name': name, 'description': T(t['lede'], lang), 'url': B.BASE + path,
          'inLanguage': B.HTML_LANG[lang],
          'itinerary': {'@type': 'ItemList', 'numberOfItems': len(ps), 'itemListElement': [
              {'@type': 'ListItem', 'position': i + 1, 'item': {'@type': 'TouristAttraction', 'name': T(p['name'], lang), 'url': B.BASE + B.path_of('place', p, lang),
                                                                 'geo': {'@type': 'GeoCoordinates', 'latitude': p['lat'], 'longitude': p['lng']}}}
              for i, p in enumerate(ps)]}}
    im = cover(B, t)
    B.page(lang, path, KEY, B.site_title(name, lang), T(t['lede'], lang), body, ld, B.LEAFLET, (B.BASE + im['src']) if im else None)


def itineraries_index(lang, add):
    """Feed the search box: add(group, name, kind, path, extra)."""
    B = _b()
    for t in TOURS:
        add('itinerary', B.T(t['title'], lang), B.nav_label(KEY, lang), B.path_of(KIND, t, lang), B.T(t['area'], lang))


def itineraries_llms():
    B = _b()
    out = [f"\n## {B.nav_label(KEY, 'en')} ({B.BASE}{B.ROUTES[KEY]['en']})\n"]
    for t in TOURS:
        out.append(f"- [{B.T(t['title'], 'en')}]({B.BASE}{B.path_of(KIND, t, 'en')}): {B.T(t['lede'], 'en')} "
                   f"Stops: {', '.join(B.T(p['name'], 'en') for p in places_of(B, t))}.")
    return out


def check_itineraries(data=None, B=None):
    """Problems in itineraries.json (or in the data given)."""
    data = DATA if data is None else data
    out, seen = [], set()
    bil = lambda v: isinstance(v, dict) and all(v.get(lg) for lg in ('en', 'pt'))  # noqa: E731
    if not bil(data.get('intro')):
        out.append('itineraries: intro missing a language')
    for t in data.get('tours', []):
        k = f"itinerary {t.get('slug', '?')}"
        if t.get('slug') in seen:
            out.append(f'{k}: duplicate slug')
        seen.add(t.get('slug'))
        for f in ('title', 'lede', 'area', 'when'):
            if not bil(t.get(f)):
                out.append(f'{k}: {f} missing a language')
        if not t.get('tags') or any(g not in THEMES for g in t['tags']):
            out.append(f'{k}: unknown tag in {t.get("tags")}')
        if t.get('length') not in LENGTHS:
            out.append(f'{k}: length must be half, full or evening')
        if t.get('cost') not in ('free', 'extras'):
            out.append(f'{k}: cost must be free or extras')
        stops = t.get('stops') or []
        if not 3 <= len(stops) <= 5:
            out.append(f'{k}: needs 3 to 5 stops')
        for s in stops:
            if not bil(s.get('tip')):
                out.append(f'{k}: stop {s.get("place")} has no tip in both languages')
            if B is not None and s.get('place') not in B.PLACE_BY_SLUG:
                out.append(f'{k}: no place {s.get("place")}')
        legs = t.get('legs') or []
        if len(legs) != max(len(stops) - 1, 0):
            out.append(f'{k}: needs one leg between each pair of stops')
        for lg in legs:
            if lg.get('mode') not in MODES:
                out.append(f'{k}: unknown leg mode {lg.get("mode")}')
            if lg.get('mode') != 'walk' and not bil(lg.get('text')):
                out.append(f'{k}: a {lg.get("mode")} leg needs a text in both languages')
        r = ROUTES_FILE.get(t.get('slug'))
        if data is DATA and any(lg.get('mode') == 'walk' for lg in legs) and not r:
            out.append(f'{k}: no walking routes yet (run tools/itinerary_routes.py)')
    return out
