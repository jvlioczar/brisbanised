"""Brisbanised · Brisbane in numbers: a one-page infographic (names, founding and age, population, Greater Brisbane and
its surroundings, suburbs, and a wall of other numbers).

Data: tools/data/numbers.json, plus what the site already holds and checks elsewhere:
    geography.json (suburbs and localities of the five main councils), neighbours.json (councils around Greater Brisbane,
    with 2025 populations, distances and map points), facts.json (tiles and names link to a fact and borrow its sources),
    timeline.json (milestones link to the History page).
Greater Brisbane here is the ABS Greater Capital City Statistical Area: the five main councils, Somerset, Scenic Rim and
part of Lockyer Valley ("also_in" / "part" in numbers.json); the other neighbours are the surroundings.

build.py calls numbers_page(lang) once per language; the helpers are build.py's own (see music_page._b).
"""
import json
import math
import os
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = 'numbers'
NUM = json.load(open(os.path.join(HERE, 'data', 'numbers.json'), encoding='utf-8'))

LB = {
    'j_names': {'en': 'Names', 'pt': 'Nomes'},
    'j_age': {'en': 'Founding and age', 'pt': 'Fundação e idade'},
    'j_people': {'en': 'Population', 'pt': 'População'},
    'j_map': {'en': 'Greater Brisbane and around', 'pt': 'Grande Brisbane e arredores'},
    'j_suburbs': {'en': 'Suburbs', 'pt': 'Bairros'},
    'j_more': {'en': 'Other numbers', 'pt': 'Outros números'},
    'h_people': {'en': 'People in Greater Brisbane', 'pt': 'Pessoas na Grande Brisbane'},
    'h_councils': {'en': 'councils make up Greater Brisbane', 'pt': 'prefeituras formam a Grande Brisbane'},
    'h_suburbs': {'en': 'suburbs and localities', 'pt': 'bairros e localidades'},
    'years_old': {'en': 'years old', 'pt': 'anos de idade'},
    'founded': {'en': 'Founded in May 1825, when the settlement moved from Redcliffe to the river.', 'pt': 'Fundada em maio de 1825, quando o povoado saiu de Redcliffe e foi para a beira do rio.'},
    'since_1925': {'en': '{n} years as one council (since 1 October 1925)', 'pt': '{n} anos como uma só prefeitura (desde 1º de outubro de 1925)'},
    'to_2032': {'en': '{n} years to the 2032 Games', 'pt': '{n} anos até os Jogos de 2032'},
    'to_2032_1': {'en': 'One year to the 2032 Games', 'pt': 'Um ano até os Jogos de 2032'},
    'on': {'en': 'on', 'pt': 'em'},
    'growth': {'en': '+{n} people in a year ({p}%)', 'pt': '+{n} pessoas em um ano ({p}%)'},
    'pop_note': {'en': 'Estimated resident population of Greater Brisbane on {d}, as counted by the Australian Bureau of Statistics. The five councils hold {five}; the rest of the count comes from Somerset, Scenic Rim and Lockyer Valley, which the Bureau\'s boundary takes in, in whole or in part.',
                 'pt': 'População residente estimada da Grande Brisbane em {d}, na conta do Australian Bureau of Statistics. As cinco prefeituras somam {five}; o restante vem de Somerset, Scenic Rim e Lockyer Valley, que o limite do Bureau inclui, no todo ou em parte.'},
    'of_total': {'en': 'of Greater Brisbane', 'pt': 'da Grande Brisbane'},
    'map_h': {'en': 'Who lives where', 'pt': 'Quem mora onde'},
    'map_note': {'en': 'Schematic: each circle sits on a council\'s main centre, and its area follows the council\'s population in June 2025. The rings mark 50 and 100 km from the CBD.',
                 'pt': 'Esquema: cada círculo fica no centro principal de uma prefeitura, e a área dele segue a população em junho de 2025. Os anéis marcam 50 e 100 km do centro.'},
    'lg_core': {'en': 'Greater Brisbane', 'pt': 'Grande Brisbane'},
    'lg_part': {'en': 'Counted in the ABS figure', 'pt': 'Entra na conta do ABS'},
    'lg_out': {'en': 'Surroundings', 'pt': 'Arredores'},
    'in_gb': {'en': 'Inside Greater Brisbane', 'pt': 'Dentro da Grande Brisbane'},
    'around': {'en': 'Around Greater Brisbane', 'pt': 'Em volta da Grande Brisbane'},
    'gb_note': {'en': 'Greater Brisbane is five councils, each with its own mayor. The Australian Bureau of Statistics draws its line a little wider: its population count also takes in Somerset, Scenic Rim and Lockyer Valley, in whole or in part.',
                'pt': 'A Grande Brisbane são cinco prefeituras, cada uma com seu prefeito. O Australian Bureau of Statistics traça a linha um pouco mais larga: a contagem de população dele também inclui Somerset, Scenic Rim e Lockyer Valley, no todo ou em parte.'},
    'part_s': {'en': 'part', 'pt': 'parte'},
    'from_cbd': {'en': 'from the CBD', 'pt': 'do centro'},
    'sub_note': {'en': 'In the five councils. Everyone calls them suburbs; officially some are towns, rural localities or islands.',
                 'pt': 'Nas cinco prefeituras. Todo mundo chama de suburbs; oficialmente, alguns são centros urbanos, localidades rurais ou ilhas.'},
    'by_council': {'en': 'By council', 'pt': 'Por prefeitura'},
    'by_kind': {'en': 'By kind', 'pt': 'Por tipo'},
    'all_suburbs': {'en': 'See all suburbs', 'pt': 'Ver todos os bairros'},
    'more': {'en': 'More', 'pt': 'Mais'},
    'history': {'en': 'The whole story', 'pt': 'A história completa'},
    'million': {'en': 'million', 'pt': 'milhões'},
    'c_people': {'en': 'People', 'pt': 'Pessoas'},
    'c_city': {'en': 'City', 'pt': 'Cidade'},
    'c_history': {'en': 'History', 'pt': 'História'},
    'c_weather': {'en': 'Weather and time', 'pt': 'Clima e hora'},
    'c_nature': {'en': 'Nature', 'pt': 'Natureza'},
    'c_sport': {'en': 'Sport', 'pt': 'Esporte'},
    'c_money': {'en': 'Money and homes', 'pt': 'Dinheiro e moradia'},
    'c_study': {'en': 'Study', 'pt': 'Estudo'},
}


