"""Brisbanised · the Music artists page: solo artists, musical groups and bands of Greater Brisbane, in one table.

Data: tools/data/music.json  {"intro": {en, pt}, "rows": [...], "sources": [{"t", "u"}], "checked": "YYYY-MM-DD"}
Each row:
    slug, name, type ("solo" | "group" | "band"), formed (year the act started: a group's formation, a solo artist's
    first documented performance or release), ended (int or null = still active; a solo artist's last year on stage or death),
    unclear (optional: year of the last news, when nobody has said whether the act still plays),
    g (genre keys, see GENRES), style {en, pt} (genre as shown), kind {en, pt} (band, duo, orchestra, singer...),
    area (suburb or "Brisbane"), fact {en, pt} (one sentence; a solo artist who is on the People page may leave it out
    and shows the role written there), person (slug on the People page, solo artists only),
    members (slugs on the People page, for groups), notable {"t": title, "y": year, "k": "song"|"album"|"ep"},
    wiki (Wikipedia URL), website (optional), src (indices into "sources", at least two per row)

build.py calls music_page(lang) once per language. The helpers (page, filter_bar, chips...) are build.py's own:
this module borrows them from the running build module, so it never loads the data twice.
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = 'music'
TYPES = ('solo', 'group', 'band')

# Genre keys used by the filter chips, in display order.
GENRES = {
    'rock':       {'en': 'Rock', 'pt': 'Rock'},
    'indie':      {'en': 'Indie', 'pt': 'Indie'},
    'punk':       {'en': 'Punk', 'pt': 'Punk'},
    'pop':        {'en': 'Pop', 'pt': 'Pop'},
    'metal':      {'en': 'Metal and hardcore', 'pt': 'Metal e hardcore'},
    'electronic': {'en': 'Electronic and dance', 'pt': 'Eletrônica e dance'},
    'hiphop':     {'en': 'Hip hop and R&B', 'pt': 'Hip-hop e R&B'},
    'soul':       {'en': 'Soul, blues and funk', 'pt': 'Soul, blues e funk'},
    'folk':       {'en': 'Folk and country', 'pt': 'Folk e country'},
    'jazz':       {'en': 'Jazz', 'pt': 'Jazz'},
    'classical':  {'en': 'Classical, opera and choral', 'pt': 'Clássica, ópera e coral'},
}

# Labels used only by this page (kept here so ui.json needs only the nav/title/lede entries).
LBL = {
    'artists_n':  {'en': 'artists', 'pt': 'artistas'},
    'solo_n':     {'en': 'solo artists', 'pt': 'artistas solo'},
    'groups_n':   {'en': 'groups and bands', 'pt': 'grupos e bandas'},
    'active_n':   {'en': 'still active', 'pt': 'ainda na ativa'},
    'all_h':      {'en': 'Every artist', 'pt': 'Todos os artistas'},
    'type':       {'en': 'Solo, group or band', 'pt': 'Solo, grupo ou banda'},
    'solo':       {'en': 'Solo artists', 'pt': 'Artistas solo'},
    'group':      {'en': 'Musical groups', 'pt': 'Grupos musicais'},
    'band':       {'en': 'Bands', 'pt': 'Bandas'},
    'genre':      {'en': 'Genre', 'pt': 'Gênero'},
    'era':        {'en': 'Started in', 'pt': 'Começou nos'},
    'status':     {'en': 'Status', 'pt': 'Situação'},
    'active':     {'en': 'Active', 'pt': 'Na ativa'},
    'unclear':    {'en': 'No recent news', 'pt': 'Sem notícias recentes'},
    'ended':      {'en': 'No longer active', 'pt': 'Não está mais na ativa'},
    'last_news':  {'en': 'last news', 'pt': 'última notícia'},
    'years':      {'en': 'Years', 'pt': 'Anos'},
    'from':       {'en': 'From', 'pt': 'De onde'},
    'notable':    {'en': 'Notable record', 'pt': 'Disco ou música marcante'},
    'links':      {'en': 'Links', 'pt': 'Links'},
    'site':       {'en': 'Website', 'pt': 'Site'},
    'members':    {'en': 'On the People page', 'pt': 'Na página Pessoas'},
    'pre1960':    {'en': 'Before 1960', 'pt': 'Antes de 1960'},
    'decade':     {'en': '{d}s', 'pt': 'Anos {d}'},
    'now':        {'en': 'now', 'pt': 'hoje'},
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


def load_music():
    p = os.path.join(HERE, 'data', 'music.json')
    if not os.path.exists(p):
        return {'rows': [], 'sources': []}
    with open(p, encoding='utf-8') as f:
        return json.load(f)


MUSIC = load_music()


def people_by_slug():
    """The People page's entries (read straight from the files, so check_music works without build.py)."""
    out = {}
    for f in sorted(glob.glob(os.path.join(HERE, 'data', 'people', '*.json'))):
        with open(f, encoding='utf-8') as fh:
            for p in json.load(fh).get('people', []):
                out[p['slug']] = p
    return out


