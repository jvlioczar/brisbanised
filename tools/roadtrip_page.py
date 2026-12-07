"""Brisbanised · the Australian road-trip calendar: a month-by-month calendar of Australian coastlines and regions (the one
that circulates on social media), checked against tourism bodies and the Bureau of Meteorology, with stops for each
region and how to get there from Brisbane. Queensland gets more stops, and links to the site's own pages.

Data: tools/data/roadtrip.json
    {"intro": {en, pt}, "months": [...], "checked": "YYYY-MM-DD"}
Each month:
    m (1-12), region {en, pt}, state (WA NT SA QLD NSW VIC TAS), route {en, pt}, verdict (yes | partly | no),
    best {en, pt}, why {en, pt}, climate {station, url, max, min, rain, best_month: null | {m, max, min, rain}},
    stops [{name, note {en, pt}, lat, lng, page (optional: "place:<slug>" or "beyond:<slug>")}],
    from_bne {en, pt}, sources [{t, u}]
Map: tools/data/au_map.json (Natural Earth states, simplified by hand once; see its "note").

build.py calls roadtrip_page(lang) once per language and borrows its helpers from the running build module.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = 'roadtrip'
RT = json.load(open(os.path.join(HERE, 'data', 'roadtrip.json'), encoding='utf-8'))
AU = json.load(open(os.path.join(HERE, 'data', 'au_map.json'), encoding='utf-8'))
VERDICTS = ('yes', 'partly', 'no')
STATES = ('WA', 'NT', 'SA', 'QLD', 'NSW', 'VIC', 'TAS')
BNE = (-27.4705, 153.026)

# Where each month sits on the map: (lat, lng) of the region, and where its badge goes, in map pixels from that point.
ANCHORS = {
    1: (-38.55, 143.6, -10, 52),
    2: (-30.3, 153.1, 58, 0),
    3: (-26.6, 153.1, 58, -14),
    4: (-17.2, 145.9, 46, -28),
    5: (-24.6, 131.6, 0, 0),
    6: (-12.9, 131.3, 0, -34),
    7: (-16.6, 124.4, -30, -40),
    8: (-22.4, 113.9, -44, -4),
    9: (-33.9, 115.2, -42, 30),
    10: (-33.85, 121.9, 0, 52),
    11: (-35.4, 137.6, 0, 56),
    12: (-42.0, 147.0, 64, 12),
}
STATE_LABELS = {'WA': (-26.0, 121.5), 'NT': (-20.0, 133.4), 'SA': (-29.6, 134.6), 'QLD': (-22.6, 144.3),
                'NSW': (-32.6, 146.6), 'VIC': (-36.9, 143.6)}

LBL = {
    'glance':    {'en': 'The year at a glance', 'pt': 'O ano num relance'},
    'map_t':     {'en': 'Map of Australia with the twelve months of the calendar', 'pt': 'Mapa da Austrália com os doze meses do calendário'},
    'map_cap':   {'en': 'Tap a month to jump to it. The dashed line is the loop the calendar draws around the country; the star is Brisbane.',
                  'pt': 'Toque em um mês para ir até ele. A linha tracejada é a volta que o calendário desenha pelo país; a estrela é Brisbane.'},
    'v_yes':     {'en': 'Good month', 'pt': 'Bom mês'},
    'v_partly':  {'en': 'Works, not the best', 'pt': 'Dá, mas não é o melhor'},
    'v_no':      {'en': 'Better in other months', 'pt': 'Melhor em outros meses'},
    'month':     {'en': 'Month', 'pt': 'Mês'},
    'region':    {'en': 'Region', 'pt': 'Região'},
    'verdict':   {'en': 'Our check', 'pt': 'Nossa checagem'},
    'best':      {'en': 'Best time', 'pt': 'Melhor época'},
    'climate':   {'en': 'Average in {m}', 'pt': 'Média em {m}'},
    'climate_b': {'en': 'Average in {m}, the better month', 'pt': 'Média em {m}, o mês melhor'},
    'max':       {'en': 'max', 'pt': 'máx.'},
    'min':       {'en': 'min', 'pt': 'mín.'},
    'rain':      {'en': 'rain', 'pt': 'chuva'},
    'bom':       {'en': 'Bureau of Meteorology, {s}', 'pt': 'Bureau of Meteorology, {s}'},
    'stops':     {'en': 'Worth the stop', 'pt': 'Vale a parada'},
    'from_bne':  {'en': 'From Brisbane', 'pt': 'Saindo de Brisbane'},
    'on_site':   {'en': 'on Brisbanised', 'pt': 'no Brisbanised'},
    'near':      {'en': 'Close to home', 'pt': 'Perto de casa'},
    'sources':   {'en': 'Sources for {m}', 'pt': 'Fontes de {m}'},
    'osm':       {'en': 'Map', 'pt': 'Mapa'},
    'map_src':   {'en': 'Map: Natural Earth (public domain), simplified.', 'pt': 'Mapa: Natural Earth (domínio público), simplificado.'},
    'n_yes':     {'en': 'months hold up', 'pt': 'meses se sustentam'},
    'n_partly':  {'en': 'work with caveats', 'pt': 'funcionam com ressalvas'},
    'n_no':      {'en': 'are better in another month', 'pt': 'ficam melhores em outro mês'},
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


def months():
    return sorted(RT['months'], key=lambda x: x['m'])


def month_name(B, m, lang):
    return B.UI['months'][lang][m - 1]


def anchor_id(B, m):
    return B.UI['months']['en'][m - 1].lower()


def xy(lat, lng):
    p = AU['proj']
    return (lng - p['lon0']) * p['k'] * p['s'], (p['lat0'] - lat) * p['s']


def fmt(v, lang):
    s = f'{v:.1f}' if isinstance(v, float) and v != int(v) else f'{v:.0f}'
    return s.replace('.', ',') if lang == 'pt' else s


def stop_link(B, s, lang, rel):
    """(href, label) for a stop that has its own page on the site, else None."""
    pg = s.get('page')
    if not pg:
        return None
    kind, slug = pg.split(':', 1)
    if kind == 'place' and slug in B.PLACE_BY_SLUG:
        return f'{rel}{B.path_of("place", B.PLACE_BY_SLUG[slug], lang)}'
    if kind == 'beyond':
        n = next((n for n in B.NBS if n['slug'] == slug), None)
        if n:
            return f'{rel}{B.path_of("beyond", n, lang)}'
    return None


def smooth_loop(pts):
    """Closed Catmull-Rom curve through the points, as an SVG path."""
    n = len(pts)
    d = f'M{pts[0][0]:.1f},{pts[0][1]:.1f}'
    for i in range(n):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f' C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}'
    return d + 'Z'


def map_svg(B, lang):
    esc = B.esc
    ms = months()
    by_m = {x['m']: x for x in ms}
    W, H = AU['w'], AU['h']
    out = [f'<svg class="rt-map" viewBox="-60 -30 {W + 130} {H + 70}" role="img" aria-labelledby="rt-map-t"><title id="rt-map-t">{esc(lb("map_t", lang))}</title>']
    for st, d in AU['states'].items():
        cls = ' qld' if st == 'QLD' else ''
        out.append(f'<path class="rt-st{cls}" d="{d}"/>')
    for st, (la, ln) in STATE_LABELS.items():
        x, y = xy(la, ln)
        out.append(f'<text class="rt-stl" x="{x:.0f}" y="{y:.0f}" text-anchor="middle">{st}</text>')
    loop = [xy(*ANCHORS[m][:2]) for m in sorted(ANCHORS)]
    out.append(f'<path class="rt-loop" d="{smooth_loop(loop)}"/>')
    for x in ms:
        for s in x['stops']:
            sx, sy = xy(s['lat'], s['lng'])
            out.append(f'<circle class="rt-sd {x["verdict"]}" cx="{sx:.1f}" cy="{sy:.1f}" r="4"><title>{esc(s["name"])}</title></circle>')
    bx, by = xy(*BNE)
    star = ' '.join(f'{bx + r * math.sin(a):.1f},{by - r * math.cos(a):.1f}'
                    for i in range(10) for a, r in [(i * math.pi / 5, 13 if i % 2 == 0 else 5.5)])
    out.append(f'<polygon class="rt-bne" points="{star}"/><text class="rt-bnel" x="{bx - 18:.0f}" y="{by + 5:.0f}" text-anchor="end">Brisbane</text>')
    for m in sorted(ANCHORS):
        la, ln, dx, dy = ANCHORS[m]
        ax, ay = xy(la, ln)
        cx, cy = ax + dx, ay + dy
        x = by_m.get(m)
        v = x['verdict'] if x else 'none'
        name = month_name(B, m, lang)
        tip = f'{name}: {B.T(x["region"], lang)} · {lb("v_" + v, lang)}' if x else name
        lead = f'<line class="rt-lead" x1="{ax:.1f}" y1="{ay:.1f}" x2="{cx:.1f}" y2="{cy:.1f}"/>' if (dx or dy) else ''
        out.append(f'<a href="#{anchor_id(B, m)}">{lead}<circle class="rt-pt" cx="{ax:.1f}" cy="{ay:.1f}" r="5"/>'
                   f'<circle class="rt-badge {v}" cx="{cx:.1f}" cy="{cy:.1f}" r="25"><title>{esc(tip)}</title></circle>'
                   f'<text class="rt-bt" x="{cx:.1f}" y="{cy + 6:.1f}" text-anchor="middle">{esc(name[:3])}</text></a>')
    out.append('</svg>')
    return ''.join(out)


def card(B, x, lang, rel):
    esc, T = B.esc, B.T
    m = x['m']
    name = month_name(B, m, lang)
    c = x['climate']
    qld = x['state'] == 'QLD'

    def stat(cm, label):
        return (f'<div class="rt-clim"><p class="rt-ch">{esc(label)}</p><ul>'
                f'<li><b>{fmt(cm["max"], lang)}°</b><span>{esc(lb("max", lang))}</span></li>'
                f'<li><b>{fmt(cm["min"], lang)}°</b><span>{esc(lb("min", lang))}</span></li>'
                f'<li><b>{fmt(cm["rain"], lang)}</b><span>mm {esc(lb("rain", lang))}</span></li></ul></div>')
    clim = stat(c, lb('climate', lang).format(m=name))
    if c.get('best_month'):
        bm = c['best_month']
        clim += stat(bm, lb('climate_b', lang).format(m=month_name(B, bm['m'], lang)))
    clim += f'<p class="rt-bom"><a href="{esc(c["url"])}" rel="noopener nofollow" target="_blank">{esc(lb("bom", lang).format(s=c["station"]))} ↗</a></p>'
    stops = ''
    for s in x['stops']:
        link = stop_link(B, s, lang, rel)
        osm = f'https://www.openstreetmap.org/?mlat={s["lat"]}&amp;mlon={s["lng"]}#map=12/{s["lat"]}/{s["lng"]}'
        more = (f' <a class="rt-site" href="{link}">{esc(lb("on_site", lang))} →</a>' if link
                else f' <a class="rt-osm" href="{osm}" rel="noopener nofollow" target="_blank">{esc(lb("osm", lang))} ↗</a>')
        stops += f'<li><b>{esc(s["name"])}</b> {esc(T(s["note"], lang))}{more}</li>'
    src = ''.join(f'<li><a href="{esc(s["u"])}" rel="noopener nofollow" target="_blank">{esc(s["t"])}</a></li>' for s in x['sources'])
    near = f'<span class="rt-near">{esc(lb("near", lang))}</span>' if qld else ''
    return (f'<article class="rt-card v-{x["verdict"]}{" qld" if qld else ""}" id="{anchor_id(B, m)}">'
            f'<header class="rt-head"><p class="rt-m"><b>{m:02d}</b>{esc(name)}</p>'
            f'<div><h3>{esc(T(x["region"], lang))} <small>{esc(x["state"])}</small></h3><p class="rt-route">{esc(T(x["route"], lang))}</p></div>'
            f'<p class="rt-v"><span class="rt-chip {x["verdict"]}">{esc(lb("v_" + x["verdict"], lang))}</span>{near}</p></header>'
            f'<div class="rt-body"><div class="rt-main"><p class="rt-best"><b>{esc(lb("best", lang))}:</b> {esc(T(x["best"], lang))}</p>'
            f'<p>{esc(T(x["why"], lang))}</p>'
            f'<h4>{esc(lb("stops", lang))}</h4><ul class="rt-stops">{stops}</ul>'
            f'<h4>{esc(lb("from_bne", lang))}</h4><p>{esc(T(x["from_bne"], lang))}</p></div>'
            f'<aside class="rt-side">{clim}</aside></div>'
            f'<details class="sources rt-src"><summary>{esc(lb("sources", lang).format(m=name))} <small>{len(x["sources"])}</small></summary><ul>{src}</ul></details>'
            '</article>')


def roadtrip_page(lang):
    B = _b()
    esc, T = B.esc, B.T
    path = B.ROUTES[KEY][lang]
    rel = B.rel_prefix(path)
    title, desc = B.page_title(KEY, lang), T(B.UI['section_lede'][KEY], lang)
    ms = months()
    counts = {v: sum(x['verdict'] == v for x in ms) for v in VERDICTS}
    stats = '<p class="stats">' + ''.join(f'<span><b>{counts[v]}</b> {esc(lb("n_" + v, lang))}</span>' for v in VERDICTS if counts[v]) + '</p>'
    rows = ''.join(f'<tr class="{"qld" if x["state"] == "QLD" else ""}"><td><a href="#{anchor_id(B, x["m"])}"><b>{esc(month_name(B, x["m"], lang))}</b></a></td>'
                   f'<td>{esc(T(x["region"], lang))} <small>{esc(x["state"])}</small></td>'
                   f'<td><span class="rt-chip {x["verdict"]}">{esc(lb("v_" + x["verdict"], lang))}</span></td>'
                   f'<td>{esc(T(x["best"], lang))}</td></tr>' for x in ms)
    legend = ''.join(f'<li><i class="{v}"></i>{esc(lb("v_" + v, lang))}</li>' for v in VERDICTS if counts[v])
    glance = (f'<section class="wrap block" id="map"><h2 class="line-h">{esc(lb("glance", lang))}</h2><div class="rt-glance">'
              f'<figure class="rt-fig">{map_svg(B, lang)}<ul class="nx-legend rt-legend">{legend}</ul>'
              f'<figcaption>{esc(lb("map_cap", lang))} <a href="{esc(AU["source"]["u"])}" rel="noopener nofollow" target="_blank">{esc(lb("map_src", lang))}</a></figcaption></figure>'
              f'<div class="tbl-wrap"><table class="geo rt-t"><thead><tr><th>{esc(lb("month", lang))}</th><th>{esc(lb("region", lang))}</th>'
              f'<th>{esc(lb("verdict", lang))}</th><th>{esc(lb("best", lang))}</th></tr></thead><tbody>{rows}</tbody></table></div></div></section>')
    cards = ''.join(card(B, x, lang, rel) for x in ms)
    sources = [s for x in ms for s in x['sources']] + [AU['source']]
    body = (B.page_head(lang, path, KEY, esc(B.nav_label(KEY, lang)), esc(desc), stats)
            + f'<section class="wrap article">{B.paras(RT.get("intro"), lang)}</section>'
            + glance
            + f'<section class="wrap block rt-cards">{cards}</section>'
            + f'<section class="wrap article">{B.sources_block(sources, lang)}{B.checked_line(RT.get("checked", B.TODAY), lang)}</section>')
    ld = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': title, 'url': B.BASE + path, 'numberOfItems': len(ms),
          'itemListElement': [{'@type': 'ListItem', 'position': x['m'], 'url': f"{B.BASE}{path}#{anchor_id(B, x['m'])}",
                               'item': {'@type': 'TouristTrip', 'name': f"{month_name(B, x['m'], lang)}: {T(x['region'], lang)}",
                                        'description': T(x['why'], lang),
                                        'itinerary': {'@type': 'ItemList', 'itemListElement': [
                                            {'@type': 'ListItem', 'position': i + 1, 'item': {'@type': 'TouristAttraction', 'name': s['name'],
                                             'geo': {'@type': 'GeoCoordinates', 'latitude': s['lat'], 'longitude': s['lng']}}}
                                            for i, s in enumerate(x['stops'])]}}} for x in ms]}
    B.page(lang, path, KEY, title, desc, body, ld)


def roadtrip_llms():
    """Lines for llms.txt."""
    B = _b()
    out = [f"\n## {B.nav_label(KEY, 'en')} ({B.BASE}{B.ROUTES[KEY]['en']})\n"]
    for x in months():
        out.append(f"- {month_name(B, x['m'], 'en')}: {B.T(x['region'], 'en')} ({x['state']}), {lb('v_' + x['verdict'], 'en').lower()}; "
                   f"best {B.T(x['best'], 'en')}. Stops: {', '.join(s['name'] for s in x['stops'])}.")
    return out


def check_roadtrip(data=None, B=None):
    """Problems in roadtrip.json (or in the data given), for build.py's warnings and tools/check_data.py."""
    data = RT if data is None else data
    out = []
    bil = lambda v: isinstance(v, dict) and all(v.get(lg) for lg in ('en', 'pt'))  # noqa: E731
    if not bil(data.get('intro')):
        out.append('roadtrip: intro missing a language')
    ms = data.get('months', [])
    if sorted(x.get('m') for x in ms) != list(range(1, 13)):
        out.append('roadtrip: months must be 1 to 12, once each')
    for x in ms:
        k = f"roadtrip {x.get('m', '?')}"
        for f in ('region', 'route', 'best', 'why', 'from_bne'):
            if not bil(x.get(f)):
                out.append(f'{k}: {f} missing a language')
        if x.get('verdict') not in VERDICTS:
            out.append(f'{k}: verdict must be yes, partly or no')
        if x.get('state') not in STATES:
            out.append(f'{k}: unknown state {x.get("state")}')
        c = x.get('climate') or {}
        if not c.get('station') or not str(c.get('url', '')).startswith('http') or not all(isinstance(c.get(f), (int, float)) for f in ('max', 'min', 'rain')):
            out.append(f'{k}: climate needs station, url, max, min and rain')
        bm = c.get('best_month')
        if bm and (bm.get('m') not in range(1, 13) or not all(isinstance(bm.get(f), (int, float)) for f in ('max', 'min', 'rain'))):
            out.append(f'{k}: bad best_month')
        stops = x.get('stops') or []
        if len(stops) < (6 if x.get('state') == 'QLD' else 3):
            out.append(f'{k}: too few stops')
        for s in stops:
            if not s.get('name') or not bil(s.get('note')):
                out.append(f'{k}: stop without name or note')
            if not (isinstance(s.get('lat'), (int, float)) and isinstance(s.get('lng'), (int, float)) and -44.5 < s['lat'] < -10 and 112 < s['lng'] < 154.5):
                out.append(f'{k}: stop {s.get("name")} has no coordinates in Australia')
            if s.get('page') and B is not None:
                kind, _, slug = s['page'].partition(':')
                ok = (kind == 'place' and slug in B.PLACE_BY_SLUG) or (kind == 'beyond' and any(n['slug'] == slug for n in B.NBS))
                if not ok:
                    out.append(f'{k}: stop {s.get("name")} links to a missing page {s["page"]}')
        src = x.get('sources') or []
        if len(src) < 2 or any(not s.get('t') or not str(s.get('u', '')).startswith('http') for s in src):
            out.append(f'{k}: needs at least two sources with title and URL')
    return out