def _b():
    m = sys.modules.get('__main__')
    if m is not None and hasattr(m, 'filter_bar') and hasattr(m, 'ROUTES'):
        return m
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import build
    return build


def lb(k, lang):
    return LB[k][lang]


def dec(x, lang, nd=1):
    s = f'{x:,.{nd}f}'
    return s.replace(',', '§').replace('.', ',').replace('§', '.') if lang == 'pt' else s


def years_since(y, m, d, today):
    return today.year - y - ((today.month, today.day) < (m, d))


def facts_by_id(B):
    return {it['id']: it for g in B.FACTS['groups'] for it in g['items']}


def fact_link(B, lang, path, fid):
    return f"{B.rel_prefix(path)}{B.ROUTES['facts'][lang]}#{fid}"


def project(lat, lng):
    """km east and south of the CBD."""
    c = NUM['councils'][0]
    return ((lng - c['lng']) * 111.32 * math.cos(math.radians(c['lat'])), (c['lat'] - lat) * 110.57)


def map_svg(B, lang, rel):
    esc = B.esc
    nb = {n['name']: n for n in B.NBS}
    pts = []   # (name, lat, lng, pop, cls, label side, link)
    for c in NUM['councils']:
        pts.append((c['name'].replace('City of ', '').replace(' City', ''), c['lat'], c['lng'], c['pop'], 'core', c.get('label', 'r'), None, c['name']))
    for n in B.NBS:
        cls = 'part' if n['name'] in NUM['also_in'] else 'out'
        pts.append((n['name'], n['lat'], n['lng'], int(n['population']), cls, NUM['labels'].get(n['name'], 'r'),
                    f"{rel}{B.path_of('beyond', n, lang)}", n['lga']))
    S, K = 3.2, 34 / math.sqrt(NUM['councils'][0]['pop'])      # px per km, radius per sqrt(person)
    xy = [(project(la, ln)) for _, la, ln, *_ in pts]
    xs, ys = [p[0] * S for p in xy], [p[1] * S for p in xy]
    x0, x1, y0, y1 = min(xs + [-100 * S]) - 170, max(xs) + 190, min(ys + [-100 * S]) - 40, max(ys + [100 * S]) + 40
    w, h = x1 - x0, y1 - y0
    out = [f'<svg class="nx-map" viewBox="{x0:.0f} {y0:.0f} {w:.0f} {h:.0f}" role="img" aria-labelledby="nx-map-t"><title id="nx-map-t">{esc(lb("map_h", lang))}</title>']
    for km in (50, 100):
        out.append(f'<circle class="nx-ring" cx="0" cy="0" r="{km * S:.0f}"/><text class="nx-ring-t" x="0" y="{-km * S - 6:.0f}" text-anchor="middle">{km} km</text>')
    order = sorted(range(len(pts)), key=lambda i: -pts[i][3])
    for i in order:
        name, la, ln, pop, cls, side, link, full = pts[i]
        x, y = xs[i], ys[i]
        r = max(4.0, K * math.sqrt(pop))
        tip = f'{full}: {B.fmt_int(pop, lang)}'
        anchor, dx, dy = {'l': ('end', -r - 6, 5), 't': ('middle', 0, -r - 8), 'b': ('middle', 0, r + 18)}.get(side, ('start', r + 6, 5))
        dot = f'<circle class="nx-b {cls}" cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}"><title>{esc(tip)}</title></circle>'
        lab = (f'<text class="nx-l {cls.split()[0]}" x="{x + dx:.1f}" y="{y + dy:.1f}" text-anchor="{anchor}">{esc(name)}'
               '</text>')
        out.append(f'<a href="{link}">{dot}{lab}</a>' if link else dot + lab)
    out.append('</svg>')
    return ''.join(out)