def lb(key, lang):
    return LBL[key].get(lang) or LBL[key]['en']


def sort_name(name):
    return name[4:] if name.lower().startswith('the ') else name


def era_of(year):
    return 'pre1960' if year < 1960 else f'{year // 10 * 10}s'


def era_label(era, lang):
    return lb('pre1960', lang) if era == 'pre1960' else lb('decade', lang).format(d=era[:-1])


def notable_html(n, esc):
    if not n:
        return '–'
    t = esc(n['t'])
    t = f'“{t}”' if n.get('k') == 'song' else f'<i>{t}</i>'
    return t + (f' <small>{n["y"]}</small>' if n.get('y') else '')


def status_of(x):
    return 'ended' if x.get('ended') else ('unclear' if x.get('unclear') else 'active')


def years_text(x, lang):
    if x.get('ended'):
        return f"{x['formed']}–{x['ended']}"
    if x.get('unclear'):
        return f"{x['formed']}–?"
    return f"{x['formed']}–{lb('now', lang)}"


def music_rows():
    return sorted(MUSIC['rows'], key=lambda x: (x['formed'], sort_name(x['name']).lower()))


def fact_of(x, people, lang, T):
    """The row's own sentence, or the role written on the People page."""
    if x.get('fact'):
        return T(x['fact'], lang)
    p = people.get(x.get('person'))
    return T(p['role'], lang) if p else ''