def numbers_page(lang):
    B = _b()
    esc, T, L = B.esc, B.T, B.L
    path = B.ROUTES[KEY][lang]
    rel = B.rel_prefix(path)
    title, desc = B.page_title(KEY, lang), T(B.UI['section_lede'][KEY], lang)
    today = date.fromisoformat(B.TODAY)
    facts = facts_by_id(B)
    P = NUM['population']
    hist = f"{rel}{B.ROUTES['history'][lang]}"
    geo = f"{rel}{B.ROUTES['geography'][lang]}"
    more = esc(lb('more', lang))
    sources = list(NUM['sources'])

    def src_of(fid):
        if fid and fid in facts:
            sources.extend(facts[fid].get('sources', []))

    age = years_since(NUM['founded']['year'], NUM['founded']['month'], 1, today)
    n_councils = len(NUM['councils'])
    locs = B.GEO['localities']
    million = dec(P['greater'] / 1e6, lang, 2)

    hero = (f'<section class="wrap nx-hero">'
            f'<a class="nx-k k1" href="#people"><b>{million}</b><span>{esc(lb("million", lang))}</span><small>{esc(lb("h_people", lang))}</small></a>'
            f'<a class="nx-k k2" href="#age"><b>{age}</b><span>{esc(lb("years_old", lang))}</span><small>1825 → {today.year}</small></a>'
            f'<a class="nx-k k3" href="#suburbs"><b>{len(locs)}</b><span>{esc(lb("h_suburbs", lang))}</span><small>{esc(lb("sub_note", lang).split(".")[0])}</small></a>'
            f'<a class="nx-k k4" href="#map"><b>{n_councils}</b><span>{esc(lb("h_councils", lang))}</span><small>{esc(lb("lg_core", lang))}</small></a>'
            '</section>')

    # names
    cards = ''
    for n in NUM['names']:
        src_of(n.get('fact'))
        link = fact_link(B, lang, path, n['fact']) if n.get('fact') else f"{hist}#{n['history']}"
        also = f'<p class="nx-also">{esc(n["also"])}</p>' if n.get('also') else ''
        cards += (f'<article class="nx-name"><p class="kind">{esc(T(n["kind"], lang))}</p><h3>{esc(n["name"])}</h3>'
                  f'{also}<p>{esc(T(n["text"], lang))}</p>'
                  f'<a class="nx-more" href="{link}">{more} →</a></article>')
    names = f'<section class="wrap block nx-sec" id="names"><h2 class="line-h">{esc(lb("j_names", lang))}</h2><div class="nx-names">{cards}</div></section>'

    # founding and age
    one = years_since(1925, 10, 1, today)
    to32 = 2032 - today.year - ((today.month, today.day) > (7, 23))
    steps = ''.join(f'<li class="{"main" if m.get("main") else ""}{" future" if m.get("future") else ""}"><a href="{hist}#{m["anchor"]}">'
                    f'<b>{m["year"]}</b><span>{esc(T(m["label"], lang))}</span></a></li>' for m in NUM['milestones'])
    counters = [lb('since_1925', lang).format(n=one)]
    if to32 > 0:
        counters.append(lb('to_2032', lang).format(n=to32) if to32 > 1 else lb('to_2032_1', lang))
    agesec = (f'<section class="wrap block nx-sec" id="age"><h2 class="line-h">{esc(lb("j_age", lang))}</h2>'
              f'<div class="nx-age"><p class="nx-big"><b>{age}</b> {esc(lb("years_old", lang))}</p><div><p>{esc(lb("founded", lang))}</p>'
              f'<ul class="nx-counters">{"".join(f"<li>{esc(c)}</li>" for c in counters)}</ul></div></div>'
              f'<ol class="nx-steps">{steps}</ol><p><a class="nx-more" href="{hist}">{esc(lb("history", lang))} →</a></p></section>')

    # population
    five = sum(c['pop'] for c in NUM['councils'])
    top = NUM['councils'][0]['pop']
    bars = ''.join(f'<li><span class="nx-bn">{esc(c["name"])}</span><span class="nx-bar"><i style="width:{100 * c["pop"] / top:.1f}%"></i></span>'
                   f'<span class="nx-bv"><b>{B.fmt_int(c["pop"], lang)}</b> <small>{dec(100 * c["pop"] / P["greater"], lang)}%</small></span></li>' for c in NUM['councils'])
    people = (f'<section class="wrap block nx-sec" id="people"><h2 class="line-h">{esc(lb("j_people", lang))}</h2>'
              f'<div class="nx-pop"><p class="nx-big"><b>{B.fmt_int(P["greater"], lang)}</b></p>'
              f'<p class="nx-grow">{esc(lb("growth", lang).format(n=B.fmt_int(P["greater_growth"], lang), p=dec(P["greater_growth_pct"], lang)))}</p></div>'
              f'<ul class="nx-bars">{bars}</ul>'
              f'<p class="note small">{esc(lb("pop_note", lang).format(d=T(P["date"], lang), five=B.fmt_int(five, lang)))}</p></section>')

    # Greater Brisbane and around
    inside = [(c['name'], c['pop'], None, None) for c in NUM['councils']]
    around = sorted(B.NBS, key=lambda n: n['distance_km'])

    def row_in(name, pop, n):
        nm = f'<a href="{rel}{B.path_of("beyond", n, lang)}">{esc(name)}</a>' if n else esc(name)
        return f'<li>{nm}<small>{B.fmt_int(pop, lang)}</small></li>'

    def row_out(n):
        extra = f' <em>{esc(lb("lg_part", lang))}</em>' if n['name'] in NUM['also_in'] else ''
        return (f'<li><a href="{rel}{B.path_of("beyond", n, lang)}">{esc(n["name"])}</a>{extra}'
                f'<small>{n["distance_km"]} km {esc(T(n["direction"], lang))} {esc(lb("from_cbd", lang))} · {B.fmt_int(int(n["population"]), lang)}</small></li>')
    legend = (f'<ul class="nx-legend"><li><i class="core"></i>{esc(lb("lg_core", lang))}</li><li><i class="part"></i>{esc(lb("lg_part", lang))}</li>'
              f'<li><i class="out"></i>{esc(lb("lg_out", lang))}</li></ul>')
    mapsec = (f'<section class="wrap block nx-sec" id="map"><h2 class="line-h">{esc(lb("j_map", lang))}</h2>'
              f'<p>{esc(lb("gb_note", lang))}</p>'
              f'<div class="nx-geo"><figure class="nx-fig">{map_svg(B, lang, rel)}{legend}<figcaption>{esc(lb("map_note", lang))}</figcaption></figure>'
              f'<div class="nx-lists"><h3>{esc(lb("in_gb", lang))}</h3><ul class="nx-list">{"".join(row_in(a, b, c) for a, b, c, _ in inside)}</ul>'
              f'<h3>{esc(lb("around", lang))}</h3><ul class="nx-list">{"".join(row_out(n) for n in around)}</ul></div></div></section>')

    # suburbs
    by_lga, by_kind = {}, {}
    for x in locs:
        by_lga[x['lga']] = by_lga.get(x['lga'], 0) + 1
        by_kind[x.get('kind', 'suburb')] = by_kind.get(x.get('kind', 'suburb'), 0) + 1
    gname = {g['key']: T(g['name'], 'en') for g in B.GEO['lgas']}
    seg = ''.join(f'<li class="s{i}" style="flex:{v}"><b>{v}</b><span>{esc(gname.get(k, k))}</span></li>'
                  for i, (k, v) in enumerate(sorted(by_lga.items(), key=lambda kv: -kv[1])))
    kinds = ''.join(f'<li><b>{v}</b> {esc(T(B.UI["kinds"].get(k, {"en": k}), lang))}</li>' for k, v in sorted(by_kind.items(), key=lambda kv: -kv[1]))
    subsec = (f'<section class="wrap block nx-sec" id="suburbs"><h2 class="line-h">{esc(lb("j_suburbs", lang))}</h2>'
              f'<p class="nx-big"><b>{len(locs)}</b> {esc(lb("h_suburbs", lang))}</p><p>{esc(lb("sub_note", lang))}</p>'
              f'<h3 class="kind">{esc(lb("by_council", lang))}</h3><ol class="nx-stack">{seg}</ol>'
              f'<h3 class="kind">{esc(lb("by_kind", lang))}</h3><ul class="nx-kinds">{kinds}</ul>'
              f'<p><a class="nx-more" href="{geo}">{esc(lb("all_suburbs", lang))} →</a></p></section>')

    # other numbers
    fill = {'greater': B.fmt_int(P['greater'], lang), 'queensland': B.fmt_int(P['queensland'], lang)}
    tiles = ''
    for i, t in enumerate(NUM['tiles']):
        src_of(t.get('fact'))
        link = fact_link(B, lang, path, t['fact']) if t.get('fact') else f"{rel}{B.ROUTES[t['page']][lang]}"
        cat = t.get('cat', 'city')
        tiles += (f'<a class="nx-tile" href="{link}"><span class="nx-cat k-{cat}">{esc(lb("c_" + cat, lang))}</span><b>{esc(T(t["n"], lang))}</b>'
                  f'<span class="nx-tt">{esc(T(t["t"], lang).format(**fill))}</span></a>')
    moresec = f'<section class="wrap block nx-sec" id="more"><h2 class="line-h">{esc(lb("j_more", lang))}</h2><div class="nx-tiles">{tiles}</div></section>'

    jump = ''.join(f'<a href="#{i}">{esc(lb(k, lang))}</a>' for i, k in
                   (('names', 'j_names'), ('age', 'j_age'), ('people', 'j_people'), ('map', 'j_map'), ('suburbs', 'j_suburbs'), ('more', 'j_more')))
    body = (B.page_head(lang, path, KEY, esc(B.nav_label(KEY, lang)), esc(desc), f'<nav class="jump">{jump}</nav>')
            + f'<section class="wrap article nx-intro">{B.paras(NUM["intro"], lang)}</section>'
            + hero + names + agesec + people + mapsec + subsec + moresec
            + f'<div class="wrap">{B.sources_block(sources, lang)}{B.checked_line(NUM.get("checked", B.TODAY), lang)}</div>')
    ld = {'@context': 'https://schema.org', '@type': 'WebPage', 'name': title, 'url': B.BASE + path, 'inLanguage': B.HTML_LANG[lang],
          'about': {'@type': 'City', 'name': 'Brisbane', 'alternateName': ['Meanjin', 'Brisvegas'], 'foundingDate': '1825-05'}}
    B.page(lang, path, KEY, title, desc, body, ld)


def numbers_llms():
    B = _b()
    P = NUM['population']
    out = [f"\n## {B.nav_label(KEY, 'en')} ({B.BASE}{B.ROUTES[KEY]['en']})\n",
           f"- Greater Brisbane (ABS): {B.fmt_int(P['greater'], 'en')} people on 30 June 2025; councils: "
           + ', '.join(c['name'] for c in NUM['councils']) + '; the ABS count also takes in ' + ', '.join(NUM['also_in']) + ', in whole or in part',
           f"- Founded May 1825; names: " + '; '.join(f"{n['name']} ({B.T(n['kind'], 'en')})" for n in NUM['names'])]
    out += [f"- {B.T(t['n'], 'en')}: {B.T(t['t'], 'en').format(greater=B.fmt_int(P['greater'], 'en'), queensland=B.fmt_int(P['queensland'], 'en'))}" for t in NUM['tiles']]
    return out


def check_numbers():
    B = _b()
    out = []
    facts = facts_by_id(B)
    years = {t['year'] for t in B.TIMELINE}
    for x in NUM['names'] + NUM['tiles']:
        if x.get('fact') and x['fact'] not in facts:
            out.append(f"numbers: unknown fact {x['fact']}")
        if x.get('page') and x['page'] not in B.ROUTES:
            out.append(f"numbers: unknown page {x['page']}")
    for m in NUM['milestones']:
        if m['year'] not in years:
            out.append(f"numbers: milestone {m['year']} has no History entry")
    names = {n['name'] for n in B.NBS}
    for n in NUM['also_in'] + list(NUM['labels']):
        if n not in names:
            out.append(f'numbers: {n} is not in neighbours.json')
    if sum(c['pop'] for c in NUM['councils']) >= NUM['population']['greater']:
        out.append('numbers: the five councils add up to more than Greater Brisbane')
    return out