def music_page(lang):
    """Solo artists, musical groups and bands: one filterable, sortable table (kind, genre, decade, active or not)."""
    B = _b()
    esc, T = B.esc, B.T
    key = KEY
    path = B.ROUTES[key][lang]
    rel = B.rel_prefix(path)
    ppl_path = B.ROUTES['people'][lang]
    title, desc = B.page_title(key, lang), T(B.UI['section_lede'][key], lang)
    rows_all, src = music_rows(), MUSIC.get('sources', [])
    people = {p['slug']: p for p in B.PEOPLE}

    rows = ''
    for x in rows_all:
        era = era_of(x['formed'])
        status = status_of(x)
        last = f'<small>{esc(lb("last_news", lang))}: {x["unclear"]}</small>' if status == 'unclear' else ''
        links = []
        if x.get('wiki'):
            links.append(f'<a href="{esc(x["wiki"])}" rel="noopener nofollow" target="_blank">Wikipedia ↗</a>')
        if x.get('website'):
            links.append(f'<a href="{esc(x["website"])}" rel="noopener nofollow" target="_blank">{esc(lb("site", lang))} ↗</a>')
        nums = ' '.join(f'<a href="{esc(src[i]["u"])}" rel="noopener nofollow" target="_blank" title="{esc(src[i]["t"])}">[{i + 1}]</a>'
                        for i in x.get('src', []) if i < len(src))
        style, kind = T(x.get('style'), lang), T(x.get('kind'), lang)
        if T(x.get('kind'), 'en') == 'Band' or kind.lower() == style.lower():
            kind = ''  # most rows are plain bands: show the kind only when it says something
        n = x.get('notable') or {}
        name = f'<b>{esc(x["name"])}</b>'
        if x.get('person') in people:
            name = f'<a href="{rel}{ppl_path}#{esc(x["person"])}">{name}</a>'
        members = [people[s] for s in x.get('members', []) if s in people]
        mem = (f'<small class="members">{esc(lb("members", lang))}: '
               + ', '.join(f'<a href="{rel}{ppl_path}#{esc(p["slug"])}">{esc(p["name"])}</a>' for p in members) + '</small>') if members else ''
        rows += (f'<tr class="card" id="{esc(x["slug"])}" data-type="{x["type"]}" data-genre="{esc(" ".join(x.get("g", [])))}" data-era="{era}" data-status="{status}"'
                 f' data-name="{esc((x["name"] + " " + x.get("area", "") + " " + style + " " + n.get("t", "") + " " + " ".join(p["name"] for p in members)).lower())}">'
                 f'<td data-v="{esc(sort_name(x["name"]))}">{name}<small>{esc(fact_of(x, people, lang, T))}</small>{mem}</td>'
                 f'<td data-v="{esc(style)}">{esc(style)}{f"<small>{esc(kind)}</small>" if kind else ""}</td>'
                 f'<td data-v="{x["formed"]}">{esc(years_text(x, lang))}{last}</td>'
                 f'<td data-v="{esc(x.get("area", ""))}">{B.suburb_link(x.get("area", ""), lang, rel) if x.get("area") else "–"}</td>'
                 f'<td data-v="{esc(n.get("t", ""))}">{notable_html(n, esc)}</td>'
                 f'<td>{" ".join(links)} <small class="src-n">{nums}</small></td></tr>')

    groups = [B.chips(lang, 'type', [(t, lb(t, lang)) for t in TYPES if any(x['type'] == t for x in rows_all)], lb('type', lang))]
    gk = [g for g in GENRES if sum(g in x.get('g', []) for x in rows_all) >= 2]
    if gk:
        groups.append(B.chips(lang, 'genre', [(g, T(GENRES[g], lang)) for g in gk], lb('genre', lang)))
    eras = sorted({era_of(x['formed']) for x in rows_all}, key=lambda e: '0' if e == 'pre1960' else e)
    if len(eras) > 1:
        groups.append(B.chips(lang, 'era', [(e, era_label(e, lang)) for e in eras], lb('era', lang)))
    sts = [v for v in ('active', 'unclear', 'ended') if any(status_of(x) == v for x in rows_all)]
    groups.append(B.chips(lang, 'status', [(v, lb(v, lang)) for v in sts], lb('status', lang)))

    heads = [B.L('mayor_name', lang), lb('genre', lang), lb('years', lang), lb('from', lang), lb('notable', lang)]
    th = B.sort_heads(heads, {2}) + f'<th>{esc(lb("links", lang))}</th>'
    n_solo = sum(1 for x in rows_all if x['type'] == 'solo')
    n_active = sum(1 for x in rows_all if status_of(x) == 'active')
    stats = (f'<p class="stats"><span><b>{n_solo}</b> {esc(lb("solo_n", lang))}</span>'
             f'<span><b>{len(rows_all) - n_solo}</b> {esc(lb("groups_n", lang))}</span>'
             f'<span><b>{n_active}</b> {esc(lb("active_n", lang))}</span>'
             f'<a href="{rel}{ppl_path}">{esc(B.nav_label("people", lang))} →</a></p>')
    body = (B.page_head(lang, path, key, esc(B.nav_label(key, lang)), esc(desc), stats)
            + f'<section class="wrap article">{B.paras(MUSIC.get("intro"), lang)}</section>'
            + '<div data-fscope>'
            + f'<div class="wrap sec-h" id="all"><h2>{esc(lb("all_h", lang))}</h2>'
            f'<p class="count"><b data-count>{len(rows_all)}</b> {esc(lb("artists_n", lang))} · {esc(B.L("sort_hint", lang))}</p></div>'
            + B.filter_bar(lang, groups)
            + f'<section class="wrap tbl-wrap"><table class="geo edu-t dog-t music-t sortable"><thead><tr>{th}</tr></thead><tbody data-cards>{rows}</tbody></table></section>'
            f'<p class="wrap empty" data-empty hidden>{esc(B.L("no_results", lang))}</p></div>'
            + f'<section class="wrap article">{B.sources_block(src, lang)}{B.checked_line(MUSIC.get("checked", B.TODAY), lang)}</section>')

    def ld_item(x):
        same = [u for u in (x.get('wiki'), x.get('website')) if u]
        if x['type'] == 'solo':
            it = {'@type': 'Person', 'name': x['name'], 'jobTitle': 'Musician', 'genre': T(x.get('style'), 'en')}
        else:
            it = {'@type': 'MusicGroup', 'name': x['name'], 'foundingDate': str(x['formed']), 'genre': T(x.get('style'), 'en'),
                  'foundingLocation': {'@type': 'Place', 'name': f"{x.get('area') or 'Brisbane'}, Queensland, Australia"}}
            if x.get('ended'):
                it['dissolutionDate'] = str(x['ended'])
        if same:
            it['sameAs'] = same
        return it
    ld = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': title, 'url': B.BASE + B.served(path), 'numberOfItems': len(rows_all),
          'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'item': ld_item(x)} for i, x in enumerate(rows_all)]}
    B.page(lang, path, key, title, desc, body, ld)


# ---------------------------------------------------------------- hooks ----
# Small helpers build.py can call from index_entries(), llms() and main(); see tools/music_hooks.md.

def music_index(lang, add):
    """Feed the search box: add(group, name, kind, path, extra). Solo artists already on the People page are left to it."""
    B = _b()
    for x in MUSIC['rows']:
        if x.get('person'):
            continue
        add('music', x['name'], B.nav_label(KEY, lang), f"{B.ROUTES[KEY][lang]}#{x['slug']}", B.T(x.get('style'), lang))


def music_llms():
    """Lines for llms.txt."""
    B = _b()
    people = {p['slug']: p for p in B.PEOPLE}
    out = [f"\n## {B.nav_label(KEY, 'en')} ({B.BASE}{B.ROUTES[KEY]['en']})\n"]
    out += [f"- {x['name']} ({lb(x['type'], 'en').lower().rstrip('s')}, {B.T(x.get('style'), 'en')}, {years_text(x, 'en')}): {fact_of(x, people, 'en', B.T)}"
            for x in music_rows()]
    return out


def check_music(data=None):
    """Problems in music.json (or in the data given), for build.py's warnings and tools/check_data.py."""
    data = MUSIC if data is None else data
    people = people_by_slug()
    out, seen = [], set()
    n_src = len(data.get('sources', []))
    if not all((data.get('intro') or {}).get(lg) for lg in ('en', 'pt')):
        out.append('music: intro missing a language')
    for x in data.get('rows', []):
        s = x.get('slug')
        if not s or s in seen:
            out.append(f'music: missing or duplicate slug {s} ({x.get("name")})')
        seen.add(s)
        if x.get('type') not in TYPES:
            out.append(f'music/{s}: type must be solo, group or band')
        keys = ('style', 'kind') if x.get('person') else ('fact', 'style', 'kind')
        for k in keys:
            if not all((x.get(k) or {}).get(lg) for lg in ('en', 'pt')):
                out.append(f'music/{s}: {k} missing a language')
        if x.get('person') and x['person'] not in people:
            out.append(f'music/{s}: person {x["person"]} is not on the People page')
        if x.get('person') and x.get('type') != 'solo':
            out.append(f'music/{s}: only solo artists link to a person')
        for m in x.get('members', []):
            if m not in people:
                out.append(f'music/{s}: member {m} is not on the People page')
        if not isinstance(x.get('formed'), int):
            out.append(f'music/{s}: formed is not a year')
        if x.get('ended') and x.get('unclear'):
            out.append(f'music/{s}: has both ended and unclear')
        if len(set(x.get('src') or [])) < 2:
            out.append(f'music/{s}: fewer than 2 sources')
        if any(i >= n_src for i in x.get('src') or []):
            out.append(f'music/{s}: source index out of range')
        if not set(x.get('g') or []) <= set(GENRES):
            out.append(f'music/{s}: unknown genre key {x.get("g")}')
    return out
