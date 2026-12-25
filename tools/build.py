"""Brisbanised · site generator.

Everything the visitor sees is generated from tools/data. Never edit the HTML by hand
(styles.css and script.js at the root are the only hand-written files).

    python tools/build.py            build the whole site
    python tools/check_site.py       scan the result (links, leftovers)
    python tools/check_data.py FILE  check a data file before building

English pages at the root, Portuguese under pt/. Data (tools/data/):
  ui.json              interface strings, menu, page titles, labels
  places/*.json        places, by section (landmarks, parks, beaches, museums...)
  events.json          recurring events, each with a First Nations perspective
  major_events.json    one-off events (World Expo 88, the 2032 Games...)
  timeline.json        history timeline
  articles/*.json      long articles: history, climate, transport, driving, living, weather, work, taxes, documents, waste, about
  geography.json       the five councils and every locality of Greater Brisbane
  suburbs/*.json       texts for the localities that have one
  neighbours.json      cities and regions around Greater Brisbane (outside it)
  animals.json         wildlife page          plants.json   flora page
  people/*.json        people of Brisbane     mayors.json   every mayor and lord mayor
  heritage.json        Queensland Heritage Register entries    buildings.json   tallest buildings
  education.json       universities, TAFE, colleges and schools
  facts.json           facts and curiosities
  calendar.json        city calendar          kerbside.json  kerbside collection (tools/kerbside.py)
  blog/*.json          blog posts
  sites.json           websites directory (the "news" group feeds the News page)
  home.json            home page numbers, featured places
  images.json, suburb_images.json, media.json   photos with their credits (tools/images.py,
                       tools/suburb_images.py, tools/media.py; free licences only)
"""
import glob
import hashlib
import heapq
import html as H
import json
import math
import os
import re
import time
import unicodedata
from datetime import date, datetime
from functools import lru_cache

from PIL import Image
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from music_page import music_page, music_index, music_llms, check_music  # noqa: E402
from numbers_page import numbers_page, numbers_llms, check_numbers  # noqa: E402
from itineraries_page import itineraries_page, tour_page, itineraries_index, itineraries_llms, itineraries_full, check_itineraries, tours_at, TOURS  # noqa: E402
from roadtrip_page import roadtrip_page, roadtrip_llms, check_roadtrip  # noqa: E402
from skate_page import skate_page, skate_index, skate_llms, skate_map_items, check_skate, page_slugs as skate_page_slugs  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'tools', 'data')
BASE = 'https://brisbanised.com/'
LANGS = ['en', 'pt']
HTML_LANG = {'en': 'en-AU', 'pt': 'pt-BR'}
TODAY = date.today().isoformat()
BIBLIOVERSE = {'@type': 'Organization', 'name': 'BiblioVerse', 'url': 'https://biblioverse.org', 'logo': 'https://biblioverse.org/images/logo.png', 'sameAs': ['https://www.linkedin.com/company/biblioverse.org']}
VERSION = datetime.now().strftime('%Y%m%d%H%M')
CF_TOKEN = '71dd6f5cdcaf46468f3d297d862b754f'  # Cloudflare Web Analytics (cookieless page counts); see the Privacy page


# ================================================================ data ========

def load(name):
    with open(os.path.join(DATA, name), encoding='utf-8') as f:
        return json.load(f)


UI = load('ui.json')
PLACES = [p for f in sorted(glob.glob(os.path.join(DATA, 'places', '*.json'))) for p in json.load(open(f, encoding='utf-8'))]
EVENTS = [e for e in load('events.json') if not e.get('animal_use')]
TIMELINE = load('timeline.json')
ARTICLES = {os.path.splitext(os.path.basename(f))[0]: json.load(open(f, encoding='utf-8')) for f in glob.glob(os.path.join(DATA, 'articles', '*.json'))}
HOME = load('home.json')
SITES = load('sites.json')
IG = load('instagram.json')
AWARDS = load('awards.json') if os.path.exists(os.path.join(DATA, 'awards.json')) else {'groups': []}  # awards in Brisbane (page 'awards')  # Instagram accounts to follow, in groups (page 'follow')
GEO = load('geography.json')
NEIGHBOURS = load('neighbours.json')
ANIMALS = load('animals.json')
PLANTS = load('plants.json')
EDU = load('education.json')
HERITAGE = load('heritage.json')
FACTS = load('facts.json')
KERB = load('kerbside.json')
CAL = load('calendar.json')
BUILDINGS = load('buildings.json')
MAJOR = load('major_events.json')
from skate_page import SKATE as _SK  # noqa: E402
SKATE_ROWS = _SK['rows']
DOGS = load('dogs.json') if os.path.exists(os.path.join(DATA, 'dogs.json')) else {'rows': [], 'sources': []}
MAJOR_LIST = sorted(MAJOR['events'], key=lambda x: x.get('year', 0))
TIMELINES = load('timelines.json') if os.path.exists(os.path.join(DATA, 'timelines.json')) else {'themes': []}  # themed timelines (music, discoveries...)
TL_THEMES = TIMELINES['themes']
for _th in TL_THEMES:
    _th['entries'] = sorted(_th['entries'], key=lambda e: e['year'])


def _slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


ANIMAL_LIST, PLANT_LIST = [], []
BIO = {'wildlife': ANIMALS, 'flora': PLANTS}
for _kind, _data, _lst in (('wildlife', ANIMALS, ANIMAL_LIST), ('flora', PLANTS, PLANT_LIST)):
    for _g in _data['groups']:
        for _a in _g['animals']:
            _a.setdefault('slug', _slug(_a['name']['en']))
            _a['group'] = _g['id']
            _a['_kind'] = _kind
            _lst.append(_a)
BIO_LIST = ANIMAL_LIST + PLANT_LIST

for _g in GEO['lgas']:
    _g['slug'] = _g['key']
LOCS, LOC_BY_NAME = [], {}
for _x in GEO['localities']:
    _x['slug'] = _slug(_x['name'])
    LOCS.append(_x)
    LOC_BY_NAME[_x['name'].lower()] = _x
MAYORS = load('mayors.json')
SOCIAL = load('people_social.json')  # official accounts from Wikidata (tools/social.py)
PEOPLE = []
for _f in sorted(glob.glob(os.path.join(DATA, 'people', '*.json'))):
    PEOPLE += json.load(open(_f, encoding='utf-8')).get('people', [])
SUBTXT = {}
for _f in sorted(glob.glob(os.path.join(DATA, 'suburbs', '*.json'))):
    _d = json.load(open(_f, encoding='utf-8'))
    SUBTXT[_d['slug']] = _d
NBS = []
for _n in NEIGHBOURS['neighbours']:
    _n['slug'] = _slug(_n['name'])
    NBS.append(_n)
# place "suburb" texts that are not official locality names
LOC_ALIAS = {'brisbane city': 'brisbane cbd', 'gardens point': 'brisbane cbd', 'south bank': 'south brisbane', 'ipswich central': 'ipswich'}
POSTS = sorted([json.load(open(f, encoding='utf-8')) for f in glob.glob(os.path.join(DATA, 'blog', '*.json'))], key=lambda p: (p.get('order', 99), p['slug']))
IMAGES = load('images.json')
SUB_IMAGES = load('suburb_images.json')  # tools/suburb_images.py
MEDIA = load('media.json')
IMG_DIMS = {BASE + im['src']: (im['w'], im['h']) for tbl in (IMAGES, MEDIA, SUB_IMAGES) for im in tbl.values()
            if isinstance(im, dict) and im.get('src') and im.get('w')}  # share-image sizes without opening each file

PLACE_BY_SLUG = {p['slug']: p for p in PLACES}
EVENT_BY_SLUG = {e['slug']: e for e in EVENTS}
EVENTS_AT = {}  # venue slug -> the events held there, in calendar order
for _e in EVENTS:
    if _e.get('venue_slug'):
        EVENTS_AT.setdefault(_e['venue_slug'], []).append(_e)
SECTIONS = ['places', 'parks', 'beaches', 'lookouts', 'museums', 'art', 'entertainment', 'dining', 'shopping', 'sport']


def sec_items(s):
    """The places of a section: its own, plus the ones that also belong there ("also": {section: type in that section}),
    shown with the type they have in that section (a rooftop bar is a bar under Entertainment and a rooftop viewpoint under Lookouts)."""
    return [p if p['section'] == s else dict(p, section=s, type=p['also'][s]) for p in PLACES if p['section'] == s or s in (p.get('also') or {})]

ROUTES = {
    'home':      {'en': 'index.html',        'pt': 'pt/index.html'},
    'az':        {'en': 'a-to-z.html',       'pt': 'pt/de-a-a-z.html'},
    'numbers':   {'en': 'brisbane-in-numbers.html', 'pt': 'pt/brisbane-em-numeros.html'},
    'history':   {'en': 'history.html',      'pt': 'pt/historia.html'},
    'geography': {'en': 'suburbs.html',      'pt': 'pt/bairros.html'},
    'climate':   {'en': 'climate.html',      'pt': 'pt/clima.html'},
    'wildlife':  {'en': 'wildlife.html',     'pt': 'pt/fauna.html'},
    'flora':     {'en': 'flora.html',        'pt': 'pt/flora.html'},
    'heritage':  {'en': 'heritage.html',     'pt': 'pt/patrimonio.html'},
    'facts':     {'en': 'facts-and-curiosities.html', 'pt': 'pt/fatos-e-curiosidades.html'},
    'buildings': {'en': 'skyscrapers.html',   'pt': 'pt/arranha-ceus.html'},
    'sites':     {'en': 'websites.html',     'pt': 'pt/sites.html'},
    'follow':    {'en': 'follow-on-instagram.html', 'pt': 'pt/para-seguir-no-instagram.html'},
    'people':    {'en': 'people.html',       'pt': 'pt/pessoas.html'},
    'music':     {'en': 'music-artists.html', 'pt': 'pt/artistas-musicais.html'},
    'awards':    {'en': 'awards.html',        'pt': 'pt/premiacoes.html'},
    'timelines': {'en': 'timelines.html',     'pt': 'pt/linhas-do-tempo.html'},
    'visit':     {'en': 'places.html',       'pt': 'pt/lugares.html'},
    'places':    {'en': 'landmarks.html',    'pt': 'pt/pontos-turisticos.html'},
    'parks':     {'en': 'parks.html',        'pt': 'pt/parques.html'},
    'beaches':   {'en': 'beaches.html',      'pt': 'pt/praias.html'},
    'lookouts':  {'en': 'lookouts.html',     'pt': 'pt/mirantes.html'},
    'museums':   {'en': 'museums.html',      'pt': 'pt/museus.html'},
    'art':       {'en': 'public-art.html',   'pt': 'pt/arte-publica.html'},
    'entertainment': {'en': 'entertainment.html', 'pt': 'pt/entretenimento.html'},
    'dining':    {'en': 'cafes-and-restaurants.html', 'pt': 'pt/cafes-e-restaurantes.html'},
    'education': {'en': 'education.html',    'pt': 'pt/educacao.html'},
    'waste':     {'en': 'bins-and-recycling.html', 'pt': 'pt/lixo-e-reciclagem.html'},
    'shopping':  {'en': 'shopping.html',     'pt': 'pt/compras.html'},
    'sport':     {'en': 'sport.html',        'pt': 'pt/esporte.html'},
    'dogs':      {'en': 'dog-parks-and-beaches.html', 'pt': 'pt/parques-e-praias-para-caes.html'},
    'skate':     {'en': 'skate-parks-and-bmx-tracks.html', 'pt': 'pt/pistas-de-skate-e-bmx.html'},
    'events':    {'en': 'events.html',       'pt': 'pt/eventos.html'},
    'bucket':    {'en': 'bucket-list.html',  'pt': 'pt/bucket-list.html'},
    'itineraries': {'en': 'itineraries.html', 'pt': 'pt/roteiros.html'},
    'roadtrip':  {'en': 'australia-road-trip-calendar.html', 'pt': 'pt/calendario-de-road-trip-pela-australia.html'},
    'map':       {'en': 'map.html',          'pt': 'pt/mapa.html'},
    'live':      {'en': 'living.html',       'pt': 'pt/viver.html'},
    'transport': {'en': 'transport.html',    'pt': 'pt/transporte.html'},
    'driving':   {'en': 'driving.html',      'pt': 'pt/dirigir.html'},
    'weather':   {'en': 'weather.html',      'pt': 'pt/tempo.html'},
    'calendar':  {'en': 'calendar.html',     'pt': 'pt/calendario.html'},
    'work':      {'en': 'work.html',         'pt': 'pt/trabalho.html'},
    'taxes':     {'en': 'taxes.html',        'pt': 'pt/impostos.html'},
    'documents': {'en': 'documents.html',    'pt': 'pt/documentos.html'},
    'news':      {'en': 'news.html',         'pt': 'pt/noticias.html'},
    'blog':      {'en': 'blog.html',         'pt': 'pt/blog.html'},
    'about':     {'en': 'about.html',        'pt': 'pt/sobre.html'},
    'privacy':   {'en': 'privacy.html',      'pt': 'pt/privacidade.html'},
}
# Item pages: kind -> folder per language. ITEMS gives each kind's items, in the order the sitemap lists them.
DIRS = {'place': {'en': 'places', 'pt': 'pt/lugares'}, 'event': {'en': 'events', 'pt': 'pt/eventos'}, 'post': {'en': 'blog', 'pt': 'pt/blog'},
        'wildlife': {'en': 'wildlife', 'pt': 'pt/fauna'}, 'flora': {'en': 'flora', 'pt': 'pt/flora'}, 'suburb': {'en': 'suburbs', 'pt': 'pt/bairros'},
        'beyond': {'en': 'beyond', 'pt': 'pt/arredores'}, 'council': {'en': 'councils', 'pt': 'pt/prefeituras'}, 'major': {'en': 'major-events', 'pt': 'pt/grandes-eventos'},
        'itinerary': {'en': 'itineraries', 'pt': 'pt/roteiros'}, 'timeline': {'en': 'timelines', 'pt': 'pt/linhas-do-tempo'}}
ITEMS = {'place': PLACES, 'event': EVENTS, 'post': POSTS, 'wildlife': ANIMAL_LIST, 'flora': PLANT_LIST, 'suburb': LOCS, 'beyond': NBS, 'council': GEO['lgas'], 'major': MAJOR_LIST, 'itinerary': TOURS, 'timeline': TL_THEMES}
NAV_GROUPS = {
    'know': ['numbers', 'facts', 'history', 'timelines', 'heritage', 'geography', 'buildings', 'people', 'music', 'awards', 'climate', 'wildlife', 'flora', 'sites', 'follow'],
    'do': ['visit', 'map', 'bucket', 'itineraries', 'roadtrip', 'places', 'parks', 'beaches', 'lookouts', 'museums', 'art', 'entertainment', 'events', 'dining', 'shopping', 'sport', 'skate', 'dogs'],
    'live': ['live', 'weather', 'calendar', 'news', 'transport', 'driving', 'waste', 'work', 'education', 'documents', 'taxes'],
}
PILLAR_OF = {k: p for p, ks in NAV_GROUPS.items() for k in ks}

LOGO_VB = '530 257 460 478'
LOGO_D = open(os.path.join(DATA, 'logo_path.txt'), encoding='utf-8').read().strip() if os.path.exists(os.path.join(DATA, 'logo_path.txt')) else ''
LOGO_SVG = f'<svg class="logo-mark" viewBox="{LOGO_VB}" aria-hidden="true" focusable="false"><path d="{LOGO_D}" stroke-width="20" stroke-linejoin="round"/></svg>'

EXTRA = {  # labels used only by the generator
    'more': {'en': 'More', 'pt': 'Mais'},
    'follow': {'en': 'Follow Brisbanised', 'pt': 'Siga o Brisbanised'},
    'ig_h1': {'en': 'Brisbane on Instagram', 'pt': 'Brisbane no Instagram'},
    'ig_count': {'en': '{n} Instagram accounts about Brisbane, in {g} groups: {list}.', 'pt': '{n} contas do Instagram sobre Brisbane, em {g} grupos: {list}.'},
    'sites_h1': {'en': 'Useful websites', 'pt': 'Sites úteis'},
    'aw_who': {'en': 'Who', 'pt': 'Quem'},
    'aw_prize': {'en': 'Prize', 'pt': 'Prêmio'},
    'aw_since': {'en': 'Since', 'pt': 'Desde'},
    'aw_by': {'en': 'Run by', 'pt': 'Organização'},
    'aw_ended': {'en': 'No longer held', 'pt': 'Não acontece mais'},
    'aw_last': {'en': 'last held', 'pt': 'última edição'},
    'aw_more': {'en': 'Details', 'pt': 'Detalhes'},
    'tl_crit': {'en': 'What gets in', 'pt': 'O que entra'},
    'tl_n': {'en': 'moments', 'pt': 'momentos'},
    'tl_other': {'en': 'Other timelines', 'pt': 'Outras linhas do tempo'},
    'tl_kind': {'en': 'Timeline', 'pt': 'Linha do tempo'},
    'tl_all': {'en': 'All timelines', 'pt': 'Todas as linhas do tempo'},
    'on_net': {'en': 'Brisbanised on', 'pt': 'Brisbanised no'},
    'chapter': {'en': 'Chapter', 'pt': 'Capítulo'},
    'related': {'en': 'You might also like', 'pt': 'Veja também'},
    'all_posts': {'en': 'All posts', 'pt': 'Todos os posts'},
    'places_n': {'en': 'places', 'pt': 'lugares'},
    'regions_n': {'en': 'regions', 'pt': 'regiões'},
    'free_n': {'en': 'free to visit', 'pt': 'de graça'},
    'sort_posts': {'en': 'Sort posts', 'pt': 'Ordenar posts'},
    'newest_first': {'en': 'Newest first', 'pt': 'Mais novos primeiro'},
    'oldest_first': {'en': 'Oldest first', 'pt': 'Mais antigos primeiro'},
    'more_facts': {'en': 'More facts and curiosities', 'pt': 'Mais fatos e curiosidades'},
    'facts_n': {'en': 'facts', 'pt': 'fatos'},
}


# ================================================================ helpers =====

def T(obj, lang):
    if obj is None:
        return ''
    if isinstance(obj, dict):
        return obj.get(lang) or obj.get('en') or ''
    return str(obj)


def L(key, lang):
    if key in UI['labels']:
        return T(UI['labels'][key], lang)
    return T(EXTRA.get(key, key), lang)


def esc(s):
    return H.escape(str(s), quote=True)


def strip_tags(s):
    return re.sub(r'<[^>]+>', '', s or '')


def paras(text, lang):
    txt = T(text, lang)
    return ''.join(f'<p>{p.strip()}</p>' for p in re.split(r'\n\s*\n', txt) if p.strip())


def rel_prefix(path):
    return '../' * path.count('/')


def served(path):
    """The address a page is served at: a folder's index.html is served at the folder itself."""
    return path[:-len('index.html')] if path == 'index.html' or path.endswith('/index.html') else path


def href(path, target):
    """Relative link from the page at path to the page at target."""
    return rel_prefix(path) + served(target) or './'


def host_of(url):
    return re.sub(r'^https?://(www\.)?', '', url).rstrip('/')


def other(lang):
    return 'pt' if lang == 'en' else 'en'


def fmt_int(n, lang):
    return f'{n:,}'.replace(',', '.' if lang == 'pt' else ',')


PAGE_HASH = {}  # path -> hash of each page written in this run, for the sitemap's lastmod
WRITTEN, _MADE = set(), set()  # files written in this run (clean() removes the stale ones), folders known to exist
_STAMP = '?v=' + VERSION
_DATEMOD = re.compile(r'"dateModified":"\d{4}-\d\d-\d\d"')  # the home page's build date


def write(path, content):
    full = os.path.join(ROOT, path)
    d = os.path.dirname(full) or ROOT
    if d not in _MADE:
        os.makedirs(d, exist_ok=True)
        _MADE.add(d)
    WRITTEN.add(path.replace('\\', '/'))
    if path.endswith('.html'):
        stable = content.replace(_STAMP, '')
        if '"dateModified":"' in stable:
            stable = _DATEMOD.sub('', stable)
        PAGE_HASH[path] = hashlib.sha1(stable.encode()).hexdigest()[:16]
    for attempt in range(5):  # Windows: a file briefly held by an indexer or the preview server refuses the write
        try:
            with open(full, 'w', encoding='utf-8', newline='\n') as f:
                f.write(content)
            return
        except OSError:
            if attempt == 4:
                raise
            time.sleep(0.3)


def page_title(key, lang):
    if key == 'home':
        return T(UI['site_title'], lang)
    if key == 'about':
        return T(UI['seo_titles']['about'], lang)
    base = T(UI['seo_titles'].get(key), lang) or T(UI['nav'].get(key, {'en': key}), lang)
    return site_title(base, lang)


def site_title(t, lang):
    """'Topic · Brisbanised', or the topic alone when the brand would push the title past what results pages show
    (search engines print the site name next to the title anyway)."""
    full = f"{t} · {T(UI['site'], lang)}"
    return full if len(full) <= 65 else t


def meta_desc(s, n=160):
    """The description for meta and share tags: whole sentences up to n characters, else cut at a word with an ellipsis.
    Pages keep the full text in the body and the JSON-LD."""
    s = re.sub(r'\s+', ' ', s or '').strip()
    if len(s) <= n:
        return s
    cut = s[:n + 1]
    end = max(cut.rfind('. '), cut.rfind('! '), cut.rfind('? '))
    return cut[:end + 1] if end >= 70 else cut[:n - 1].rsplit(' ', 1)[0].rstrip(',;:–—') + '…'


def nav_label(key, lang):
    return T(UI['nav'].get(key, {'en': key}), lang)


def path_of(kind, x, lang):
    return f"{DIRS[kind][lang]}/{x['slug']}.html"


def short_text(text, lang, limit=170):
    """First sentence of the first paragraph, for cards."""
    t = T(text, lang).split('\n\n')[0].strip()
    m = re.match(r'(.+?[.!?])(\s|$)', t)
    s = m.group(1) if m else t
    if len(s) > limit:
        s = s[:limit].rsplit(' ', 1)[0].rstrip(',;:') + '…'
    return s


def alt_path(path, lang, target):
    if lang == target:
        return path
    for routes in ROUTES.values():
        if routes[lang] == path:
            return routes[target]
    for kind in DIRS:
        m = re.match(rf"{re.escape(DIRS[kind][lang])}/(.+)\.html$", path)
        if m:
            return f"{DIRS[kind][target]}/{m.group(1)}.html"
    return ROUTES['home'][target]


def type_label(t, lang):
    return T(UI['types'].get(t, {'en': t}), lang)


def region_label(r, lang):
    return T(UI['regions'].get(r, {'en': r}), lang)


# ---------------------------------------------------------------- images -----

def place_img(slug):
    return IMAGES.get(slug)


def media_img(name):
    return MEDIA.get(name) if name else None


def short_author(a):
    a = re.sub(r'\s+', ' ', a or '').strip()
    return a if len(a) <= 42 else a[:40].rstrip() + '…'


def img_tag(im, alt, rel, eager=False):
    return (f'<img src="{rel}{im["src"]}" alt="{esc(alt)}" width="{im["w"]}" height="{im["h"]}"'
            f' loading="{"eager" if eager else "lazy"}" decoding="async"/>')


def credit_html(im, lang):
    lic = f'<a href="{esc(im["license_url"])}" rel="noopener license" target="_blank">{esc(im["license"])}</a>' if im.get('license_url') else esc(im['license'])
    return f'{esc(L("photo", lang))}: <a href="{esc(im["source"])}" rel="noopener" target="_blank">{esc(short_author(im["author"]))}</a> · {lic} · {esc(im.get("site") or "Wikimedia Commons")}'


def figure(im, alt, rel, lang, cls='fig', eager=False):
    if not im:
        return ''
    return f'<figure class="{cls}">{img_tag(im, alt, rel, eager)}<figcaption>{credit_html(im, lang)}</figcaption></figure>'


def card_media(im, alt, rel):
    """Card picture. Cards carry no credit: the item's own page does, one click away."""
    return f'<div class="card-img">{img_tag(im, alt, rel)}</div>' if im else ''


# ================================================================ chrome ======

LEAFLET = ('<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css"/>'
           '<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js" defer></script>')
LEAFLET_CLUSTER = (LEAFLET +
                   '<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet.markercluster/1.5.3/MarkerCluster.min.css"/>'
                   '<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet.markercluster/1.5.3/leaflet.markercluster.min.js" defer></script>')


@lru_cache(maxsize=None)
def share_version(lang):
    """Short content hash of the default share image, so social networks fetch it again when it changes."""
    return hashlib.md5(open(os.path.join(ROOT, 'images', f'share-{lang}.png'), 'rb').read()).hexdigest()[:8]


@lru_cache(maxsize=None)
def og_image_meta(url):
    """Size and type of a share image: Facebook needs them to show the picture the first time a page is shared."""
    local = os.path.join(ROOT, url[len(BASE):].split('?')[0]) if url.startswith(BASE) else ''
    if not os.path.exists(local):
        return ''
    known = IMG_DIMS.get(url.split('?')[0])
    if known:
        (w, h), fmt = known, {'jpg': 'jpeg'}.get(local.rsplit('.', 1)[-1].lower(), local.rsplit('.', 1)[-1].lower())
    else:
        with Image.open(local) as im:
            (w, h), fmt = im.size, im.format.lower()
    return (f'<meta property="og:image:width" content="{w}"/>\n<meta property="og:image:height" content="{h}"/>\n'
            f'<meta property="og:image:type" content="image/{fmt}"/>\n')


def head(lang, path, title, desc, ld=None, image=None, extra=''):
    rel = rel_prefix(path)
    url = BASE + served(path)
    alt = {lg: alt_path(path, lang, lg) for lg in LANGS}
    img = image or f'{BASE}images/share-{lang}.png?v={share_version(lang)}'
    lds = ld if isinstance(ld, list) else ([ld] if ld else [])
    for x in lds:  # every article names who publishes it, like the blog posts do
        if x.get('@type') == 'Article':
            x.setdefault('author', BIBLIOVERSE)
            x.setdefault('publisher', BIBLIOVERSE)
    desc = meta_desc(desc)
    ld_tags = ''.join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False, separators=(",", ":"))}</script>' for x in lds)
    return f'''<!DOCTYPE html>
<html lang="{HTML_LANG[lang]}">
<head>
<meta charset="utf-8"/>
<meta content="width=device-width, initial-scale=1, viewport-fit=cover" name="viewport"/>
<title>{esc(title)}</title>
<meta content="{esc(desc)}" name="description"/>
<link href="{url}" rel="canonical"/>
<link href="{BASE}{served(alt['en'])}" hreflang="en-AU" rel="alternate"/>
<link href="{BASE}{served(alt['pt'])}" hreflang="pt-BR" rel="alternate"/>
<link href="{BASE}{served(alt['en'])}" hreflang="x-default" rel="alternate"/>
<meta content="#2A5AEA" name="theme-color"/>
<meta content="yes" name="mobile-web-app-capable"/>
<meta property="og:type" content="website"/>
<meta property="og:title" content="{esc(title)}"/>
<meta property="og:description" content="{esc(desc)}"/>
<meta property="og:url" content="{url}"/>
<meta property="og:image" content="{img}"/>
{og_image_meta(img)}<meta property="og:image:alt" content="{esc(title)}"/>
<meta property="og:site_name" content="{esc(T(UI['site'], lang))}"/>
<meta property="og:locale" content="{'en_AU' if lang == 'en' else 'pt_BR'}"/>
<meta name="twitter:card" content="summary_large_image"/>
<link href="{rel}images/icon.svg" rel="icon" type="image/svg+xml"/>
<link href="{rel}images/apple-touch-icon.png" rel="apple-touch-icon"/>
<link href="{rel}manifest.webmanifest" rel="manifest"/>
<script>try{{var t=localStorage.getItem('bne-theme');if(t)document.documentElement.setAttribute('data-theme',t)}}catch(e){{}}
try{{if(sessionStorage.getItem('bne-seen'))document.documentElement.classList.add('seen');else sessionStorage.setItem('bne-seen','1')}}catch(e){{document.documentElement.classList.add('seen')}}
(function(){{try{{if(/bot|crawl|spider|slurp|lighthouse|facebookexternalhit|embedly|preview/i.test(navigator.userAgent))return;var cur=document.documentElement.lang.slice(0,2),p=null;try{{p=localStorage.getItem('bne-lang')}}catch(e){{}}if(!p){{var L=navigator.languages&&navigator.languages.length?navigator.languages:[navigator.language||''];for(var i=0;i<L.length&&!p;i++){{var b=String(L[i]).slice(0,2).toLowerCase();if(b==='pt'||b==='en')p=b}}if(!/^\\/(pt\\/)?(index\\.html)?$/.test(location.pathname))return;if(document.referrer.indexOf(location.origin+'/')===0)return;p=p||'en'}}if(p!==cur){{var a=document.querySelector('link[rel=alternate][hreflang="'+(p==='en'?'en-AU':'pt-BR')+'"]');if(a){{var u=new URL(a.getAttribute('href'));if(u.pathname!==location.pathname)location.replace(u.pathname+location.search+location.hash)}}}}}}catch(e){{}}}})();</script>
<link rel="preload" href="{rel}fonts/Basteleur-Bold.woff2" as="font" type="font/woff2" crossorigin="anonymous"/>
<link rel="preload" href="{rel}fonts/Questrial-Regular.woff2" as="font" type="font/woff2" crossorigin="anonymous"/>
<link href="{rel}styles.css?v={VERSION}" rel="stylesheet"/>
{extra}
{ld_tags}
</head>
'''


CHEVRON = '<svg class="chev" viewBox="0 0 12 8" aria-hidden="true"><path d="M1 1.5l5 5 5-5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
LENS = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M15.5 15.5L21 21" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>'
_RIVER_D = 'M-60,540 C160,470 250,250 470,280 C690,310 700,600 930,580 C1150,560 1180,300 1500,330'
# Two drawings of the same river: on wide screens it fills the screen (slice); on tall phone screens it is shown whole (meet),
# smaller, so every bend of the river is still on screen.
RIVER = ''.join(f'<svg class="curtain-river {cls}" viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid {fit}" aria-hidden="true">'
                f'<path class="rv-bank" pathLength="1" d="{_RIVER_D}"/><path class="rv-line" pathLength="1" d="{_RIVER_D}"/></svg>'
                for cls, fit in (('rv-wide', 'slice'), ('rv-tall', 'meet')))


def nav_links(lang, path, current):
    rel = rel_prefix(path)
    out = []
    for pillar in ('know', 'do', 'live'):
        keys = NAV_GROUPS[pillar]
        links = ''.join(f'<a href="{rel}{ROUTES[k][lang]}"{" class=\"on\"" if k == current else ""}>{esc(nav_label(k, lang))}</a>' for k in keys)
        active = ' on' if current in keys else ''
        out.append(f'<div class="ng ng-{pillar}{active}" data-group>'
                   f'<button class="ngt" type="button" aria-expanded="false" aria-controls="ng-{pillar}">{esc(T(UI["pillars"][pillar], lang))}{CHEVRON}</button>'
                   f'<div class="ng-menu" id="ng-{pillar}"><div class="ng-links" style="--rows:{(len(keys) + 1) // 2}">{links}</div></div></div>')
    for k in ('blog', 'about'):
        out.append(f'<div class="ng ng-solo ng-{k}"><a href="{rel}{ROUTES[k][lang]}"{" class=\"on\"" if k == current else ""}>{esc(nav_label(k, lang))}</a></div>')
    return ''.join(out)


def now_strip(lang, path):
    """The strip above the logo: Brisbane time, weather, the Australian dollar and what is coming up (filled in by script.js)."""
    rel = rel_prefix(path)
    wx = f'{rel}{ROUTES["weather"][lang]}'
    return (f'<div class="hstrip" role="region" aria-label="{esc(L("hs_now", lang))}"><div class="wrap hs-in">'
            f'<a class="hs hs-time" href="{wx}"><span class="hs-k">{esc(L("time_now", lang))}</span><b data-clock>--:--</b><span class="hs-sub" data-clock-day></span></a>'
            f'<a class="hs hs-wx" href="{wx}"><span class="hs-k">{esc(L("weather_now", lang))}</span><span class="hs-v" data-wx="head">…</span></a>'
            f'<span class="hs hs-fx" data-fx hidden><span class="hs-k">{esc(L("fx_short", lang))}</span><b data-fx-v></b><i data-fx-c></i></span>'
            f'<span class="hs hs-next"><a class="hs-k" href="{rel}{ROUTES["calendar"][lang]}">{esc(L("coming_up", lang))}</a><span class="hs-v" data-next>…</span></span>'
            '</div></div>')


def header(lang, path, current):
    rel = rel_prefix(path)
    alt = alt_path(path, lang, other(lang))
    pil = PILLAR_OF.get(current, '')
    return f'''<body data-page="{current}"{f' data-pillar="{pil}"' if pil else ''} data-lang="{lang}" data-rel="{rel}">
<a class="skip" href="#main">{esc(L('skip', lang))}</a>
<div class="curtain" aria-hidden="true">{RIVER}</div>
<header class="top" id="top">
{now_strip(lang, path)}
  <div class="wrap top-in">
    <a class="logo" href="{href(path, ROUTES['home'][lang])}">{LOGO_SVG}<b>Brisbanised</b></a>
    <nav class="nav" id="nav" aria-label="Site">{nav_links(lang, path, current)}</nav>
    <div class="tools">
      <div class="ss" data-ss>
        <button class="ss-btn" type="button" aria-label="{esc(L('search_site', lang))}" aria-expanded="false" data-ss-open>{LENS}</button>
        <form class="ss-form" role="search" data-ss-form action="{rel}{ROUTES['az'][lang]}">
          <label class="vh" for="ss-q">{esc(L('search_site', lang))}</label>
          <span class="ss-ico">{LENS}</span>
          <input id="ss-q" type="search" name="q" placeholder="{esc(L('search_hint', lang))}" autocomplete="off" spellcheck="false" data-ss-input/>
          <ul class="ss-res" role="listbox" data-ss-res hidden></ul>
        </form>
      </div>
      <a class="lang" href="{href(path, alt)}" data-lang="{other(lang)}" hreflang="{HTML_LANG[other(lang)]}">{'PT' if lang == 'en' else 'EN'}</a>
      <button class="theme" id="themeBtn" type="button" aria-label="{esc(L('theme', lang))}"><span class="sun" aria-hidden="true"></span><span class="moon" aria-hidden="true"></span></button>
      <button class="menu-btn" id="menuBtn" type="button" aria-expanded="false" aria-controls="nav" aria-label="{esc(L('menu', lang))}"><span></span><span></span><span></span></button>
    </div>
  </div>
</header>
<main id="main">
<noscript><p class="nojs">{esc(L('nojs', lang))}</p></noscript>
'''


# Brisbanised's own accounts (all @brisbanised): drawn in the hero, the page sidebar and the footer.
_IG = '<rect x="3" y="3" width="18" height="18" rx="5" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="4.1" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="17.4" cy="6.6" r="1.25" fill="currentColor"/>'
BZ_SOCIAL = [
    ('Instagram', 'https://www.instagram.com/brisbanised/', _IG),
    ('Facebook', 'https://www.facebook.com/brisbanised', '<path fill="currentColor" d="M13.6 22v-8.1h2.7l.4-3.2h-3.1V8.7c0-.9.3-1.5 1.6-1.5h1.7V4.3c-.3 0-1.3-.1-2.5-.1-2.4 0-4.1 1.5-4.1 4.2v2.3H7.6v3.2h2.7V22z"/>'),
    ('Threads', 'https://www.threads.com/@brisbanised', '<path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" d="M15.6 12a3.6 3.6 0 1 1-7.2 0 3.6 3.6 0 0 1 7.2 0zm0 0v1.3c0 1.6 1 2.6 2.3 2.6s2.1-1.2 2.1-3.9a8 8 0 1 0-3.2 6.4"/>'),
    ('X', 'https://x.com/brisbanised', '<path fill="currentColor" d="M3.2 3h5.3l12.3 18h-5.3z"/><path fill="none" stroke="currentColor" stroke-width="1.9" d="M20.3 3.2 13.1 11.4M3.7 20.8l7.2-8.2"/>'),
    ('Bluesky', 'https://bsky.app/profile/brisbanised.bsky.social', '<path fill="currentColor" d="M12 11C10.5 8 6.8 3.6 4.1 3.1 2.4 2.8 2 4.3 2.2 6c.3 2.3 1.2 5.2 4.2 5.6-3 .6-3.6 2.7-1.6 4.6 3.2 3 5.3-.2 6.2-2.6.1-.3.4-.3.5 0 .9 2.4 3 5.6 6.2 2.6 2-1.9 1.4-4-1.6-4.6 3-.4 3.9-3.3 4.2-5.6.2-1.7-.2-3.2-1.9-2.9C17.2 3.6 13.5 8 12 11z"/>'),
    ('TikTok', 'https://www.tiktok.com/@brisbanised', '<path fill="currentColor" d="M16.6 2h-3.3v13.2a2.9 2.9 0 1 1-2.9-2.9c.3 0 .6 0 .9.1V9a6.3 6.3 0 1 0 5.3 6.2V8.6a7.9 7.9 0 0 0 4.4 1.4V6.7a4.4 4.4 0 0 1-4.4-4.7z"/>'),
    ('YouTube', 'https://www.youtube.com/@brisbanised', '<path fill="currentColor" fill-rule="evenodd" d="M21.6 7.2a2.6 2.6 0 0 0-1.8-1.8C18.2 5 12 5 12 5s-6.2 0-7.8.4a2.6 2.6 0 0 0-1.8 1.8C2 8.8 2 12 2 12s0 3.2.4 4.8a2.6 2.6 0 0 0 1.8 1.8C5.8 19 12 19 12 19s6.2 0 7.8-.4a2.6 2.6 0 0 0 1.8-1.8c.4-1.6.4-4.8.4-4.8s0-3.2-.4-4.8zM10 15V9l5.2 3z"/>'),
]


def social_row(lang, cls=''):
    """The seven Brisbanised accounts as a row of icon links."""
    lis = ''.join(f'<li><a href="{u}" rel="me noopener" target="_blank" aria-label="{esc(L("on_net", lang))} {n}" title="{n}">'
                  f'<svg viewBox="0 0 24 24" aria-hidden="true">{ic}</svg></a></li>' for n, u, ic in BZ_SOCIAL)
    return f'<ul class="soc{" " + cls if cls else ""}" aria-label="{esc(L("follow", lang))}">{lis}</ul>'


def footer(lang, path):
    rel = rel_prefix(path)
    cols = []
    for pillar in ('know', 'do', 'live'):
        links = ''.join(f'<li><a href="{rel}{ROUTES[k][lang]}">{esc(nav_label(k, lang))}</a></li>' for k in NAV_GROUPS[pillar])
        cols.append(f'<nav class="foot-col foot-{pillar}" aria-label="{esc(T(UI["pillars"][pillar], lang))}"><h2>{esc(T(UI["pillars"][pillar], lang))}</h2><ul>{links}</ul></nav>')
    more = ''.join(f'<li><a href="{rel}{ROUTES[k][lang]}">{esc(nav_label(k, lang))}</a></li>' for k in ('blog', 'about', 'az'))
    more += '<li><a href="https://biblioverse.org" rel="noopener" target="_blank">BiblioVerse ↗</a></li><li><a href="https://www.linkedin.com/company/biblioverse.org" rel="noopener noreferrer" target="_blank">LinkedIn ↗</a></li>'
    cols.append(f'<nav class="foot-col foot-more" aria-label="{esc(L("more", lang))}"><h2>{esc(L("more", lang))}</h2><ul>{more}</ul></nav>')
    return f'''</main>
<footer class="foot" id="foot">
  <svg class="foot-wave" viewBox="0 0 1440 30" preserveAspectRatio="none" aria-hidden="true"><path d="M0,30 L1440,30 L1440,20 C1250,0 1100,27 900,15 C700,3 520,27 330,15 C190,7 90,20 0,13 Z"/></svg>
  <div class="wrap foot-grid">
    <div class="foot-brand">
      <a class="foot-logo" href="{href(path, ROUTES['home'][lang])}" aria-label="{esc(T(UI['site'], lang))}">{LOGO_SVG}<span class="foot-name">Brisbanised</span></a>
      <p class="foot-tag">{esc(T(UI['footer']['tag'], lang))}</p>
      <p class="foot-slogan">{esc(T(UI['tagline'], lang))}</p>
      {social_row(lang, 'soc-foot')}
      <p class="foot-bv">{esc(L('bv_project', lang))} <a href="https://biblioverse.org" rel="noopener" target="_blank">BiblioVerse</a></p>
    </div>
    {''.join(cols)}
  </div>
  <div class="wrap foot-base">
    <p class="ack">{T(UI['footer']['ack'], lang)}</p>
    <p class="principle">{T(UI['footer']['principle'], lang)}</p>
    <p class="copy">© {TODAY[:4]} BiblioVerse · <a href="{rel}{ROUTES['privacy'][lang]}">{esc(nav_label('privacy', lang))}</a></p>

  </div>
</footer>
<script src="{rel}data.js?v={VERSION}"></script>
<script src="{rel}script.js?v={VERSION}"></script>
<script defer src="{rel}sw-register.js?v={VERSION}"></script>
<!-- Cloudflare Web Analytics --><script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{{"token": "{CF_TOKEN}"}}'></script><!-- End Cloudflare Web Analytics -->
</body>
</html>
'''


def page(lang, path, key, title, desc, body, ld=None, extra='', image=None):
    if 'loading="eager"' not in body:  # no hero picture: the first card image is the likely largest paint, so don't defer it
        body = body.replace('loading="lazy"', 'loading="eager"', 1)
    write(path, head(lang, path, title, desc, ld, image, extra) + header(lang, path, key) + body + footer(lang, path))


# ================================================================ pieces ======

def crumbs(lang, path, key, last=None):
    trail = [(nav_label('home', lang) if 'home' in UI['nav'] else 'Home', ROUTES['home'][lang])]
    pillar = PILLAR_OF.get(key)
    if pillar:
        trail.append((T(UI['pillars'][pillar], lang), None))
    if key in ('az', 'privacy'):
        trail.append((nav_label('about', lang), ROUTES['about'][lang]))
    if key in ROUTES and key != 'home':
        trail.append((nav_label(key, lang), ROUTES[key][lang]))
    if last:
        trail.append((last, path))
    lis = []
    for i, (label, target) in enumerate(trail):
        if i == len(trail) - 1:
            lis.append(f'<li aria-current="page">{esc(label)}</li>')
        elif target:
            lis.append(f'<li><a href="{href(path, target)}">{esc(label)}</a></li>')
        else:
            lis.append(f'<li><span>{esc(label)}</span></li>')
    items, pos = [], 0
    for label, target in trail:
        if target:
            pos += 1
            items.append({'@type': 'ListItem', 'position': pos, 'name': label, 'item': BASE + served(target)})
    ld = json.dumps({'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': items}, ensure_ascii=False, separators=(',', ':'))
    return f'<nav class="crumbs" aria-label="Breadcrumb"><ol>{"".join(lis)}</ol></nav><script type="application/ld+json">{ld}</script>'


def checked_line(day, lang):
    return f'<p class="checked">{esc(L("checked", lang))} {esc(day)}</p>'


def page_tools(lang):
    """Listen (browser speech synthesis, shown by script.js only when the page has enough text) and share."""
    sp = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9H4zm12.5 3a4.5 4.5 0 0 0-2.5-4v8a4.5 4.5 0 0 0 2.5-4z"/></svg>'
    sh = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M18 16a3 3 0 0 0-2.4 1.2l-6.7-3.4a3 3 0 0 0 0-1.6l6.7-3.4A3 3 0 1 0 15 7l-6.7 3.4a3 3 0 1 0 0 3.2L15 17a3 3 0 1 0 3-1z"/></svg>'
    return (f'<div class="page-tools" data-tools data-l-listen="{esc(L("listen", lang))}" data-l-pause="{esc(L("pause", lang))}" data-l-resume="{esc(L("resume", lang))}"'
            f' data-l-copied="{esc(L("copied", lang))}" data-l-novoice="{esc(L("no_voice", lang))}">'
            f'<button type="button" class="tool" data-listen hidden>{sp}<span>{esc(L("listen", lang))}</span></button>'
            f'<button type="button" class="tool" data-stop hidden><span>{esc(L("stop", lang))}</span></button>'
            f'<button type="button" class="tool" data-share>{sh}<span>{esc(L("share_page", lang))}</span></button></div>')


def page_head(lang, path, key, h1, lede, extra='', last=None, kicker=''):
    return (f'<section class="page-head wrap">{crumbs(lang, path, key, last)}'
            f'{kicker}<h1>{h1}</h1>{f"<p class=\"lede\">{lede}</p>" if lede else ""}{extra}{page_tools(lang)}</section>')


def sources_block(sources, lang):
    if not sources:
        return ''
    seen, items = set(), []
    for s in sources:
        if s['u'] in seen:
            continue
        seen.add(s['u'])
        items.append(f'<li><a href="{esc(s["u"])}" rel="noopener nofollow" target="_blank">{esc(s["t"])}</a></li>')
    return f'<details class="sources"><summary>{esc(L("sources", lang))} <small>{len(items)}</small></summary><ul>{"".join(items)}</ul></details>'


def widgets(lang, path, big=False):
    rel = rel_prefix(path)
    return (f'<div class="widgets{" widgets-big" if big else ""}" data-widgets>'
            f'<div class="wg wg-clock"><p class="wg-h">{esc(L("time_now", lang))}</p><p class="wg-big" data-clock>--:--</p><p class="wg-sub" data-clock-date></p></div>'
            f'<div class="wg wg-wx"><p class="wg-h">{esc(L("weather_now", lang))}</p><div data-wx="mini"><p class="wg-sub">…</p></div>'
            f'<a class="wg-link" href="{rel}{ROUTES["weather"][lang]}">{esc(nav_label("weather", lang))} →</a></div>'
            + ('' if big else f'<div class="wg wg-soc"><p class="wg-h">{esc(L("follow", lang))}</p>{social_row(lang)}</div>')
            + f'<div class="wg wg-cal"><p class="wg-h">{esc(L("cal_widget", lang))}</p><ul class="wg-cal-list" data-cal-mini><li class="wg-sub">…</li></ul>'
            f'<a class="wg-link" href="{rel}{ROUTES["calendar"][lang]}">{esc(nav_label("calendar", lang))} →</a></div>'
            f'<div class="wg wg-idea"><p class="wg-h">{esc(L("tip_today", lang))}</p><div data-idea></div></div></div>')


def doc_layout(lang, path, toc_items, main_html, wide=False):
    lis = ''.join(f'<li class="{cls}"><a href="#{sid}">{label}</a></li>' for sid, label, cls in toc_items)
    toc = (f'<aside class="doc-toc"><nav aria-label="{esc(L("contents", lang))}" data-toc>'
           f'<p class="toc-h">{esc(L("contents", lang))}</p><ol>{lis}</ol></nav></aside>') if toc_items else '<aside class="doc-toc"></aside>'
    return f'<div class="doc{" doc-wide" if wide else ""}">{toc}<div class="doc-main article">{main_html}</div><aside class="doc-side">{widgets(lang, path)}</aside></div>'


def chips(lang, key, items, label, all_label=None):
    btns = ''.join(f'<button type="button" data-val="{esc(v)}">{esc(t)}</button>' for v, t in items)
    return (f'<div class="chips" role="group" aria-label="{esc(label)}" data-key="{key}">'
            f'<button type="button" class="on" data-val="">{esc(all_label or L("all", lang))}</button>{btns}</div>')


def is_free(p):
    return 'free' in (p.get('tags') or [])


def place_card(p, lang, path, cls=''):
    rel = rel_prefix(path)
    name = T(p['name'], lang)
    year = f'<span class="yr">{p["year"]}</span>' if p.get('year') else ''
    free = f'<span class="free">{esc(L("free", lang))}</span>' if is_free(p) else ''
    return (f'<article class="card{(" " + cls) if cls else ""}" data-section="{" ".join(dict.fromkeys([p["section"]] + list(p.get("also") or {})))}" data-type="{esc(p["type"])}" data-region="{esc(p.get("region", "brisbane"))}"'
            f' data-free="{"1" if is_free(p) else ""}" data-name="{esc(name.lower())} {esc(p.get("suburb", "").lower())} {esc(type_label(p["type"], lang).lower())}">'
            f'<a href="{rel}{path_of('place', p, lang)}">{card_media(place_img(p["slug"]), name, rel)}'
            f'<div class="card-body"><div class="card-top"><span class="typ">{esc(type_label(p["type"], lang))}</span>{free}</div>'
            f'<h3>{esc(name)}{year}</h3><p class="where">{esc(p.get("suburb", ""))}</p>'
            f'<p class="sum">{esc(T(p.get("summary"), lang))}</p></div></a></article>')


def sortable_table(cls, th, rows):
    return f'<section class="wrap tbl-wrap"><table class="{cls} sortable"><thead><tr>{th}</tr></thead><tbody data-cards>{rows}</tbody></table></section>'


def fscope_table(lang, sid, h, n, unit, table, groups=None, intro='', hint=True):
    """A filterable table: heading with the live count, the filter chips (when given), the table and the no-results line."""
    count = f'<b data-count>{n}</b> {esc(unit)}' + (f' · {esc(L("sort_hint", lang))}' if hint else '')
    return ('<div data-fscope>'
            f'<div class="wrap sec-h" id="{sid}"><h2>{esc(h)}</h2>{intro}<p class="count">{count}</p></div>'
            + (filter_bar(lang, groups) if groups is not None else '') + table
            + f'<p class="wrap empty" data-empty hidden>{esc(L("no_results", lang))}</p></div>')


def region_chips(lang, items):
    """The region filter, as a list of one chip group, or none when every item is in one region."""
    regions = [r for r in UI['regions'] if any(x.get('region') == r for x in items)]
    return [chips(lang, 'region', [(r, region_label(r, lang)) for r in regions], L('region', lang))] if len(regions) > 1 else []


def src_nums(ids, src):
    """Numbered links [1] [2] to a page's shared source list."""
    return ' '.join(f'<a href="{esc(src[i]["u"])}" rel="noopener nofollow" target="_blank" title="{esc(src[i]["t"])}">[{i + 1}]</a>' for i in ids if i < len(src))


def map_src_cell(x, src, lang):
    """Last cell of a map table row: an OpenStreetMap link to the spot, then its numbered sources."""
    osm = f'https://www.openstreetmap.org/?mlat={x["lat"]}&amp;mlon={x["lng"]}#map=17/{x["lat"]}/{x["lng"]}'
    return f'<td><a href="{osm}" rel="noopener nofollow" target="_blank">{esc(L("dog_map_link", lang))} ↗</a> <small class="src-n">{src_nums(x.get("src", []), src)}</small></td>'


def geo_ld(x):
    return {'@type': 'GeoCoordinates', 'latitude': x['lat'], 'longitude': x['lng']}


def sort_heads(labels, numeric=()):
    """Header cells of a sortable table; columns in `numeric` sort as numbers."""
    return ''.join(f'<th><button type="button" data-sort="{i}"{" data-num=\"1\"" if i in numeric else ""}>{esc(h)}<i aria-hidden="true"></i></button></th>'
                   for i, h in enumerate(labels))


def filter_bar(lang, groups, search=True):
    s = (f'<label class="search"><span class="vh">{esc(L("search", lang))}</span>'
         f'<input type="search" placeholder="{esc(L("search", lang))}" data-search/></label>') if search else ''
    return f'<section class="filters wrap" data-filters>{s}{"".join(groups)}</section>'


def list_block(lang, items, path, title=None, groups=None, anchor='all'):
    cards = ''.join(place_card(p, lang, path) for p in items)
    head_ = f'<div class="wrap sec-h" id="{anchor}"><h2>{esc(title)}</h2><p class="count"><b data-count>{len(items)}</b> {esc(L("places_n", lang))}</p></div>' if title else ''
    return (head_ + filter_bar(lang, groups or []) + f'<section class="wrap grid cards" data-cards>{cards}</section>'
            f'<p class="wrap empty" data-empty hidden>{esc(L("no_results", lang))}</p>')


def type_groups(lang, items):
    types = sorted({p['type'] for p in items}, key=lambda t: (type_label(t, lang), t))
    g = []
    if len(types) > 1:
        g.append(chips(lang, 'type', [(t, type_label(t, lang)) for t in types], L('type', lang)))
    g += region_chips(lang, items)
    if any(is_free(p) for p in items):
        g.append(chips(lang, 'free', [('1', L('free_only', lang))], L('free_only', lang)))
    return g


# Cover photo of a section tile, when the first place would repeat another section's photo
# (Streets Beach sits inside South Bank Parklands, so Beaches and islands leads with Stradbroke).
SECTION_COVER = {'beaches': 'north-stradbroke-island'}


def section_cover(s):
    if place_img(SECTION_COVER.get(s, '')):
        return place_img(SECTION_COVER[s])
    return next((place_img(p['slug']) for p in ordered([p for p in PLACES if p['section'] == s]) if place_img(p['slug'])), None) or next((place_img(p['slug']) for p in ordered(sec_items(s)) if place_img(p['slug'])), None)


def ordered(items):
    return sorted(items, key=lambda p: (p.get('order', 99), 0 if place_img(p['slug']) else 1, T(p['name'], 'en')))


# ================================================================ To Do ======

def visit_page(lang):
    """The general To Do page: every place, with the best first."""
    key = 'visit'
    path = ROUTES[key][lang]
    rel = rel_prefix(path)
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    best = [p for p in PLACES if p.get('bucket')]
    best.sort(key=lambda p: (0 if place_img(p['slug']) else 1, p.get('bucket_order', 99)))
    start = ''.join(place_card(p, lang, path, 'feature' if i == 0 else '') for i, p in enumerate(best[:7]))
    tiles = []
    for s in ['itineraries'] + SECTIONS + ['skate', 'dogs', 'events', 'bucket', 'roadtrip', 'map']:
        n = len(sec_items(s)) if s in SECTIONS else {'events': len(EVENTS), 'bucket': len(bucket_items()), 'dogs': len(DOGS['rows']), 'skate': len(SKATE_ROWS), 'roadtrip': 12, 'itineraries': len(TOURS)}.get(s, len(PLACES))
        cover = section_cover(s) if s in SECTIONS else None
        bg = f' style="--tile-img:url({rel}{cover["src"]})"' if cover else ''
        tiles.append(f'<a class="tile {s}{" has-img" if cover else ""}" href="{rel}{ROUTES[s][lang]}"{bg}><b>{n}</b><span>{esc(nav_label(s, lang))}</span></a>')
    groups = [chips(lang, 'section', [(s, nav_label(s, lang)) for s in SECTIONS], L('section_f', lang))]
    regions = [r for r in UI['regions'] if any(p.get('region') == r for p in PLACES)]
    groups.append(chips(lang, 'region', [(r, region_label(r, lang)) for r in regions], L('region', lang)))
    groups.append(chips(lang, 'free', [('1', L('free_only', lang))], L('free_only', lang)))
    types = sorted({p['type'] for p in PLACES}, key=lambda t: (type_label(t, lang), t))
    groups.append(f'<details class="more-f"><summary>{esc(L("more_filters", lang))}</summary>{chips(lang, "type", [(t, type_label(t, lang)) for t in types], L("type", lang))}</details>')
    stats = (f'<p class="stats"><span><b>{len(PLACES)}</b> {esc(L("places_n", lang))}</span>'
             f'<span><b>{len([p for p in PLACES if is_free(p)])}</b> {esc(L("free_n", lang))}</span>'
             f'<span><b>{len(regions)}</b> {esc(L("regions_n", lang))}</span>'
             f'<a href="{rel}{ROUTES["map"][lang]}">{esc(L("open_map", lang))} →</a></p>')
    body = (page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc), stats)
            + f'<section class="wrap block"><h2 class="line-h">{esc(L("start_here_do", lang))}</h2><div class="grid cards feat-grid">{start}</div></section>'
            + f'<section class="wrap block"><div class="tiles">{"".join(tiles)}</div></section>'
            + list_block(lang, sorted(PLACES, key=lambda p: T(p['name'], lang)), path, L('everything', lang), groups))
    ld = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': title, 'url': BASE + path, 'numberOfItems': len(PLACES),
          'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'url': BASE + path_of('place', p, lang), 'name': T(p['name'], lang)} for i, p in enumerate(PLACES)]}
    page(lang, path, key, title, desc, body, ld)


def curiosities(items, lang, n=6):
    out = []
    for p in ordered(items):
        facts = p.get('facts') or []
        if not facts:
            continue
        f = facts[1] if len(facts) > 1 else facts[0]
        out.append((p, strip_tags(T(f, lang))))
        if len(out) >= n:
            break
    return out


def section_page(section, lang):
    """Editorial page for one To Do section: highlights, curiosities, types, map, then the full list."""
    path = ROUTES[section][lang]
    rel = rel_prefix(path)
    title, desc = page_title(section, lang), T(UI['section_lede'][section], lang)
    items = sec_items(section)
    top = ordered(items)[:7]
    feat = ''.join(place_card(p, lang, path, 'feature' if i == 0 else '') for i, p in enumerate(top))
    cur = ''.join(f'<li class="dyk"><p>{esc(t)}</p><a href="{rel}{path_of('place', p, lang)}">{esc(T(p["name"], lang))} →</a></li>' for p, t in curiosities(items, lang))
    by = {}
    for p in items:
        by.setdefault(p['type'], []).append(p)
    tt = ''.join(f'<a class="type-tile" href="#{esc(t)}" data-jump-type="{esc(t)}"><b>{len(ps)}</b><span>{esc(type_label(t, lang))}</span>'
                 f'<small>{esc(", ".join(T(x["name"], lang) for x in ps[:3]))}{"…" if len(ps) > 3 else ""}</small></a>'
                 for t, ps in sorted(by.items(), key=lambda x: -len(x[1])))
    free_n = len([p for p in items if is_free(p)])
    regions = {p.get('region') for p in items}
    stats = (f'<p class="stats"><span><b>{len(items)}</b> {esc(L("places_n", lang))}</span>'
             + (f'<span><b>{free_n}</b> {esc(L("free_n", lang))}</span>' if free_n else '')
             + f'<span><b>{len(regions)}</b> {esc(L("regions_n", lang))}</span><a href="#all">{esc(L("all_list", lang))} ↓</a></p>')
    if section == 'dining':
        stats += f'<p class="vg-note"><a class="btn small" href="https://brisbaneveganguide.com" rel="noopener" target="_blank">{esc(L("vegan_guide_cta", lang))} ↗</a></p>'
    body = (page_head(lang, path, section, esc(nav_label(section, lang)), esc(desc), stats)
            + f'<section class="wrap block"><h2 class="line-h">{esc(L("highlights", lang))}</h2><div class="grid cards feat-grid">{feat}</div></section>'
            + (f'<section class="band dyk-band"><div class="wrap"><h2>{esc(L("did_you_know", lang))}</h2><ul class="dyk-list">{cur}</ul>{facts_link(lang, path)}</div></section>' if cur else '')
            + (f'<section class="wrap block"><h2 class="line-h">{esc(L("by_type", lang))}</h2><div class="type-tiles">{tt}</div></section>' if len(by) > 1 else '')
            + f'<section class="wrap block"><h2 class="line-h">{esc(L("on_the_map", lang))}</h2><div class="secmap" data-map-section="{section}" role="application" aria-label="Map"></div></section>'
            + list_block(lang, sorted(items, key=lambda p: T(p['name'], lang)), path, L('all_list', lang), type_groups(lang, items)))
    ld = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': title, 'url': BASE + path, 'numberOfItems': len(items),
          'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'url': BASE + path_of('place', p, lang), 'name': T(p['name'], lang)} for i, p in enumerate(items)]}
    page(lang, path, section, title, desc, body, ld, LEAFLET)


def practical_rows(p, lang):
    pr = p.get('practical') or {}
    rows = []
    for k in ('hours', 'price', 'access', 'address'):
        v = pr.get(k)
        if v:
            rows.append(f'<div><dt>{esc(L(k, lang))}</dt><dd>{T(v, lang)}</dd></div>')
    if pr.get('website'):
        host = host_of(pr['website'])
        rows.append(f'<div><dt>{esc(L("website", lang))}</dt><dd><a href="{esc(pr["website"])}" rel="noopener nofollow" target="_blank">{esc(host)}</a></dd></div>')
    return f'<dl class="practical">{"".join(rows)}</dl>' if rows else ''


@lru_cache(maxsize=None)
def _nearby(slug, n):
    p = PLACE_BY_SLUG[slug]
    if 'lat' not in p:
        return ()
    return tuple(heapq.nsmallest(n, (q for q in PLACES if q['slug'] != slug and 'lat' in q),
                                 key=lambda q: (q['lat'] - p['lat']) ** 2 + (q['lng'] - p['lng']) ** 2))


def nearby(p, n=4):
    return list(_nearby(p['slug'], n))


def tl_item(e, eid, lang, more=''):
    """One dated entry of a timeline (History or a themed one), with its sources folded away."""
    n = len(e.get('sources', []))
    return (f'<li class="tl" id="{eid}"><div class="tl-y">{esc(year_label(e, lang))}</div><div class="tl-b"><h3>{esc(T(e["title"], lang))}</h3>{paras(e["text"], lang)}{more}'
            f'<details class="src-d"><summary>{esc(L("sources", lang))} <small>{n}</small></summary><p class="src">{src_links(e.get("sources", []))}</p></details></div></li>')


def mini_block(h, rows, rel, cls='ev-mini'):
    """A short linked list on a detail page (events here, itineraries that stop here): rows are (path, title, small line)."""
    if not rows:
        return ''
    li = ''.join(f'<li><a href="{rel}{p}"><b>{esc(t)}</b><small>{esc(sm)}</small></a></li>' for p, t, sm in rows)
    return f'<section class="facts"><h2>{esc(h)}</h2><ul class="{cls}">{li}</ul></section>'


def events_block(events, lang, rel, h=None, cls='ev-mini'):
    return mini_block(h or nav_label('events', lang), [(path_of('event', e, lang), T(e['name'], lang), T(e.get('when'), lang)) for e in events], rel, cls)


def tours_block(tours, lang, rel):
    """The ready-made days out that stop at a place or follow an event."""
    return mini_block(nav_label('itineraries', lang), [(path_of('itinerary', t, lang), T(t['title'], lang), T(t['area'], lang)) for t in tours], rel)


def src_links(sources):
    return ''.join(f'<a href="{esc(s["u"])}" rel="noopener nofollow" target="_blank">{esc(s["t"])}</a>' for s in sources)


def fn_block(x, lang):
    """The First Nations perspective of a place or event, only where a real, sourced one exists."""
    fn = T(x.get('first_nations'), lang)
    if not fn:
        return ''
    src = src_links(x.get('fn_sources', []))
    return f'<aside class="fn"><h2>{esc(L("first_nations", lang))}</h2><p>{fn}</p>{f"<p class=\"fn-src\">{src}</p>" if src else ""}</aside>'


def detail_page(p, lang):
    path = path_of('place', p, lang)
    rel = rel_prefix(path)
    name = T(p['name'], lang)
    typ = type_label(p['type'], lang)
    section = p['section']
    summary = T(p.get('summary'), lang)
    title = site_title(T(UI['detail_title'], lang).format(name=name, type=typ.lower()), lang)
    im = place_img(p['slug'])
    facts = ''.join(f'<li>{T(f, lang)}</li>' for f in p.get('facts', []))
    fn_html = fn_block(p, lang)
    prac = practical_rows(p, lang)
    bucket_btn = f'<a class="btn bucket-btn" href="{rel}{ROUTES["bucket"][lang]}">{esc(L("on_bucket", lang))}</a>' if p.get('bucket') else ''
    gmaps = f'https://www.google.com/maps/dir/?api=1&destination={p["lat"]},{p["lng"]}' if 'lat' in p else ''
    near = ''.join(f'<li><a href="{rel}{path_of('place', q, lang)}">{card_media(place_img(q["slug"]), T(q["name"], lang), rel)}<span><b>{esc(T(q["name"], lang))}</b><small>{esc(type_label(q["type"], lang))} · {esc(q.get("suburb", ""))}</small></span></a></li>' for q in nearby(p))
    kind = f'<p class="kind">{esc(typ)}{(" · " + str(p["year"])) if p.get("year") else ""}{(" · " + esc(L("free", lang))) if is_free(p) else ""}</p>'
    actions = (f'<p class="where">{suburb_links(p, lang, rel)} · {esc(region_label(p.get("region", "brisbane"), lang))}</p>'
               f'<div class="actions">{bucket_btn}<a class="btn ghost" href="{rel}{ROUTES["map"][lang]}#{esc(p["slug"])}">{esc(L("on_map", lang))}</a>'
               + (f'<a class="btn ghost" href="{gmaps}" rel="noopener" target="_blank">{esc(L("directions", lang))}</a>' if gmaps else '') + '</div>')
    ld_type = {'places': 'TouristAttraction', 'parks': 'Park', 'beaches': 'Beach', 'lookouts': 'TouristAttraction', 'museums': 'Museum', 'art': 'TouristAttraction', 'dining': 'FoodEstablishment', 'shopping': 'ShoppingCenter', 'sport': 'SportsActivityLocation', 'entertainment': 'EntertainmentBusiness'}.get(section, 'Place')
    ld_type = {'gallery': 'ArtGallery', 'library': 'Library', 'theatre': 'PerformingArtsTheater'}.get(p['type'], ld_type)
    ld = {'@context': 'https://schema.org', '@type': ld_type, 'name': name, 'description': summary, 'url': BASE + path,
          'address': {'@type': 'PostalAddress', 'addressLocality': p.get('suburb', 'Brisbane'), 'addressRegion': 'QLD', 'addressCountry': 'AU'}}
    if 'lat' in p:
        ld['geo'] = geo_ld(p)
    if im:
        ld['image'] = BASE + im['src']
    same = [x for x in [(p.get('practical') or {}).get('website')] + [s['u'] for s in p.get('sources', []) if 'wikipedia.org' in s['u']][:1] if x]
    if same:
        ld['sameAs'] = same
    body = (page_head(lang, path, section, esc(name), esc(summary), actions, name, kind)
            + f'''<div class="wrap detail-grid">
  <div class="detail-main">
    {figure(im, name, rel, lang, 'fig hero-fig', True)}
    <section class="body">{paras(p.get('desc'), lang)}</section>
    {f'<section class="facts"><h2>{esc(L("facts", lang))}</h2><ul>{facts}</ul></section>' if facts else ''}
    {events_block(EVENTS_AT.get(p['slug'], []), lang, rel)}
    {tours_block(tours_at('place', p['slug']), lang, rel)}
    {fn_html}
    {sources_block(p.get('sources'), lang)}
    {checked_line(p.get('checked', TODAY), lang)}
  </div>
  <aside class="detail-side">
    {f'<div class="minimap" id="minimap" data-lat="{p["lat"]}" data-lng="{p["lng"]}" data-name="{esc(name)}" data-dir="1"></div>' if 'lat' in p else ''}
    {f'<section class="prac"><h2>{esc(L("practical", lang))}</h2>{prac}</section>' if prac else ''}
    {f'<section class="nearby"><h2>{esc(L("nearby", lang))}</h2><ul>{near}</ul></section>' if near else ''}
  </aside>
</div>''')
    page(lang, path, section, title, summary, body, ld, LEAFLET if 'lat' in p else '', (BASE + im['src']) if im else None)


def map_page(lang):
    key = 'map'
    path = ROUTES[key][lang]
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    sec_chips = ''.join(f'<button type="button" class="on" data-section="{s}"><i class="dot {s}"></i>{esc(nav_label(s, lang))}</button>' for s in SECTIONS + ['skate', 'dogs'])
    body = (page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc), f'<div class="chips map-chips" role="group">{sec_chips}</div>')
            + '<section class="wrap map-wrap"><div id="map" class="bigmap" role="application" aria-label="Map"></div></section>')
    page(lang, path, key, title, desc, body, None, LEAFLET_CLUSTER)


def bucket_items():
    items = [p for p in PLACES if p.get('bucket')]
    items.sort(key=lambda p: (SECTIONS.index(p['section']), p.get('bucket_order', 99), T(p['name'], 'en')))
    return items


def bucket_lists(lang):
    """The printable lists: the essentials (the curated bucket lines) and one list per To Do section (every place, by type)."""
    ess = bucket_items()
    groups = [(nav_label(s, lang), [(T(p['bucket'], lang), T(p['name'], lang)) for p in ess if p['section'] == s]) for s in SECTIONS]
    lists = [('essentials', L('bl_essentials', lang), [g for g in groups if g[1]], 2)]
    for s in SECTIONS:
        by = {}
        for p in sec_items(s):
            by.setdefault(p['type'], []).append(p)
        groups = [(type_label(t, lang), sorted([(T(p['name'], lang), p.get('suburb', '')) for p in ps], key=lambda x: _slug(x[0])))
                  for t, ps in sorted(by.items(), key=lambda kv: (-len(kv[1]), type_label(kv[0], lang)))]
        lists.append((s, nav_label(s, lang), groups, 3))
    return lists


def bucket_page(lang):
    """Bucket list generator: pick a list (the essentials or one To Do section), then print it or save it as a PDF or an image.
    Every list is in the HTML, so the page works as a plain printable page too; the script only switches lists and draws the image."""
    key = 'bucket'
    path = ROUTES[key][lang]
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    lists = bucket_lists(lang)
    chips_, sheets = [], []
    for i, (k, name, groups, cols) in enumerate(lists):
        n = sum(len(g[1]) for g in groups)
        chips_.append(f'<button type="button" class="{"on" if i == 0 else ""}" data-bl-list="{k}" aria-pressed="{"true" if i == 0 else "false"}">{esc(name)} <b>{n}</b></button>')
        gs = ''.join(f'<section class="bl-group"><h4>{esc(h)}</h4><ul>'
                     + ''.join(f'<li><i class="bl-box"></i><span><b>{esc(t)}</b>{f"<small>{esc(sub)}</small>" if sub else ""}</span></li>' for t, sub in its)
                     + '</ul></section>' for h, its in groups)
        sheets.append(f'<article class="bl-sheet" data-bl-sheet="{k}" data-cols="{cols}"{"" if i == 0 else " hidden"}>'
                      f'<header class="bl-head"><p class="bl-brand">{LOGO_SVG}<b>Brisbanised</b></p>'
                      f'<p class="bl-kicker">{esc(L("bl_title", lang))}</p><h3>{esc(name)}</h3>'
                      f'<p class="bl-count">{esc(L("bl_items", lang).replace("{n}", str(n)))}</p>'
                      f'<p class="bl-fill"><span>{esc(L("bl_name", lang))}</span><i></i><span>{esc(L("bl_start", lang))}</span><i class="short"></i></p></header>'
                      f'<div class="bl-cols bl-c{cols}">{gs}</div>'
                      f'<footer class="bl-foot"><span>brisbanised.com</span><span>{esc(L("bl_foot", lang))}</span></footer></article>')
    body = (page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc))
            + f'<section class="wrap block bl-gen" data-bl>'
            + f'<div class="bl-step"><h2 class="line-h">{esc(L("bl_choose", lang))}</h2><div class="chips bl-lists" role="group" aria-label="{esc(L("bl_choose", lang))}">{"".join(chips_)}</div></div>'
            + f'<div class="bl-step"><h2 class="line-h">{esc(L("bl_generate", lang))}</h2><div class="actions">'
            + f'<button type="button" class="btn" data-bl-print>{esc(L("bl_print", lang))}</button>'
            + f'<button type="button" class="btn ghost" data-bl-image>{esc(L("bl_image", lang))}</button></div>'
            + f'<p class="note small">{esc(L("bl_tip", lang))}</p></div>'
            + f'<h2 class="line-h bl-prev-h">{esc(L("bl_preview", lang))}</h2><div class="bl-stage">{"".join(sheets)}</div></section>')
    ess = bucket_items()
    ld = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': title, 'url': BASE + path, 'numberOfItems': len(ess),
          'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': T(p['bucket'], lang), 'url': BASE + path_of('place', p, lang)} for i, p in enumerate(ess)]}
    page(lang, path, key, title, desc, body, ld)


# ---------------------------------------------------------------- events -----

def event_img(e):
    im = media_img(e.get('image'))
    if im:
        return im
    vp = PLACE_BY_SLUG.get(e.get('venue_slug', ''))
    return place_img(vp['slug']) if vp else None


def event_card(e, lang, path, anchor=True):
    """anchor=False leaves the id out: an event listed in several months keeps its id on the first card only."""
    rel = rel_prefix(path)
    name = T(e['name'], lang)
    since = f'<span class="yr">{esc(L("since", lang))} {e["since"]}</span>' if e.get('since') else ''
    return (f'<article class="card event"{f" id=\"{esc(e['slug'])}\"" if anchor else ""} data-name="{esc(name.lower())}">'
            f'<a href="{rel}{path_of('event', e, lang)}">{card_media(event_img(e), name, rel)}<div class="card-body">'
            f'<div class="card-top"><span class="typ">{esc(T(e.get("kind"), lang))}</span>{since}</div>'
            f'<h3>{esc(name)}</h3><p class="when">{esc(T(e.get("when"), lang))}</p>'
            f'<p class="sum">{esc(T(e.get("summary"), lang))}</p></div></a></article>')


def calendar_page(lang):
    """City calendar: public holidays, school holidays, special days, dated events, kerbside weeks and the month's festivals,
    drawn in the browser from data.js (B.cal) so 'today' is always Brisbane's today."""
    key = 'calendar'
    path = ROUTES[key][lang]
    rel = rel_prefix(path)
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    cats = [('holiday', L('cal_holiday', lang)), ('school', L('cal_school', lang)), ('special', L('cal_special', lang)),
            ('event', L('cal_event', lang)), ('kerb', L('cal_kerb', lang)), ('city', L('cal_city', lang))]
    present = {e['cat'] for e in CAL.get('entries', [])} | {'kerb'}
    chips_ = ''.join(f'<button type="button" class="on" data-cat="{c}" aria-pressed="true"><i class="cal-dot c-{c}"></i>{esc(t)}</button>' for c, t in cats if c in present)
    srcs = [x for e in CAL.get('entries', []) for x in e.get('sources', [])] + (CAL.get('sources') or [])
    srcs.append({'t': KERB['source'], 'u': KERB['source_url']})
    body = (page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc))
            + f'<section class="wrap block cal" data-cal>'
            + f'<div class="chips cal-cats" role="group" aria-label="{esc(L("cal_show", lang))}">{chips_}</div>'
            + f'<div class="cal-bar"><button type="button" class="btn small ghost" data-cal-prev aria-label="{esc(L("cal_prev", lang))}">←</button>'
            + f'<h2 data-cal-title>…</h2><button type="button" class="btn small ghost" data-cal-next aria-label="{esc(L("cal_next", lang))}">→</button>'
            + f'<button type="button" class="btn small" data-cal-today>{esc(L("cal_today", lang))}</button></div>'
            + f'<div class="cal-grid" data-cal-grid></div>'
            + f'<div class="cal-day" data-cal-day hidden></div>'
            + f'<div class="cal-month"><h3 data-cal-mh></h3><ul class="cal-agenda" data-cal-agenda></ul>'
            + f'<div data-cal-fest></div></div>'
            + f'<p class="note small">{esc(L("cal_note", lang))} <a href="{rel}{ROUTES["events"][lang]}">{esc(nav_label("events", lang))} →</a> · '
            + f'<a href="{rel}{ROUTES["waste"][lang]}#kerbside">{esc(nav_label("waste", lang))} →</a></p></section>'
            + f'<section class="wrap article">{sources_block(srcs, lang)}{checked_line(CAL.get("checked", TODAY), lang)}</section>')
    ld = {'@context': 'https://schema.org', '@type': 'WebPage', 'name': title, 'description': desc, 'url': BASE + path, 'inLanguage': HTML_LANG[lang]}
    page(lang, path, key, title, desc, body, ld)


def cal_data():
    """Calendar data for data.js: dated entries, kerbside weeks (Brisbane City Council) and links."""
    ent = []
    for e in CAL.get('entries', []):
        ev = EVENT_BY_SLUG.get(e.get('event_slug', ''))
        mj = next((m for m in MAJOR_LIST if m['slug'] == e.get('major_slug')), None)
        ent.append({'c': e['cat'], 's': e['start'], 'e': e.get('end') or e['start'], 't': e['title'], 'n': e.get('note'),
                    'x': e.get('status') == 'expected', 'u': {lg: path_of('event', ev, lg) for lg in LANGS} if ev else ({lg: path_of('major', mj, lg) for lg in LANGS} if mj else None)})
    wk = {}
    for r in KERB['rows']:
        w = wk.setdefault(r['week'], {'w': r['week'], 'o': r['items_out'], 'c': r['collection'], 'subs': []})
        w['subs'].append(re.sub(r"\bMc(\w)", lambda m: 'Mc' + m.group(1).upper(), r['suburb'].title().replace("'S", "'s")))
    kerb = sorted(wk.values(), key=lambda w: w['o'])
    return {'entries': ent, 'kerb': kerb, 'kerb_u': {lg: ROUTES['waste'][lg] + '#kerbside' for lg in LANGS}}


def events_page(lang):
    key = 'events'
    path = ROUTES[key][lang]
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    months = UI['months'][lang]
    by = {m: [e for e in EVENTS if m in (e.get('months') or [])] for m in range(1, 13)}
    var = [e for e in EVENTS if not e.get('months')]
    out = []
    for m in range(1, 13):
        if by[m]:
            out.append(f'<section class="month" id="m{m}" data-month="{m}"><h2>{esc(months[m - 1])}</h2><div class="grid cards">{"".join(event_card(e, lang, path, min(e["months"]) == m) for e in by[m])}</div></section>')
    if var:
        out.append(f'<section class="month" id="m0"><h2>{esc(L("year_round", lang))}</h2><div class="grid cards">{"".join(event_card(e, lang, path) for e in var)}</div></section>')
    jump = ''.join(f'<a href="#m{m}">{esc(UI["months_short"][lang][m - 1])}</a>' for m in range(1, 13) if by[m])
    if MAJOR_LIST:
        jump += f'<a href="#major">{esc(L("major_h", lang))}</a>'
    ld = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': title, 'url': BASE + path,
          'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': T(e['name'], lang), 'url': BASE + path_of('event', e, lang)} for i, e in enumerate(EVENTS)]}
    cal_btn = f'<p class="cal-cta"><a class="btn" href="{rel_prefix(path)}{ROUTES["calendar"][lang]}">{esc(L("cal_cta", lang))} →</a></p>'
    body = (page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc), f'<nav class="jump" aria-label="Months">{jump}</nav>' + cal_btn)
            + f'<div class="wrap events">{"".join(out)}</div>' + major_block(lang, path) + f'<p class="wrap note">{esc(L("excluded_note", lang))}</p>')
    page(lang, path, key, title, desc, body, ld)


def major_img(m):
    im = media_img(m.get('image'))
    if im:
        return im
    for v in m.get('venues', []):
        vp = PLACE_BY_SLUG.get(v.get('slug', ''))
        if vp and place_img(vp['slug']):
            return place_img(vp['slug'])
    return None


def major_card(m, lang, path):
    rel = rel_prefix(path)
    name = T(m['name'], lang)
    up = f'<span class="free">{esc(L("upcoming", lang))}</span>' if m.get('upcoming') else ''
    return (f'<article class="card event major" id="{esc(m["slug"])}" data-name="{esc(name.lower())}">'
            f'<a href="{rel}{path_of('major', m, lang)}">{card_media(major_img(m), name, rel)}<div class="card-body">'
            f'<div class="card-top"><span class="typ">{esc(T(UI["major_kinds"].get(m.get("kind"), {"en": ""}), lang))}</span>{up}</div>'
            f'<h3>{esc(name)}<span class="yr">{m.get("year", "")}</span></h3><p class="when">{esc(T(m.get("dates"), lang))}</p>'
            f'<p class="sum">{esc(T(m.get("summary"), lang))}</p></div></a></article>')


def major_block(lang, path):
    if not MAJOR_LIST:
        return ''
    return (f'<section class="wrap block major-events" id="major"><h2 class="line-h">{esc(L("major_h", lang))}</h2>{paras(MAJOR.get("intro"), lang)}'
            f'<div class="grid cards">{"".join(major_card(m, lang, path) for m in MAJOR_LIST)}</div></section>')


def venue_node(name, vp=None):
    """A schema.org Place for an event's venue; the venue's own page, when there is one, gives the suburb and the point."""
    loc = {'@type': 'Place', 'name': name, 'address': {'@type': 'PostalAddress', 'addressLocality': (vp or {}).get('suburb') or 'Brisbane',
                                                       'addressRegion': 'QLD', 'addressCountry': 'AU'}}
    if vp:
        loc['geo'] = geo_ld(vp)
    return loc


def event_ld(name, desc, url, image, location, runs, lang, about=None):
    """Structured data for an event page. Search Console treats every schema.org Event as one dated happening and flags
    any without a startDate, so an Event is written only for a dated run: the next ones in calendar.json, or the
    "editions" given in the data (start, end, optional name). A page with no dated run is described as a WebPage about
    the event instead."""
    out = []
    for r in runs:
        ev = {'@context': 'https://schema.org', '@type': 'Event', 'name': T(r.get('name'), lang) or name, 'description': desc, 'url': url,
              'startDate': r['start'], 'endDate': r.get('end') or r['start'], 'eventStatus': 'https://schema.org/EventScheduled',
              'eventAttendanceMode': 'https://schema.org/OfflineEventAttendanceMode', 'location': location}
        if image:
            ev['image'] = image
        if about:
            ev['sameAs'] = about
        out.append(ev)
    if out:
        return out
    thing = {'@type': 'Thing', 'name': name}
    if about:
        thing['sameAs'] = about
    return {'@context': 'https://schema.org', '@type': 'WebPage', 'name': name, 'description': desc, 'url': url, 'about': thing}


def event_runs(key, slug, editions=None):
    """The dated runs of an event: its own editions, then the calendar's entries for it that have not ended."""
    cal = [{'name': c.get('title'), 'start': c['start'], 'end': c.get('end')} for c in CAL.get('entries', [])
           if c.get(key) == slug and (c.get('end') or c['start']) >= TODAY]
    return list(editions or []) + sorted(cal, key=lambda r: r['start'])[:6]


def major_page(m, lang):
    path = path_of('major', m, lang)
    rel = rel_prefix(path)
    name = T(m['name'], lang)
    summary = T(m.get('summary'), lang)
    im = major_img(m)
    venues = []
    for v in m.get('venues', []):
        vp = PLACE_BY_SLUG.get(v.get('slug', ''))
        venues.append(f'<a href="{rel}{path_of('place', vp, lang)}">{esc(v["name"])}</a>' if vp else esc(v['name']))
    info = ''.join(x for x in [
        f'<div><dt>{esc(L("when", lang))}</dt><dd>{esc(T(m.get("dates"), lang))}</dd></div>',
        f'<div><dt>{esc(L("where", lang))}</dt><dd>{", ".join(venues)}</dd></div>' if venues else '',
        f'<div><dt>{esc(L("website", lang))}</dt><dd><a href="{esc(m["website"])}" rel="noopener nofollow" target="_blank">{esc(host_of(m["website"]))}</a></dd></div>' if m.get('website') else '',
    ])
    facts = ''.join(f'<li>{T(f, lang)}</li>' for f in m.get('facts', []))
    legacy = ''.join(f'<li>{T(f, lang)}</li>' for f in m.get('legacy', []))
    others = [x for x in MAJOR_LIST if x is not m]
    others.sort(key=lambda x: abs(x.get('year', 0) - m.get('year', 0)))
    related = ''.join(major_card(x, lang, path) for x in others[:4])
    kind = f'<p class="kind">{esc(L("major_h", lang))} · {m.get("year", "")}</p>'
    locs = [venue_node(v['name'], PLACE_BY_SLUG.get(v.get('slug', ''))) for v in m.get('venues', [])] or [venue_node('Brisbane')]
    ld = event_ld(name, summary, BASE + path, (BASE + im['src']) if im else None, locs if len(locs) > 1 else locs[0],
                  event_runs('major_slug', m['slug'], m.get('editions')), lang, m.get('wiki'))
    body = (page_head(lang, path, 'events', esc(name), esc(summary), f'<dl class="ev-info">{info}</dl>', name, kind)
            + f'''<div class="wrap detail-grid">
  <div class="detail-main">
    {figure(im, name, rel, lang, 'fig hero-fig', True)}
    <section class="body">{paras(m.get('desc'), lang)}</section>
    {f'<section class="facts"><h2>{esc(L("facts", lang))}</h2><ul>{facts}</ul></section>' if facts else ''}
    {f'<section class="facts"><h2>{esc(L("legacy", lang))}</h2><ul>{legacy}</ul></section>' if legacy else ''}
    {fn_block(m, lang)}
    {sources_block((m.get('sources') or []) + (m.get('fn_sources') or []), lang)}
    {checked_line(MAJOR.get('checked', TODAY), lang)}
  </div>
  <aside class="detail-side">{widgets(lang, path)}</aside>
</div>
{f'<section class="wrap block"><h2 class="line-h">{esc(L("major_more", lang))}</h2><div class="grid cards">{related}</div></section>' if related else ''}''')
    page(lang, path, 'events', site_title(name, lang), summary, body, ld, '', (BASE + im['src']) if im else None)


def event_page(e, lang):
    path = path_of('event', e, lang)
    rel = rel_prefix(path)
    name = T(e['name'], lang)
    summary = T(e.get('summary'), lang)
    im = event_img(e)
    vp = PLACE_BY_SLUG.get(e.get('venue_slug', ''))
    venue = T(e.get('venue'), lang)
    venue_html = (f'<a href="{rel}{path_of('place', vp, lang)}">{esc(venue)}</a>' if vp else esc(venue)) if venue else ''
    info = ''.join(x for x in [
        f'<div><dt>{esc(L("when", lang))}</dt><dd>{esc(T(e.get("when"), lang))}</dd></div>',
        f'<div><dt>{esc(L("where", lang))}</dt><dd>{venue_html}</dd></div>' if venue_html else '',
        f'<div><dt>{esc(L("since", lang))}</dt><dd>{e["since"]}</dd></div>' if e.get('since') else '',
        f'<div><dt>{esc(L("website", lang))}</dt><dd><a href="{esc(e["website"])}" rel="noopener nofollow" target="_blank">{esc(host_of(e["website"]))}</a></dd></div>' if e.get('website') else '',
    ])
    facts = ''.join(f'<li>{T(f, lang)}</li>' for f in e.get('facts', []))
    fn_html = fn_block(e, lang)
    ms = e.get('months') or []
    rel_ev = [x for x in EVENTS if x['slug'] != e['slug'] and ms and set(ms) & set(x.get('months') or [])][:4]
    related = ''.join(event_card(x, lang, path) for x in rel_ev)
    kind = f'<p class="kind">{esc(T(e.get("kind"), lang))}</p>'
    ld = event_ld(name, summary, BASE + path, (BASE + im['src']) if im else None, venue_node(venue or 'Brisbane', vp),
                  event_runs('event_slug', e['slug'], e.get('editions')), lang, e.get('website'))
    body = (page_head(lang, path, 'events', esc(name), esc(summary), f'<dl class="ev-info">{info}</dl>', name, kind)
            + f'''<div class="wrap detail-grid">
  <div class="detail-main">
    {figure(im, venue or name, rel, lang, 'fig hero-fig', True)}
    <section class="body">{paras(e.get('desc'), lang)}</section>
    {f'<section class="facts"><h2>{esc(L("facts", lang))}</h2><ul>{facts}</ul></section>' if facts else ''}
    {tours_block(tours_at('event', e['slug']), lang, rel)}
    {fn_html}
    {sources_block((e.get('sources') or []) + (e.get('fn_sources') or []), lang)}
    {checked_line(e.get('checked', TODAY), lang)}
  </div>
  <aside class="detail-side">{widgets(lang, path)}</aside>
</div>
{f'<section class="wrap block"><h2 class="line-h">{esc(L("more_events", lang))} {esc(UI["months"][lang][ms[0] - 1])}</h2><div class="grid cards">{related}</div></section>' if related else ''}''')
    page(lang, path, 'events', site_title(name, lang), summary, body, ld, '', (BASE + im['src']) if im else None)


# ================================================================ To Know =====

def history_page(lang):
    """The history of Brisbane as a story in chapters (history.json "chapters", each starting at a year), each chapter a run of timeline entries."""
    key = 'history'
    path = ROUTES[key][lang]
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    H_ = ARTICLES['history']
    chapters = sorted(H_.get('chapters') or [{'id': 'all', 'from': -99999, 'title': {'en': '', 'pt': ''}}], key=lambda c: c['from'])

    def entry(t):
        return tl_item(t, f'y{t["year"]}', lang)
    body, toc = '', []
    for i, c in enumerate(chapters):
        end = chapters[i + 1]['from'] if i + 1 < len(chapters) else 10 ** 6
        items = [t for t in TIMELINE if c['from'] <= t['year'] < end]
        if not items:
            continue
        span = (year_label(items[0], lang) if items[0]['year'] < 0 else str(items[0]['year'])) + (f"–{items[-1]['year']}" if len(items) > 1 else '')
        if T(c['title'], lang):
            body += (f'<section class="tl-ch" id="ch-{c["id"]}"><p class="tl-ch-n">{esc(L("chapter", lang))} {i + 1} · {esc(span)}</p>'
                     f'<h2>{esc(T(c["title"], lang))}</h2>{paras(c.get("lede"), lang)}</section>')
            toc.append((f'ch-{c["id"]}', f'<b>{i + 1}</b> {esc(T(c["title"], lang))}', 'toc-tl'))
        body += f'<ol class="timeline">{"".join(entry(t) for t in items)}</ol>'
    main = paras(H_['intro'], lang) + body + sources_block(H_['sources'], lang)
    ld = {'@context': 'https://schema.org', '@type': 'Article', 'headline': title, 'url': BASE + path, 'about': {'@type': 'City', 'name': 'Brisbane'}, 'inLanguage': HTML_LANG[lang]}
    page(lang, path, key, title, desc, page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc)) + doc_layout(lang, path, toc, main), ld)


_PT_DATE = {'Jan': 'jan.', 'Feb': 'fev.', 'Mar': 'mar.', 'Apr': 'abr.', 'May': 'maio', 'June': 'jun.', 'July': 'jul.', 'Aug': 'ago.',
            'Sept': 'set.', 'Oct': 'out.', 'Nov': 'nov.', 'Dec': 'dez.', 'Before': 'Antes de'}


def year_label(t, lang):
    """A timeline entry's date label ('label', else the year); the English month words become Portuguese on PT pages."""
    s = str(t.get('label') or t['year'])
    if lang == 'pt':
        s = re.sub(r'(?<![A-Za-z])(' + '|'.join(_PT_DATE) + r')(?![A-Za-z])', lambda m: _PT_DATE[m.group(1)], s).replace(' & ', ' e ')
    return s


def tl_ids(entries):
    """Anchor id per entry: y<year>, with -2, -3... when a year repeats."""
    seen, out = {}, []
    for e in entries:
        y = str(e['year'])
        seen[y] = seen.get(y, 0) + 1
        out.append(f'y{y}' + (f'-{seen[y]}' if seen[y] > 1 else ''))
    return out


def tl_link(lk, lang, rel):
    """An entry's 'more' link: {'route': key, 'hash': ...} for a page, or {'kind': ..., 'slug': ...} for an item page."""
    if not lk:
        return ''
    if lk.get('route'):
        href, label = ROUTES[lk['route']][lang] + (f"#{lk['hash']}" if lk.get('hash') else ''), nav_label(lk['route'], lang)
    else:
        x = next((i for i in ITEMS[lk['kind']] if i.get('slug') == lk['slug']), None)
        if not x:
            print(f"  ! timeline link not found: {lk}")
            return ''
        href, label = path_of(lk['kind'], x, lang), T(x.get('name') or x.get('title'), lang)
    if lk.get('label'):
        label = T(lk['label'], lang)
    return f'<p class="tl-more"><a href="{rel}{href}">{esc(L("more", lang))}: {esc(label)} →</a></p>'


def tl_span(th):
    ys = [e['year'] for e in th['entries']]
    return (f"{min(ys)}–{max(ys)}" if min(ys) != max(ys) else str(ys[0])) if ys else ''


def tl_card(th, lang, path):
    rel = rel_prefix(path)
    return (f'<a class="tlx-card" href="{rel}{path_of("timeline", th, lang)}"><span class="tlx-span">{esc(tl_span(th))}</span>'
            f'<h3>{esc(T(th["name"], lang))}</h3><p>{esc(T(th["lede"], lang))}</p>'
            f'<span class="tlx-n">{len(th["entries"])} {esc(L("tl_n", lang))} →</span></a>')


def timelines_page(lang):
    """The hub: one card per themed timeline."""
    key = 'timelines'
    path = ROUTES[key][lang]
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    rel = rel_prefix(path)
    hist = f'<p class="tlx-hist"><a href="{rel}{ROUTES["history"][lang]}">{esc(nav_label("history", lang))} →</a></p>'
    main = (f'<div class="wrap tlx-page">{paras(TIMELINES.get("intro"), lang)}{hist}'
            f'<h2 class="vh">{esc(L("h_themes", lang))}</h2><div class="tlx-grid">{"".join(tl_card(th, lang, path) for th in TL_THEMES)}</div>{checked_line(TIMELINES.get("checked", TODAY), lang)}</div>')
    page(lang, path, key, title, desc, page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc)) + main)


def timeline_theme_page(th, lang):
    """One themed timeline: what gets in, then short dated entries, each with sources and a link to the page that tells more."""
    key = 'timelines'
    path = path_of('timeline', th, lang)
    rel = rel_prefix(path)
    name = T(th['name'], lang)
    title, desc = site_title(T(th.get('seo') or th['name'], lang), lang), T(th['lede'], lang)
    items = ''
    for e, i in zip(th['entries'], tl_ids(th['entries'])):
        items += tl_item(e, i, lang, tl_link(e.get('link'), lang, rel))
    crit = f'<aside class="tlx-crit"><strong>{esc(L("tl_crit", lang))}</strong>{paras(th.get("criterion"), lang)}</aside>' if th.get('criterion') else ''
    others = [x for x in TL_THEMES if x is not th]
    more = (f'<section class="tlx-more"><h2 class="line-h">{esc(L("tl_other", lang))}</h2><div class="tlx-grid">{"".join(tl_card(x, lang, path) for x in others)}</div></section>' if others else '')
    back = f'<p class="tlx-hist"><a href="{rel}{ROUTES[key][lang]}">← {esc(L("tl_all", lang))}</a></p>'
    main = (f'<div class="wrap tlx-page">{paras(th.get("intro"), lang)}{crit}<h2 class="vh">{esc(L("h_entries", lang))}</h2><ol class="timeline">{items}</ol>'
            f'{sources_block(th.get("sources"), lang)}{checked_line(th.get("checked") or TIMELINES.get("checked", TODAY), lang)}{back}{more}</div>')
    kicker = f'{L("tl_kind", lang)} · {tl_span(th)}'
    ld = {'@context': 'https://schema.org', '@type': 'Article', 'headline': name, 'url': BASE + path, 'about': {'@type': 'City', 'name': 'Brisbane'}, 'inLanguage': HTML_LANG[lang]}
    page(lang, path, key, title, desc, page_head(lang, path, key, esc(name), esc(desc), last=name, kicker=f'<p class="kind">{esc(kicker)}</p>') + main, ld)


def climate_table(lang):
    c = ARTICLES['climate'].get('table')
    if not c:
        return ''
    rows = ''.join(f'<tr><th scope="row">{esc(UI["months"][lang][i])}</th><td>{r["max"]}</td><td>{r["min"]}</td><td>{r["rain"]}</td><td>{r["days"]}</td></tr>' for i, r in enumerate(c['rows']))
    return (f'<div class="tbl-wrap"><table class="climate"><caption>{esc(T(c.get("caption"), lang))}</caption><thead><tr>'
            f'<th>{esc(L("table_month", lang))}</th><th>{esc(L("table_max", lang))}</th><th>{esc(L("table_min", lang))}</th><th>{esc(L("table_rain", lang))}</th><th>{esc(L("table_days", lang))}</th>'
            f'</tr></thead><tbody>{rows}</tbody></table></div>')


KERB_L = {
    'now': {'en': 'Happening this week', 'pt': 'Acontecendo esta semana'},
    'next': {'en': 'Coming up next', 'pt': 'A próxima'},
    'none_left': {'en': 'No more dates this financial year', 'pt': 'Não há mais datas neste ano fiscal'},
    'week': {'en': 'Week', 'pt': 'Semana'},
    'out_on': {'en': 'Items go out on', 'pt': 'Os itens vão para a calçada em'},
    'col_from': {'en': 'Collection week starts', 'pt': 'A semana de coleta começa em'},
    'following': {'en': 'After that:', 'pt': 'Depois:'},
    'search_t': {'en': 'When is it in my suburb?', 'pt': 'Quando é no meu bairro?'},
    'search_ph': {'en': 'Type your suburb, e.g. Paddington', 'pt': 'Digite seu bairro, ex.: Paddington'},
    'not_found': {'en': 'That suburb is not on the Brisbane City Council calendar. Logan, Ipswich, Moreton Bay and Redland run their own services (see below).',
                  'pt': 'Esse bairro não está no calendário do Brisbane City Council. Logan, Ipswich, Moreton Bay e Redland têm serviços próprios (veja abaixo).'},
    'out': {'en': 'Items out', 'pt': 'Itens na calçada'},
    'col': {'en': 'Collection from', 'pt': 'Coleta a partir de'},
    'today': {'en': 'today', 'pt': 'hoje'},
    'tomorrow': {'en': 'tomorrow', 'pt': 'amanhã'},
    'in_days': {'en': 'in {d} days', 'pt': 'em {d} dias'},
    'ics': {'en': 'Add to calendar', 'pt': 'Adicionar à agenda'},
    'official': {'en': 'Official calendar', 'pt': 'Calendário oficial'},
    'suburb_page': {'en': 'Suburb page', 'pt': 'Página do bairro'},
    'map_t': {'en': 'This year on the map', 'pt': 'O ano no mapa'},
    'map_d': {'en': 'Each dot is a suburb in the Brisbane City Council area. Tap one to see its dates.',
              'pt': 'Cada ponto é um bairro da área do Brisbane City Council. Toque num ponto para ver as datas.'},
    'st_now': {'en': 'This week', 'pt': 'Esta semana'},
    'st_soon': {'en': 'Next 4 weeks', 'pt': 'Próximas 4 semanas'},
    'st_later': {'en': 'Later this year', 'pt': 'Mais para a frente'},
    'st_past': {'en': 'Already done', 'pt': 'Já passou'},
    'cal_t': {'en': 'The full calendar', 'pt': 'O calendário completo'},
    'cal_d': {'en': 'Dates for the current financial year (July to June). "Out" is the weekend when items go on the footpath. Dates can change because of weather or operational needs, so check the council\'s calendar before heading out.',
              'pt': 'Datas do ano fiscal atual (julho a junho). "Calçada" é o fim de semana em que os itens vão para a rua. As datas podem mudar por causa do tempo ou da operação, então confira o calendário da prefeitura antes de sair.'},
    'wk_out': {'en': 'out', 'pt': 'calçada'},
    'wk_col': {'en': 'collection', 'pt': 'coleta'},
    'live': {'en': 'Live data from Brisbane City Council', 'pt': 'Dados ao vivo do Brisbane City Council'},
    'snap': {'en': 'Saved copy of the council calendar from', 'pt': 'Cópia salva do calendário da prefeitura de'},
    'loading': {'en': 'Loading the calendar…', 'pt': 'Carregando o calendário…'},
    'src': {'en': 'Source', 'pt': 'Fonte'},
    'src_area': {'en': 'This calendar covers the Brisbane City Council area only.', 'pt': 'Este calendário cobre só a área do Brisbane City Council.'},
}


def path_of_article(a, lang):
    for k, v in ARTICLES.items():
        if v is a and k in ROUTES:
            return ROUTES[k][lang]
    return ''


def kerbside_block(lang, path):
    """Brisbane's kerbside collection: this week / next, suburb search, map by period and the month-by-month calendar."""
    rel = rel_prefix(path)
    K = {k: T(v, lang) for k, v in KERB_L.items()}
    subs = {}
    for r in KERB['rows']:
        loc = loc_named(r['suburb'])
        if loc:
            subs[r['suburb']] = rel + path_of('suburb', loc, lang)
    js = json.dumps({'rows': KERB['rows'], 'api': KERB.get('api'), 'snapshot': KERB.get('snapshot'), 'L': K, 'subs': subs},
                    ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    official = 'https://www.brisbane.qld.gov.au/bins-waste-and-recycling/kerbside-collection/kerbside-collection-calendar'
    return (f'<div class="kerb" data-kerb>'
            f'<div class="kerb-top"><div class="kerb-now"><p class="kn-k" data-kn="k">…</p><p class="kn-t" data-kn="t">{esc(K["loading"])}</p>'
            f'<p class="kn-d" data-kn="d"></p><div class="kn-subs" data-kn="s"></div><p class="kn-n" data-kn="n"></p></div>'
            f'<div class="kerb-search"><h3>{esc(K["search_t"])}</h3><input type="search" list="kerb-list" placeholder="{esc(K["search_ph"])}" aria-label="{esc(K["search_t"])}" autocomplete="off" data-kerb-q>'
            f'<datalist id="kerb-list"></datalist><div class="kerb-res" data-kerb-res hidden></div><p class="kerb-badge" data-kerb-badge><i></i><span></span></p></div></div>'
            f'<h3 class="kerb-h">{esc(K["map_t"])}</h3><p class="small">{esc(K["map_d"])}</p>'
            f'<div class="kerb-map" data-kerb-map role="application" aria-label="{esc(K["map_t"])}"></div>'
            f'<p class="kerb-legend"><span><i class="k-now"></i>{esc(K["st_now"])}</span><span><i class="k-soon"></i>{esc(K["st_soon"])}</span>'
            f'<span><i class="k-later"></i>{esc(K["st_later"])}</span><span><i class="k-past"></i>{esc(K["st_past"])}</span></p>'
            f'<h3 class="kerb-h">{esc(K["cal_t"])}</h3><p class="small">{esc(K["cal_d"])}</p><div class="kerb-months" data-kerb-months></div>'
            f'<p class="note small">{esc(K["src"])}: <a href="{esc(KERB["source_url"])}" rel="noopener" target="_blank">{esc(KERB["source"])}</a> · '
            f'<a href="{official}" rel="noopener" target="_blank">{esc(K["official"])} ↗</a>. {esc(K["src_area"])}</p>'
            f'<script>window.BNE_KERB={js};</script></div>')


def article_sections(a, lang):
    secs, toc = [], []
    for i, s in enumerate(a.get('sections', [])):
        sid = s.get('id') or f's{i + 1}'
        toc.append((sid, esc(T(s['h'], lang)), ''))
        lst = ('<ul class="facts-list">' + ''.join(f'<li>{T(x, lang)}</li>' for x in s['list']) + '</ul>') if s.get('list') else ''
        table = climate_table(lang) if s.get('table') == 'climate' else (kerbside_block(lang, path_of_article(a, lang)) if s.get('widget') == 'kerbside' else '')
        btn = ''
        if s.get('link') and s['link'].get('route') in ROUTES:
            btn = f'<p class="sec-cta"><a class="btn" href="{rel_prefix(path_of_article(a, lang))}{ROUTES[s["link"]["route"]][lang]}">{esc(T(s["link"]["label"], lang))} →</a></p>'
        secs.append(f'<section class="art-sec" id="{sid}"><h2>{esc(T(s["h"], lang))}</h2>{paras(s.get("p"), lang)}{lst}{table}{btn}</section>')
    return secs, toc


def article_page(key, lang, top_html=''):
    a = ARTICLES[key]
    path = ROUTES[key][lang]
    title, desc = page_title(key, lang), T(a.get('lede'), lang)
    secs, toc = article_sections(a, lang)
    main = ''.join(secs) + sources_block(a.get('sources'), lang) + f'{checked_line(a.get("checked", TODAY), lang)}'
    ld = {'@context': 'https://schema.org', '@type': 'Article', 'headline': title, 'description': desc, 'url': BASE + path, 'about': {'@type': 'City', 'name': 'Brisbane'}, 'inLanguage': HTML_LANG[lang]}
    extra = LEAFLET if any(x.get('widget') == 'kerbside' for x in a.get('sections', [])) else ''
    page(lang, path, key, title, desc, page_head(lang, path, key, esc(T(a['title'], lang)), esc(desc)) + top_html + doc_layout(lang, path, toc, main), ld, extra)


def geography_page(lang):
    key = 'geography'
    path = ROUTES[key][lang]
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    lgas = ''
    for g in GEO['lgas']:
        n = len([x for x in GEO['localities'] if x['lga'] == g['key']])
        pop = fmt_int(g['population_2021'], lang) if g.get('population_2021') else ''
        lgas += (f'<article class="card lga"><a href="{rel_prefix(path)}{path_of('council', g, lang)}"><div class="card-body"><div class="card-top"><span class="typ">{esc(L("lga", lang))}</span><span class="yr">{n} {esc(L("localities", lang))}</span></div>'
                 f'<h3>{esc(T(g["name"], lang))}</h3><p class="where">{esc(L("seat", lang))}: {esc(g.get("seat", ""))}{(" · " + esc(L("population", lang)) + ": " + pop) if pop else ""}{(" · " + esc(L("area", lang)) + ": " + str(g["area_km2"]) + " km²") if g.get("area_km2") else ""}</p>'
                 f'<p class="sum">{T(g.get("desc"), lang)}</p></div></a></article>')
    kinds = [k for k in UI['kinds'] if any(x.get('kind') == k for x in GEO['localities'])]
    groups = [chips(lang, 'region', [(g['key'], T(g['name'], lang)) for g in GEO['lgas']], L('lga', lang)),
              chips(lang, 'type', [(k, T(UI['kinds'][k], lang)) for k in kinds], L('kind', lang))]
    rows = ''
    for x in sorted(GEO['localities'], key=lambda x: x['name']):
        g = lga_of(x)
        pop = x.get('population_2021')
        osm = f'https://www.openstreetmap.org/?mlat={x["lat"]}&mlon={x["lng"]}#map=14/{x["lat"]}/{x["lng"]}' if x.get('lat') else ''
        rows += (f'<tr class="card" data-type="{esc(x.get("kind", "suburb"))}" data-region="{esc(x["lga"])}" data-name="{esc(x["name"].lower())}">'
                 f'<td data-v="{esc(x["name"])}"><a class="loc" href="{rel_prefix(path)}{path_of('suburb', x, lang)}"><b>{esc(x["name"])}</b></a>{(" <small>" + esc(L("inner", lang)) + "</small>") if x.get("inner") else ""}</td>'
                 f'<td data-v="{esc(T(g["name"], lang) if g else x["lga"])}">{esc(T(g["name"], lang)) if g else esc(x["lga"])}</td>'
                 f'<td data-v="{esc(T(UI["kinds"].get(x.get("kind", "suburb"), {"en": ""}), lang))}">{esc(T(UI["kinds"].get(x.get("kind", "suburb"), {"en": x.get("kind", "")}), lang))}</td>'
                 f'<td data-v="{esc(x.get("postcode", ""))}">{esc(x.get("postcode", ""))}</td>'
                 f'<td data-v="{pop or 0}" data-n>{fmt_int(pop, lang) if pop else ""}</td>'
                 f'<td>{f"<a href=\"{osm}\" rel=\"noopener\" target=\"_blank\">" + esc(L("on_map", lang)) + "</a>" if osm else ""}</td></tr>')
    heads = [L('localities', lang).capitalize(), L('lga', lang), L('kind', lang), L('postcode', lang), L('population', lang)]
    th = sort_heads(heads, {4}) + '<th></th>'
    cards = ''.join(f'<article class="card nb"><a href="{rel_prefix(path)}{path_of('beyond', n, lang)}"><div class="card-body"><div class="card-top"><span class="typ">{esc(n.get("lga", ""))}</span>'
                    f'<span class="yr">{n.get("distance_km", "")} km {esc(T(n.get("direction"), lang))} · {esc(L("distance", lang))}</span></div>'
                    f'<h3>{esc(n["name"])}</h3><p class="where">{esc(L("population", lang).split("(")[0].strip())}: {fmt_int(int(n["population"]), lang) if n.get("population") else "—"}{(" (" + str(n["population_year"]) + ")") if n.get("population_year") else ""}</p>'
                    f'<p class="sum">{esc(short_text(n.get("desc"), lang))}</p></div></a></article>' for n in NBS)
    nb = (f'<section class="wrap block beyond" id="beyond"><h2 class="line-h">{esc(L("beyond", lang))}</h2>'
          f'<p class="note">{esc(L("beyond_note", lang))}</p>{paras(NEIGHBOURS.get("intro"), lang)}<div class="grid cards">{cards}</div></section>')
    ld = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': title, 'url': BASE + path, 'numberOfItems': len(GEO['localities']),
          'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'item': {'@type': 'Place', 'name': x['name'], 'address': {'@type': 'PostalAddress', 'addressLocality': x['name'], 'postalCode': x.get('postcode', ''), 'addressRegion': 'QLD', 'addressCountry': 'AU'}}} for i, x in enumerate(GEO['localities'])]}
    body = (page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc),
                      f'<nav class="jump"><a href="#lgas">{esc(L("lga", lang))}</a><a href="#all">{esc(L("localities", lang)).capitalize()}</a><a href="#beyond">{esc(L("beyond", lang))}</a></nav>')
            + f'<section class="wrap article geo-intro">{paras(GEO.get("intro"), lang)}</section>'
            + f'<section class="wrap block" id="lgas"><h2 class="vh">{esc(L("h_councils", lang))}</h2><div class="grid cards lgas">{lgas}</div></section>'
            + f'<div class="wrap sec-h" id="all"><h2>{esc(L("localities", lang)).capitalize()}</h2><p class="count"><b data-count>{len(GEO["localities"])}</b> {esc(L("localities", lang))} · {esc(L("sort_hint", lang))}</p></div>'
            + filter_bar(lang, groups)
            + f'<section class="wrap tbl-wrap"><table class="geo sortable" data-cards><thead><tr>{th}</tr></thead><tbody>{rows}</tbody></table></section>'
            + f'<p class="wrap empty" data-empty hidden>{esc(L("no_results", lang))}</p>'
            + nb
            + f'<div class="wrap">{sources_block((GEO.get("sources") or []) + (NEIGHBOURS.get("sources") or []), lang)}{checked_line(GEO.get("checked", TODAY), lang)}</div>')
    page(lang, path, key, title, desc, body, ld)


# ---------------------------------------------------------------- suburbs ----

DIRS8 = {'en': ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'],
         'pt': ['ao norte', 'a nordeste', 'a leste', 'a sudeste', 'ao sul', 'a sudoeste', 'a oeste', 'a noroeste']}


def geo_km(a, b_):
    r = 6371.0
    p1, p2 = math.radians(a['lat']), math.radians(b_['lat'])
    dp, dl = p2 - p1, math.radians(b_['lng'] - a['lng'])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def geo_dir(a, b_, lang):
    """Eight-point direction of b_ seen from a."""
    y = math.sin(math.radians(b_['lng'] - a['lng'])) * math.cos(math.radians(b_['lat']))
    x = (math.cos(math.radians(a['lat'])) * math.sin(math.radians(b_['lat']))
         - math.sin(math.radians(a['lat'])) * math.cos(math.radians(b_['lat'])) * math.cos(math.radians(b_['lng'] - a['lng'])))
    brg = (math.degrees(math.atan2(y, x)) + 360) % 360
    return DIRS8[lang][int((brg + 22.5) // 45) % 8]


def km_txt(d, lang):
    v = round(d) if d >= 10 else round(d, 1)
    s = str(v) if lang == 'en' else str(v).replace('.', ',')
    return f'{s} km'


def ordinal(n, lang):
    if lang == 'pt':
        return f'{n}ª'
    suf = 'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')
    return f'{n}{suf}'


def lga_of(x):
    return next((g for g in GEO['lgas'] if g['key'] == x['lga']), None)


def cbd_point():
    return LOC_BY_NAME.get('brisbane cbd') or {'lat': -27.4679, 'lng': 153.0281}


def loc_named(name):
    """The official locality a free-text suburb name refers to, if any."""
    k = name.lower()
    return LOC_BY_NAME.get(LOC_ALIAS.get(k, k))


def suburb_link(name, lang, rel):
    loc = loc_named(name)
    return f'<a href="{rel}{path_of('suburb', loc, lang)}">{esc(name)}</a>' if loc else esc(name)


def loc_kind(x, lang):
    return T(UI['kinds'].get(x.get('kind', 'suburb'), {'en': ''}), lang)


def council_name(g, lang):
    """Council name without the bracketed translation: "City of Logan (cidade de Logan)" -> "City of Logan"."""
    return re.sub(r'\s*\(.*?\)', '', T(g['name'], lang))


@lru_cache(maxsize=None)
def places_in_loc():
    """Locality slug -> the places in it, in PLACES order."""
    out = {}
    for q in PLACES:
        for x in place_locs(q):
            out.setdefault(x['slug'], []).append(q)
    return out


@lru_cache(maxsize=None)
def near_of(slug):
    """The 10 nearest localities and the 4 nearest places of a locality (both empty without coordinates)."""
    x = next(y for y in LOCS if y['slug'] == slug)
    if not x.get('lat'):
        return [], []
    return (heapq.nsmallest(10, (y for y in LOCS if y is not x and y.get('lat')), key=lambda y: geo_km(x, y)),
            heapq.nsmallest(4, (q for q in PLACES if 'lat' in q), key=lambda q: geo_km(x, q)))


def place_locs(p):
    """Localities a place belongs to, from its free-text suburb field."""
    out = []
    for part in (p.get('suburb') or '').split('/'):
        x = loc_named(part.strip())
        if x and x not in out:
            out.append(x)
    return out


def suburb_links(p, lang, rel):
    """The place's suburb text, with each official locality linked to its page."""
    parts = []
    for part in (p.get('suburb') or '').split('/'):
        parts.append(suburb_link(part.strip(), lang, rel))
    return ' / '.join(parts)


def kind_word(x, lang):
    k = x.get('kind', 'suburb')
    w = {'en': {'suburb': 'a suburb', 'rural': 'a rural locality', 'town': 'a town', 'island': 'an island', 'cbd': 'the city centre'},
         'pt': {'suburb': 'um bairro', 'rural': 'uma localidade rural', 'town': 'uma cidade', 'island': 'uma ilha', 'cbd': 'o centro da cidade'}}
    return w[lang].get(k, w[lang]['suburb'])


def suburb_lede(x, lang):
    g = lga_of(x)
    council = council_name(g, lang) if g else x['lga']
    name = x['name']
    if x.get('kind') == 'cbd':
        s = ({'en': f'{name} is the city centre of Brisbane, in the {council}. Distances on this site are measured from here.',
              'pt': f'{name} é o centro da cidade de Brisbane, na {council}. As distâncias deste site são medidas a partir daqui.'})[lang]
    else:
        where = ''
        if x.get('lat'):
            c = cbd_point()
            d = geo_km(c, x)
            where = ({'en': f', about {km_txt(d, lang)} {geo_dir(c, x, lang)} of the Brisbane CBD in a straight line',
                      'pt': f', a cerca de {km_txt(d, lang)} {geo_dir(c, x, lang)} do centro de Brisbane em linha reta'})[lang]
        s = ({'en': f'{name} is {kind_word(x, lang)} in the {council}{where}.',
              'pt': f'{name} é {kind_word(x, lang)} da {council}{where}.'})[lang]
        if x.get('inner'):
            s += ({'en': ' It is one of the inner-city suburbs around the CBD.', 'pt': ' É um dos bairros centrais em volta do centro.'})[lang]
    pop = x.get('population_2021')
    if pop:
        same = sorted([y for y in LOCS if y['lga'] == x['lga'] and y.get('population_2021')], key=lambda y: -y['population_2021'])
        rank = same.index(x) + 1
        s += ({'en': f' At the 2021 Census it had {fmt_int(pop, lang)} residents, the {ordinal(rank, lang)} most populous of the council\'s {len(same)} localities with a count.',
               'pt': f' No Censo de 2021 tinha {fmt_int(pop, lang)} moradores, a {ordinal(rank, lang)} localidade mais populosa das {len(same)} da prefeitura com contagem.'})[lang]
    return s


def council_page(g, lang):
    """One page per council (LGA): profile, all its localities (filterable), places to visit, sources."""
    path = path_of('council', g, lang)
    rel = rel_prefix(path)
    name = T(g['name'], lang)
    short = council_name(g, lang)
    locs = sorted([x for x in LOCS if x['lga'] == g['key']], key=lambda x: x['name'])
    info = f'<div><dt>{esc(L("seat", lang))}</dt><dd>{esc(g.get("seat", ""))}</dd></div>'
    if g.get('population_2021'):
        info += f'<div><dt>{esc(L("population", lang))}</dt><dd>{fmt_int(g["population_2021"], lang)}</dd></div>'
    if g.get('area_km2'):
        info += f'<div><dt>{esc(L("area", lang))}</dt><dd>{str(g["area_km2"]).replace(".", "," if lang == "pt" else ".")} km²</dd></div>'
    info += f'<div><dt>{esc(L("localities", lang)).capitalize()}</dt><dd>{len(locs)}</dd></div>'
    if g.get('website'):
        info += f'<div><dt>{esc(L("website", lang))}</dt><dd><a href="{esc(g["website"])}" rel="noopener" target="_blank">{esc(host_of(g["website"]))} ↗</a></dd></div>'
    kinds = [k for k in UI['kinds'] if any(x.get('kind') == k for x in locs)]
    groups = [chips(lang, 'type', [(k, T(UI['kinds'][k], lang)) for k in kinds], L('kind', lang))]
    rows = ''
    for x in locs:
        pop = x.get('population_2021')
        kd = loc_kind(x, lang)
        rows += (f'<tr class="card" data-type="{esc(x.get("kind", "suburb"))}" data-name="{esc(x["name"].lower())}">'
                 f'<td data-v="{esc(x["name"])}"><a class="loc" href="{rel}{path_of('suburb', x, lang)}"><b>{esc(x["name"])}</b></a></td>'
                 f'<td data-v="{esc(kd)}">{esc(kd)}</td><td data-v="{esc(x.get("postcode", ""))}">{esc(x.get("postcode", ""))}</td>'
                 f'<td data-v="{pop or 0}">{fmt_int(pop, lang) if pop else ""}</td></tr>')
    heads = [L('localities', lang).capitalize(), L('kind', lang), L('postcode', lang), L('population', lang)]
    th = sort_heads(heads, {3})
    loc_block = fscope_table(lang, 'localities', L('localities', lang).capitalize(), len(locs), L('localities', lang), sortable_table('geo', th, rows), groups)
    here = [q for q in PLACES if q.get('region') == g['key']]
    here.sort(key=lambda q: (0 if q.get('bucket') else 1, 0 if place_img(q['slug']) else 1, T(q['name'], 'en')))
    pl = ''
    if here:
        more = (f'<p><a class="btn ghost" href="{rel}{ROUTES["visit"][lang]}#{g["key"]}">{esc(L("see_all_places", lang))} ({len(here)}) →</a></p>'
                if len(here) > 8 else '')
        pl = (f'<section class="wrap block" id="places"><h2 class="line-h">{esc(L("places_in", lang))} {esc(short)}</h2>'
              f'<div class="grid cards">{"".join(place_card(q, lang, path) for q in here[:8])}</div>{more}</section>')
    extra = ''
    if g['key'] == 'brisbane':
        extra = (f'<section class="facts"><h2>{esc(L("mayors_h", lang))}</h2>'
                 f'<p><a href="{rel}{ROUTES["people"][lang]}#mayors">{esc(L("mayors_h", lang))}, 1859–: {len(MAYORS["mayors"])} {esc(L("mayor_terms_short", lang))} →</a></p></section>')
    others = ''.join(f'<a href="{rel}{path_of('council', o, lang)}">{esc(council_name(o, lang))}</a>' for o in GEO['lgas'] if o is not g)
    pts = [x for x in locs if x.get('lat')]
    clat = round(sum(x['lat'] for x in pts) / len(pts), 4) if pts else None
    clng = round(sum(x['lng'] for x in pts) / len(pts), 4) if pts else None
    srcs = [s for s in (GEO.get('sources') or []) if short.split()[-1].lower() in s['t'].lower() or 'quickstats' in s['t'].lower() or 'list of brisbane suburbs' in s['t'].lower()]
    body = (page_head(lang, path, 'geography', esc(short), esc(T(g.get('desc'), lang)), f'<dl class="ev-info">{info}</dl><nav class="jump"><a href="#localities">{esc(L("localities", lang)).capitalize()}</a>{f"<a href=\"#places\">{esc(L("places_in", lang))} {esc(short)}</a>" if pl else ""}</nav>', short,
                      f'<p class="kind">{esc(L("lga", lang))} · {esc(L("gb", lang))}</p>')
            + f'''<div class="wrap detail-grid">
  <div class="detail-main">
    {f'<div class="minimap" id="minimap" data-lat="{clat}" data-lng="{clng}" data-name="{esc(short)}"></div>' if clat else ''}
    {extra}
    <section class="facts"><h2>{esc(L("other_councils", lang))}</h2><nav class="jump loc-chips">{others}</nav></section>
    {sources_block(srcs or GEO.get('sources'), lang)}
    {checked_line(GEO.get('checked', TODAY), lang)}
  </div>
  <aside class="detail-side">{widgets(lang, path)}</aside>
</div>''' + loc_block + pl)
    ld = {'@context': 'https://schema.org', '@type': 'AdministrativeArea', 'name': T(g['name'], 'en'), 'url': BASE + path,
          'description': T(g.get('desc'), 'en'), 'containedInPlace': {'@type': 'State', 'name': 'Queensland'}}
    title = ({'en': f'{short}: council area, suburbs and places to visit', 'pt': f'{short}: prefeitura, bairros e lugares para visitar'})[lang]
    page(lang, path, 'geography', site_title(title, lang), T(g.get('desc'), lang), body, ld, LEAFLET if clat else '')


def suburb_page(x, lang):
    path = path_of('suburb', x, lang)
    rel = rel_prefix(path)
    name = x['name']
    g = lga_of(x)
    council = T(g['name'], lang) if g else x['lga']
    kind = loc_kind(x, lang)
    lede = suburb_lede(x, lang)
    info = f'<div><dt>{esc(L("lga", lang))}</dt><dd><a href="{rel}{path_of('council', g, lang) if g else ROUTES["geography"][lang]}">{esc(council)}</a></dd></div>'
    info += f'<div><dt>{esc(L("kind", lang))}</dt><dd>{esc(kind)}</dd></div>'
    if x.get('postcode'):
        info += f'<div><dt>{esc(L("postcode", lang))}</dt><dd>{esc(x["postcode"])}</dd></div>'
    if x.get('population_2021'):
        info += f'<div><dt>{esc(L("population", lang))}</dt><dd>{fmt_int(x["population_2021"], lang)}</dd></div>'
    here = places_in_loc().get(x['slug'], [])
    if here:
        places_h = f'{L("places_in", lang)} {name}'
        places = here
    else:
        places_h = L('nearest_places', lang)
        places = near_of(x['slug'])[1]
    places_html = ''.join(place_card(q, lang, path) for q in places)
    events_here = [e for e in EVENTS if e.get('venue_slug') in {q['slug'] for q in here}]
    near = near_of(x['slug'])[0]
    near_html = ''.join(f'<a href="{rel}{path_of('suburb', y, lang)}">{esc(y["name"])} <small>{km_txt(geo_km(x, y), lang)}</small></a>' for y in near)
    same_pc = [y for y in LOCS if y is not x and x.get('postcode') and y.get('postcode') == x.get('postcode')]
    pc_html = ''.join(f'<a href="{rel}{path_of('suburb', y, lang)}">{esc(y["name"])}</a>' for y in same_pc)
    council_html = (f'<section class="facts"><h2>{esc(L("about_council", lang))}: <a href="{rel}{path_of('council', g, lang)}">{esc(council)}</a></h2><p>{T(g.get("desc"), lang)}</p>'
                    f'<p class="where">{esc(L("seat", lang))}: {esc(g.get("seat", ""))}{(" · " + esc(L("population", lang)) + ": " + fmt_int(g["population_2021"], lang)) if g.get("population_2021") else ""}</p></section>') if g else ''
    note = f'<p class="note">{esc(L("suburb_note", lang))}</p>'
    her = heritage_in(x)
    her_html = ''
    if her:
        lis = ''.join(f'<li>{name_link(h, lang, rel)}{f"<small>{esc(h.get('address', ''))}</small>" if h.get("address") else ""}</li>' for h in sorted(her, key=lambda h: h['name']))
        her_html = (f'<section class="facts her-list"><h2>{esc(L("h_here", lang))} ({len(her)})</h2><ul class="ev-list">{lis}</ul>'
                    f'<p><a href="{rel}{ROUTES["heritage"][lang]}">{esc(nav_label("heritage", lang))} →</a></p></section>')
    tx = SUBTXT.get(x['slug'])
    about_html, srcs, checked = '', list(GEO.get('sources') or []), GEO.get('checked', TODAY)
    if tx:
        kf = ''.join(f'<li>{esc(T(k, lang))}</li>' for k in tx.get('known_for', []))
        about_html = (f'<section class="body sub-about">{paras(tx.get("intro"), lang)}</section>'
                      + (f'<section class="facts"><h2>{esc(L("known_for", lang))}</h2><ul>{kf}</ul></section>' if kf else '')
                      + (f'<aside class="dyk-one"><h2>{esc(L("name_origin", lang))}</h2><p>{esc(T(tx["name_origin"], lang))}</p></aside>' if tx.get('name_origin') else ''))
        srcs = list(tx.get('sources') or []) + srcs
        checked = tx.get('checked', checked)
    if her:
        srcs += [s for s in (HERITAGE.get('sources') or [])[:1] if s not in srcs]
    osm = f'https://www.openstreetmap.org/?mlat={x["lat"]}&mlon={x["lng"]}#map=14/{x["lat"]}/{x["lng"]}' if x.get('lat') else ''
    kicker = f'<p class="kind">{esc(kind)} · {esc(council)}</p>'
    body = (page_head(lang, path, 'geography', esc(name), esc(lede), f'<dl class="ev-info">{info}</dl>', name, kicker)
            + f'''<div class="wrap detail-grid">
  <div class="detail-main">
    {figure(SUB_IMAGES.get(x['slug']), name, rel, lang, 'fig hero-fig', True)}
    {about_html}
    {f'<div class="minimap" id="minimap" data-lat="{x["lat"]}" data-lng="{x["lng"]}" data-name="{esc(name)}"></div>' if x.get('lat') else ''}
    {f'<p class="where"><a href="{osm}" rel="noopener" target="_blank">{esc(L("on_map", lang))} (OpenStreetMap) ↗</a></p>' if osm else ''}
    {events_block(events_here, lang, rel, L('events_here', lang), 'ev-list')}
    {her_html}
    {f'<section class="facts"><h2>{esc(L("nearby_localities", lang))}</h2><nav class="jump loc-chips">{near_html}</nav></section>' if near_html else ''}
    {f'<section class="facts"><h2>{esc(L("same_postcode", lang))} {esc(x.get("postcode", ""))}</h2><nav class="jump loc-chips">{pc_html}</nav></section>' if pc_html else ''}
    {council_html}
    {note}
    {sources_block(srcs, lang)}
    {checked_line(checked, lang)}
  </div>
  <aside class="detail-side">{widgets(lang, path)}</aside>
</div>
{f'<section class="wrap block"><h2 class="line-h">{esc(places_h)}</h2><div class="grid cards">{places_html}</div></section>' if places_html else ''}''')
    ld = {'@context': 'https://schema.org', '@type': 'Place', 'name': name, 'url': BASE + path, 'description': lede,
          'address': {'@type': 'PostalAddress', 'addressLocality': name, 'postalCode': x.get('postcode', ''), 'addressRegion': 'QLD', 'addressCountry': 'AU'},
          'containedInPlace': {'@type': 'AdministrativeArea', 'name': T(g['name'], 'en') if g else x['lga']}}
    if x.get('lat'):
        ld['geo'] = geo_ld(x)
    place_ = 'Brisbane' if x['lga'] == 'brisbane' else council_name(g, 'en') if g else x['lga']
    title = ({'en': f'{name}, {place_}: {kind.lower()} guide', 'pt': f'{name}, {place_}: guia do {kind.lower()}' if x.get('kind', 'suburb') == 'suburb' else f'{name}, {place_}: {kind.lower()}'})[lang]
    sim = SUB_IMAGES.get(x['slug'])
    page(lang, path, 'geography', site_title(title, lang), lede, body, ld, LEAFLET if x.get('lat') else '', (BASE + sim['src']) if sim else None)


def beyond_page(n, lang):
    path = path_of('beyond', n, lang)
    rel = rel_prefix(path)
    name = n['name']
    desc = T(n.get('desc'), lang)
    lede = short_text(n.get('desc'), lang, 260)
    kind = T(UI['nb_kinds'].get(n.get('kind', 'city'), {'en': n.get('kind', '')}), lang)
    info = f'<div><dt>{esc(L("lga", lang))}</dt><dd>{esc(n.get("lga", ""))}</dd></div>'
    if n.get('population'):
        info += f'<div><dt>{esc(L("population", lang).split("(")[0].strip())}</dt><dd>{fmt_int(int(n["population"]), lang)}{(" (" + str(n["population_year"]) + ")") if n.get("population_year") else ""}</dd></div>'
    if n.get('distance_km'):
        info += f'<div><dt>{esc(L("distance", lang))}</dt><dd>{n["distance_km"]} km {esc(T(n.get("direction"), lang))}</dd></div>'
    others = ''.join(f'<article class="card nb"><a href="{rel}{path_of('beyond', o, lang)}"><div class="card-body"><div class="card-top"><span class="typ">{esc(o.get("lga", ""))}</span><span class="yr">{o.get("distance_km", "")} km</span></div>'
                     f'<h3>{esc(o["name"])}</h3><p class="sum">{esc(short_text(o.get("desc"), lang))}</p></div></a></article>' for o in NBS if o is not n)
    near = sorted([q for q in PLACES if 'lat' in q], key=lambda q: geo_km(n, q))[:4] if n.get('lat') else []
    kicker = f'<p class="kind">{esc(L("beyond", lang))} · {esc(kind)}</p>'
    body = (page_head(lang, path, 'geography', esc(name), esc(lede), f'<dl class="ev-info">{info}</dl>', name, kicker)
            + f'''<div class="wrap detail-grid">
  <div class="detail-main">
    {figure(SUB_IMAGES.get(n['slug']), name, rel_prefix(path), lang, 'fig hero-fig', True)}
    <p class="note">{esc(L("beyond_note", lang))}</p>
    <section class="body"><p>{desc}</p></section>
    {f'<div class="minimap" id="minimap" data-lat="{n["lat"]}" data-lng="{n["lng"]}" data-name="{esc(name)}"></div>' if n.get('lat') else ''}
    {sources_block((n.get('sources') or []) + (NEIGHBOURS.get('sources') or []), lang)}
    {checked_line(NEIGHBOURS.get('checked', TODAY), lang)}
  </div>
  <aside class="detail-side">{widgets(lang, path)}</aside>
</div>
<section class="wrap block"><h2 class="line-h">{esc(L("other_neighbours", lang))}</h2><div class="grid cards beyond-cards">{others}</div></section>
{f'<section class="wrap block"><h2 class="line-h">{esc(L("closest_in_gb", lang))}</h2><div class="grid cards">{"".join(place_card(q, lang, path) for q in near)}</div></section>' if near else ''}''')
    ld = {'@context': 'https://schema.org', '@type': 'AdministrativeArea', 'name': n.get('lga') or name, 'alternateName': name, 'url': BASE + path, 'description': lede}
    if n.get('lat'):
        ld['geo'] = geo_ld(n)
    title = ({'en': f'{name}: near Brisbane, outside Greater Brisbane', 'pt': f'{name}: perto de Brisbane, fora da Grande Brisbane'})[lang]
    page(lang, path, 'geography', site_title(title, lang), lede, body, ld, LEAFLET if n.get('lat') else '')


def animal_card(a, lang, rel):
    im = media_img(a.get('image'))
    nm = T(a['name'], lang)
    return (f'<article class="card animal"><a href="{rel}{path_of(a['_kind'], a, lang)}">{card_media(im, nm, rel)}<div class="card-body">'
            f'<h3>{esc(nm)}</h3><p class="sci"><i>{esc(a.get("sci", ""))}</i></p><p class="sum">{esc(short_text(a.get("text"), lang))}</p></div></a></article>')


def animal_page(a, lang):
    path = path_of(a['_kind'], a, lang)
    rel = rel_prefix(path)
    nm = T(a['name'], lang)
    kind = a['_kind']
    data = BIO[kind]
    g = next(x for x in data['groups'] if x['id'] == a['group'])
    gname = T(g['name'], lang)
    im = media_img(a.get('image'))
    lede = short_text(a.get('text'), lang, 260)
    info = f'<div><dt>{esc(L("group", lang))}</dt><dd><a href="{rel}{ROUTES[kind][lang]}#{g["id"]}">{esc(gname)}</a></dd></div>'
    if a.get('sci'):
        info += f'<div><dt>{esc(L("sci_name", lang))}</dt><dd><i>{esc(a["sci"])}</i></dd></div>'
    where = f'<section class="facts"><h2>{esc(L("where", lang))}</h2><p>{esc(T(a.get("where"), lang))}</p></section>' if a.get('where') else ''
    same = [x for x in g['animals'] if x is not a]
    i = g['animals'].index(a)
    related = ''.join(animal_card(x, lang, rel) for x in (same[i:] + same[:i])[:4])
    kicker = f'<p class="kind">{esc(gname)}</p>'
    body = (page_head(lang, path, kind, esc(nm), esc(lede), f'<dl class="ev-info">{info}</dl>', nm, kicker)
            + f'''<div class="wrap detail-grid">
  <div class="detail-main">
    {figure(im, nm, rel, lang, 'fig hero-fig', True)}
    <section class="body">{paras(a.get('text'), lang)}</section>
    {where}
    {sources_block(a.get('sources'), lang)}
    {checked_line(data.get('checked', TODAY), lang)}
  </div>
  <aside class="detail-side">{widgets(lang, path)}</aside>
</div>
{f'<section class="wrap block"><h2 class="line-h">{esc(L("more_in", lang))} {esc(gname)}</h2><div class="grid cards animals">{related}</div></section>' if related else ''}''')
    ld = {'@context': 'https://schema.org', '@type': 'Article', 'headline': nm, 'description': lede, 'url': BASE + path, 'inLanguage': HTML_LANG[lang],
          'about': {'@type': 'Taxon', 'name': a.get('sci') or nm, 'alternateName': nm}}
    if im:
        ld['image'] = BASE + im['src']
    page(lang, path, kind, site_title(nm, lang), lede, body, ld, '', (BASE + im['src']) if im else None)


def wildlife_page(lang, key='wildlife'):
    data = BIO[key]
    path = ROUTES[key][lang]
    rel = rel_prefix(path)
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    secs, toc = [], []
    for g in data['groups']:
        toc.append((g['id'], esc(T(g['name'], lang)), ''))
        cards = ''
        for a in g['animals']:
            cards += animal_card(a, lang, rel)
        secs.append(f'<section class="art-sec" id="{g["id"]}"><h2>{esc(T(g["name"], lang))}</h2>{paras(g.get("intro"), lang)}<div class="grid cards animals">{cards}</div></section>')
    main = paras(data.get('intro'), lang) + ''.join(secs) + sources_block(data.get('sources'), lang)
    ld = {'@context': 'https://schema.org', '@type': 'Article', 'headline': title, 'url': BASE + path, 'about': {'@type': 'City', 'name': 'Brisbane'}, 'inLanguage': HTML_LANG[lang]}
    page(lang, path, key, title, desc, page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc)) + doc_layout(lang, path, toc, main, wide=True), ld)


# ---------------------------------------------------------------- people -----

def person_years(x, lang):
    if x.get('born') and x.get('died'):
        return f"{x['born']}–{x['died']}"
    if x.get('born'):
        return ('b. ' if lang == 'en' else 'n. ') + str(x['born'])
    if x.get('died'):
        return ('d. ' if lang == 'en' else 'm. ') + str(x['died'])
    return ''


def people_sorted():
    order = list(UI['people_cats'].keys())
    return sorted(PEOPLE, key=lambda x: (order.index(x['cat']) if x['cat'] in order else 99, x['name']))


def person_cats(x):
    """A person's categories: the main one first, then any others they are just as known for ("also_cats")."""
    return list(dict.fromkeys([x['cat']] + list(x.get('also_cats') or [])))


def person_cat_label(x, lang):
    return ' · '.join(T(UI['people_cats'].get(c, {'en': c}), lang) for c in person_cats(x))


def person_card(x, lang):
    cat = person_cat_label(x, lang)
    have = {l['u'] for l in x.get('links', [])}
    allk = list(x.get('links', [])) + [s for s in SOCIAL.get(x['slug'], []) if s['u'] not in have]
    links = ''.join(f'<a href="{esc(l["u"])}" rel="noopener nofollow me" target="_blank">{esc(l["t"])} ↗</a>' for l in allk)
    search = ' '.join([x['name'], T(x.get('role'), lang), T(x.get('tie'), lang), cat]).lower()
    yv = x.get('born') or x.get('died') or 0
    sid = esc(x['slug'])
    return (f'<tbody class="card person" id="{sid}" data-type="{esc(" ".join(person_cats(x)))}" data-name="{esc(search)}">'
            f'<tr class="p-row"><td data-v="{esc(x["name"])}"><button type="button" class="p-name" aria-expanded="false" aria-controls="d-{sid}">{esc(x["name"])}</button></td>'
            f'<td class="p-role" data-v="{esc(T(x.get("role"), lang))}">{esc(T(x.get("role"), lang))}</td>'
            f'<td class="p-cat" data-v="{esc(cat)}">{"".join(f"<span>{esc(T(UI['people_cats'].get(c, {'en': c}), lang))}</span>" for c in person_cats(x))}</td>'
            f'<td class="p-yr" data-v="{yv}">{esc(person_years(x, lang))}</td><td class="p-tog" aria-hidden="true"></td></tr>'
            f'<tr class="p-detail" id="d-{sid}" hidden><td colspan="5"><div class="p-more">'
            f'<p class="sum">{esc(T(x.get("desc"), lang))}</p>'
            + (f'<p class="tie"><b>{esc(L("tie_label", lang))}:</b> {esc(T(x.get("tie"), lang))}</p>' if x.get('tie') else '')
            + (f'<p class="plinks">{links}</p>' if links else '')
            + f'{sources_block(x.get("sources"), lang)}</div></td></tr></tbody>')

def mayors_block(lang):
    """Chronological table of every Mayor and Lord Mayor of Brisbane (tools/data/mayors.json)."""
    slugs = {x['slug'] for x in PEOPLE}
    rows = ''
    for m in MAYORS['mayors']:
        yrs = f"{m['from']}–{m['to']}" if m.get('to') and m['to'] != m['from'] else (f"{m['from']}–" if m.get('to') is None else str(m['from']))
        if m.get('slug') in slugs:
            nm = f'<a href="#{esc(m["slug"])}">{esc(m["name"])}</a>'
        elif m.get('wiki'):
            nm = f'<a href="{esc(m["wiki"])}" rel="noopener nofollow" target="_blank">{esc(m["name"])} ↗</a>'
        else:
            nm = esc(m['name'])
        title = T(UI['mayor_titles'].get(m.get('title', 'mayor'), {'en': ''}), lang)
        note = T(m.get('note'), lang) if m.get('note') else ''
        rows += (f'<tr class="card" data-title="{esc(m.get("title", "mayor"))}" data-name="{esc(m["name"].lower())}"><td data-v="{m["from"]:04d}">{esc(yrs)}</td><td data-v="{esc(m["name"])}">{nm}</td>'
                 f'<td data-v="{esc(title)}">{esc(title)}</td><td>{esc(note)}</td></tr>')
    heads = [L('mayor_years', lang), L('mayor_name', lang), L('mayor_title', lang)]
    th = sort_heads(heads) + f'<th>{esc(L("mayor_note", lang))}</th>'
    groups = [chips(lang, 'title', [(k, T(UI['mayor_titles'][k], lang)) for k in ('mayor', 'lord_mayor') if any(m.get('title') == k for m in MAYORS['mayors'])], L('mayor_title', lang))]
    return (f'<div data-fscope><section class="wrap block mayors" id="mayors"><h2 class="line-h">{esc(L("mayors_h", lang))}</h2>'
            f'{paras(MAYORS.get("intro"), lang)}<p class="count"><b data-count>{len(MAYORS["mayors"])}</b> {esc(L("mayor_terms", lang))}</p></section>'
            + filter_bar(lang, groups)
            + f'<section class="wrap block mayors"><div class="tbl-wrap"><table class="geo sortable mayors-t"><thead><tr>{th}</tr></thead><tbody data-cards>{rows}</tbody></table></div>'
            f'<p class="empty" data-empty hidden>{esc(L("no_results", lang))}</p>'
            f'{sources_block(MAYORS.get("sources"), lang)}{checked_line(MAYORS.get("checked", TODAY), lang)}</section></div>')


def people_page(lang):
    key = 'people'
    path = ROUTES[key][lang]
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    ppl = people_sorted()
    cats = [c for c in UI['people_cats'] if any(c in person_cats(x) for x in ppl)]
    groups = [chips(lang, 'type', [(c, T(UI['people_cats'][c], lang)) for c in cats], L('kind', lang))]
    cards = ''.join(person_card(x, lang) for x in ppl)
    stats = (f'<p class="stats"><span><b>{len(ppl)}</b>{esc(L("people_n", lang))}</span>'
             f'<span><b>{len(cats)}</b>{esc(L("people_cats_n", lang))}</span></p>')
    ld = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': title, 'url': BASE + path, 'numberOfItems': len(ppl),
          'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'item': {'@type': 'Person', 'name': x['name'], 'description': T(x.get('role'), 'en'),
                                **({'sameAs': [l['u'] for l in x.get('links', []) if 'wikipedia.org' in l['u']]} if any('wikipedia.org' in l['u'] for l in x.get('links', [])) else {})}}
                              for i, x in enumerate(ppl)]}
    jump = (f'<nav class="jump"><a href="#all">{esc(L("people_all", lang))}</a><a href="#mayors">{esc(L("mayors_h", lang))}</a></nav>')
    body = (page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc), stats + jump)
            + (f'<section class="wrap article people-rules"><h2>{esc(L("people_rules_h", lang))}</h2><p>{esc(L("people_rules_p", lang))}</p><ul>'
               + ''.join(f'<li>{esc(T(r, lang))}</li>' for r in UI['people_rules'])
               + f'</ul><p class="note">{esc(L("people_note", lang))}</p></section>')
            + fscope_table(lang, 'all', L('people_all', lang), len(ppl), L('people_n', lang),
                           f'<section class="wrap tbl-wrap"><table class="people-t sortable multi" data-cards><thead><tr>'
                           + sort_heads([L('mayor_name', lang), L('p_role', lang), L('kind', lang), L('mayor_years', lang)], {3})
                           + f'<th><span class="vh">{esc(L("p_more", lang))}</span></th></tr></thead>{cards}</table></section>', groups, hint=False)
            + mayors_block(lang))
    page(lang, path, key, title, desc, body, ld)


def edu_items():
    return [(g, x) for g in EDU['groups'] for x in g.get('items', [])]


def education_page(lang):
    """Universities, TAFE, English colleges and schools: one filterable, sortable table per group."""
    key = 'education'
    path = ROUTES[key][lang]
    rel = rel_prefix(path)
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    ET, EL, EG = UI['edu_types'], UI['edu_levels'], UI['edu_gender']
    secs, toc, total = '', '', 0
    for g in EDU['groups']:
        items = sorted(g.get('items', []), key=lambda x: x['name'])
        if not items:
            continue
        total += len(items)
        toc += f'<a href="#{g["id"]}">{esc(T(g["name"], lang))}</a>'
        rows = ''
        for x in items:
            sector = T(ET.get(x.get('type'), {'en': x.get('type', '')}), lang)
            extra = ' · '.join(T(d[k], lang) for d, k in ((EL, x.get('level')), (EG, x.get('gender'))) if k and k in d)
            sub = suburb_link(x.get('suburb', ''), lang, rel)
            if x.get('campuses'):
                sub += f'<small>+ {esc(", ".join(c for c in x["campuses"] if c != x.get("suburb")))}</small>'
            nm = (f'<a href="{esc(x["website"])}" rel="noopener nofollow" target="_blank"><b>{esc(x["name"])}</b> ↗</a>' if x.get('website') else f'<b>{esc(x["name"])}</b>')
            rows += (f'<tr class="card" id="{esc(x["slug"])}" data-type="{esc(x.get("type", ""))}" data-level="{esc(x.get("level", ""))}" data-region="{esc(x.get("region", "brisbane"))}"'
                     f' data-name="{esc((x["name"] + " " + x.get("suburb", "") + " " + " ".join(x.get("campuses", []))).lower())}">'
                     f'<td data-v="{esc(x["name"])}">{nm}<small>{esc(T(x.get("summary"), lang))}</small></td>'
                     f'<td data-v="{esc(sector)}">{esc(sector)}{f"<small>{esc(extra)}</small>" if extra else ""}</td>'
                     f'<td data-v="{esc(x.get("suburb", ""))}">{sub}</td>'
                     f'<td data-v="{x.get("founded") or 0}">{x.get("founded") or ""}</td></tr>')
        groups = []
        types = [t for t in ET if any(x.get('type') == t for x in items)]
        if len(types) > 1:
            groups.append(chips(lang, 'type', [(t, T(ET[t], lang)) for t in types], L('edu_sector', lang)))
        levels = [t for t in EL if any(x.get('level') == t for x in items)]
        if len(levels) > 1:
            groups.append(chips(lang, 'level', [(t, T(EL[t], lang)) for t in levels], L('edu_level', lang)))
        groups += region_chips(lang, items)
        th = sort_heads([L('mayor_name', lang), L('edu_sector', lang), L('edu_where', lang), L('edu_founded', lang)], {3})
        secs += fscope_table(lang, g['id'], T(g['name'], lang), len(items), L('edu_items', lang), sortable_table('geo edu-t', th, rows),
                             groups if len(items) > 8 else None, paras(g.get('intro'), lang))
    stats = f'<p class="stats"><span><b>{total}</b>{esc(L("edu_items", lang))}</span></p>'
    body = (page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc), stats + f'<nav class="jump">{toc}</nav>')
            + f'<section class="wrap article">{paras(EDU.get("intro"), lang)}</section>'
            + secs
            + f'<section class="wrap article">{sources_block(EDU.get("sources"), lang)}{checked_line(EDU.get("checked", TODAY), lang)}</section>')
    ld = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': title, 'url': BASE + path, 'numberOfItems': total,
          'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'item': {'@type': 'EducationalOrganization', 'name': x['name'],
                               **({'url': x['website']} if x.get('website') else {})}} for i, (g, x) in enumerate(edu_items())]}
    page(lang, path, key, title, desc, body, ld)


DOG_FEATURES = ('agility', 'small-dogs', 'water', 'lights', 'shade', 'toilets', 'parking', 'swimming')


def dogs_page(lang):
    """Off-leash dog beaches and dog parks: one filterable, sortable table per kind, plus a map of every row."""
    key = 'dogs'
    path = ROUTES[key][lang]
    rel = rel_prefix(path)
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    rows_all, src = DOGS['rows'], DOGS.get('sources', [])
    fenced_l = {v: L('dog_fenced_' + v, lang) for v in ('yes', 'no', 'partly')}
    secs, toc = '', ''
    for kind in ('beach', 'park'):
        items = sorted([x for x in rows_all if x['kind'] == kind], key=lambda x: (UI_REGION_ORDER.get(x.get('region'), 9), T(x['name'], lang)))
        if not items:
            continue
        gid = {'beach': 'dog-beaches', 'park': 'dog-parks'}[kind]
        toc += f'<a href="#{gid}">{esc(L(gid, lang))}</a>'
        rows = ''
        for x in items:
            feats = [f for f in DOG_FEATURES if f in (x.get('features') or [])]
            rows += (f'<tr class="card" id="{esc(x["slug"])}" data-region="{esc(x.get("region", "brisbane"))}" data-fenced="{esc(x.get("fenced", ""))}"'
                     f' data-feat="{esc(" ".join(feats))}" data-name="{esc((T(x["name"], lang) + " " + x.get("suburb", "")).lower())}">'
                     f'<td data-v="{esc(T(x["name"], lang))}"><b>{esc(T(x["name"], lang))}</b><small>{esc(T(x.get("note"), lang))}</small></td>'
                     f'<td data-v="{esc(x.get("suburb", ""))}">{suburb_link(x.get("suburb", ""), lang, rel)}<small>{esc(region_label(x.get("region", "brisbane"), lang))}</small></td>'
                     f'<td data-v="{esc(fenced_l.get(x.get("fenced"), ""))}">{esc(fenced_l.get(x.get("fenced"), "–"))}</td>'
                     f'<td data-v="{len(feats)}">{esc(", ".join(L("dog_f_" + f, lang) for f in feats)) or "–"}</td>'
                     f'{map_src_cell(x, src, lang)}</tr>')
        groups = region_chips(lang, items)
        fv = [v for v in ('yes', 'partly', 'no') if any(x.get('fenced') == v for x in items)]
        if len(fv) > 1:
            groups.append(chips(lang, 'fenced', [(v, fenced_l[v]) for v in fv], L('dog_fenced', lang)))
        fs = [f for f in DOG_FEATURES if sum(f in (x.get('features') or []) for x in items) >= 2]
        if fs:
            groups.append(chips(lang, 'feat', [(f, L('dog_f_' + f, lang)) for f in fs], L('dog_features', lang)))
        th = sort_heads([L('mayor_name', lang), L('edu_where', lang), L('dog_fenced', lang), L('dog_features', lang)], {3}) + f'<th>{esc(L("dog_links", lang))}</th>'
        secs += fscope_table(lang, gid, L(gid, lang), len(items), L('places_n', lang), sortable_table('geo edu-t dog-t', th, rows),
                             groups if len(items) > 8 else None)
    nb, npk = len([x for x in rows_all if x['kind'] == 'beach']), len([x for x in rows_all if x['kind'] == 'park'])
    stats = (f'<p class="stats"><span><b>{nb}</b> {esc(L("dog-beaches", lang).lower())}</span><span><b>{npk}</b> {esc(L("dog-parks", lang).lower())}</span>'
             f'<a href="{rel}{ROUTES["map"][lang]}#dogs">{esc(L("open_map", lang))} →</a></p>')
    body = (page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc), stats + f'<nav class="jump">{toc}</nav>')
            + f'<section class="wrap article">{paras(DOGS.get("intro"), lang)}</section>'
            + f'<section class="wrap block"><h2 class="line-h">{esc(L("on_the_map", lang))}</h2><div class="secmap" data-map-section="dogs" role="application" aria-label="Map"></div></section>'
            + secs
            + f'<section class="wrap article">{sources_block(src, lang)}{checked_line(DOGS.get("checked", TODAY), lang)}</section>')
    ld = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': title, 'url': BASE + path, 'numberOfItems': len(rows_all),
          'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'item': {'@type': 'Park' if x['kind'] == 'park' else 'Beach', 'name': T(x['name'], lang),
                               'geo': geo_ld(x)}} for i, x in enumerate(rows_all)]}
    page(lang, path, key, title, desc, body, ld, LEAFLET)


UI_REGION_ORDER = {r: i for i, r in enumerate(UI['regions'])}


# The register's pages are named by slug (heritage.json "qhr", taken from the register's own redirects.json);
# a place without one links to the register's search, with its ID in the text.
QHR_HOME = 'https://qhr.detsi.qld.gov.au/'


def _url_key(u):
    return u.split('#')[0].rstrip('/').lower()


def _name_key(s):
    return re.sub(r'[^a-z0-9]+', ' ', s.lower()).strip()


PLACE_BY_URL, PLACE_BY_NAME = {}, {}  # first place in PLACES order wins, as a scan would
for _q in PLACES:
    for _s in _q.get('sources', []):
        PLACE_BY_URL.setdefault(_url_key(_s.get('u', '')), _q)
    PLACE_BY_NAME.setdefault(_name_key(T(_q['name'], 'en')), _q)


def site_place_for(name, wiki=None):
    """A place on this site that matches a listed name or Wikipedia article, if any."""
    return (wiki and PLACE_BY_URL.get(_url_key(wiki))) or PLACE_BY_NAME.get(_name_key(name))


def name_link(h, lang, rel):
    """A listed name: linked to its place page here, else to its Wikipedia article, else plain."""
    q = site_place_for(h['name'], h.get('wiki'))
    if q:
        return f'<a href="{rel}{path_of('place', q, lang)}"><b>{esc(h["name"])}</b></a>'
    if h.get('wiki'):
        return f'<a href="{esc(h["wiki"])}" rel="noopener nofollow" target="_blank"><b>{esc(h["name"])}</b> ↗</a>'
    return f'<b>{esc(h["name"])}</b>'


def heritage_in(x):
    return [h for h in HERITAGE['items'] if loc_named(h.get('suburb', '')) is x]


def facts_link(lang, path):
    return f'<p class="dyk-more"><a class="btn" href="{rel_prefix(path)}{ROUTES["facts"][lang]}">{esc(L("more_facts", lang))} →</a></p>'


def facts_page(lang):
    key = 'facts'
    path = ROUTES[key][lang]
    rel = rel_prefix(path)
    title, desc = page_title(key, lang), T(FACTS.get('lede'), lang)
    secs, toc, srcs, n = [], [], [], 0
    for g in FACTS['groups']:
        toc.append((g['id'], esc(T(g['h'], lang)), ''))
        lis = ''
        for f in g['items']:
            n += 1
            srcs += f.get('sources') or []
            more = ''
            lk = f.get('link')
            if lk and lk.get('route') in ROUTES:
                more = f'<a class="fact-more" href="{rel}{ROUTES[lk["route"]][lang]}{("#" + lk["hash"]) if lk.get("hash") else ""}">{esc(nav_label(lk["route"], lang))} →</a>'
            elif lk and lk.get('place') in PLACE_BY_SLUG:
                pl = PLACE_BY_SLUG[lk['place']]
                more = f'<a class="fact-more" href="{rel}{path_of('place', pl, lang)}">{esc(T(pl["name"], lang))} →</a>'
            lis += (f'<li class="fact" id="{f["id"]}"><span class="fact-n">{n:02d}</span><div><h3>{esc(T(f["title"], lang))}</h3>'
                    f'{paras(f["text"], lang)}{more}</div></li>')
        secs.append(f'<section class="art-sec" id="{g["id"]}"><h2>{esc(T(g["h"], lang))}</h2><ol class="fact-list">{lis}</ol></section>')
    intro = f'<div class="post-intro">{paras(FACTS.get("intro"), lang)}</div>' if FACTS.get('intro') else ''
    main = intro + ''.join(secs) + sources_block(srcs + (FACTS.get('sources') or []), lang) + f'{checked_line(FACTS.get("checked", TODAY), lang)}'
    stats = f'<p class="count"><b>{n}</b> {esc(L("facts_n", lang))}</p>'
    ld = {'@context': 'https://schema.org', '@type': 'Article', 'headline': title, 'description': desc, 'url': BASE + path,
          'about': {'@type': 'City', 'name': 'Brisbane'}, 'inLanguage': HTML_LANG[lang]}
    page(lang, path, key, title, desc, page_head(lang, path, key, esc(T(FACTS['title'], lang)), esc(desc), stats) + doc_layout(lang, path, toc, main), ld)


def heritage_page(lang):
    key = 'heritage'
    path = ROUTES[key][lang]
    rel = rel_prefix(path)
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    items = HERITAGE['items']
    lg_names = {g['key']: council_name(g, lang) for g in GEO['lgas']}
    rows = ''
    for h in items:
        sub = suburb_link(h.get('suburb', ''), lang, rel)
        qhr = f'{QHR_HOME}asset/?slug={h["qhr"]}' if h.get('qhr') else QHR_HOME
        reg = f'<a href="{esc(qhr)}" rel="noopener nofollow" target="_blank">{esc(h["id"])} ↗</a>'
        rows += (f'<tr class="card" data-region="{esc(h.get("lga", ""))}" data-type="{esc(h.get("kind", ""))}" data-name="{esc((h["name"] + " " + h.get("suburb", "") + " " + h.get("address", "")).lower())}">'
                 f'<td data-v="{esc(h["name"])}">{name_link(h, lang, rel)}<small>{esc(h.get("address", ""))}</small></td>'
                 f'<td data-v="{esc(h.get("suburb", ""))}">{sub}<small>{esc(lg_names.get(h.get("lga"), ""))}</small></td>'
                 f'<td data-v="{h.get("listed") or 0}">{h.get("listed") or ""}</td><td>{reg}</td></tr>')
    groups = [chips(lang, 'region', [(g['key'], lg_names[g['key']]) for g in GEO['lgas'] if any(h.get('lga') == g['key'] for h in items)], L('lga', lang))]
    kinds = sorted({h['kind'] for h in items if h.get('kind')})
    if 1 < len(kinds) <= 14:
        groups.append(chips(lang, 'type', [(k, k) for k in kinds], L('kind', lang)))
    heads = [L('mayor_name', lang), L('edu_where', lang), L('h_listed', lang)]
    th = sort_heads(heads, {2}) + f'<th>{esc(L("h_register", lang))}</th>'
    per = {g['key']: sum(1 for h in items if h.get('lga') == g['key']) for g in GEO['lgas']}
    stats = (f'<p class="stats"><span><b>{fmt_int(len(items), lang)}</b>{esc(L("h_items", lang))}</span>'
             f'<span><b>{len({h.get("suburb") for h in items})}</b>{esc(L("localities", lang))}</span>'
             f'<span><b>{fmt_int(per.get("brisbane", 0), lang)}</b>{esc(lg_names.get("brisbane", ""))}</span></p>')
    body = (page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc), stats)
            + f'<section class="wrap article">{paras(HERITAGE.get("intro"), lang)}<p class="note">{esc(L("h_private", lang))}</p></section>'
            + fscope_table(lang, 'all', L('h_all', lang), len(items), L('h_items', lang), sortable_table('geo edu-t', th, rows), groups)
            + f'<section class="wrap article">{sources_block(HERITAGE.get("sources"), lang)}{checked_line(HERITAGE.get("checked", TODAY), lang)}</section>')
    ld = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': title, 'url': BASE + path, 'numberOfItems': len(items)}
    page(lang, path, key, title, desc, body, ld)


def buildings_table(items, lang, rel, ranked=True):
    U = UI['b_uses']
    rows = ''
    for x in items:
        nm = name_link(x, lang, rel)
        note = T(x.get('note'), lang) if x.get('note') else ''
        sub = suburb_link(x.get('suburb', ''), lang, rel)
        use = T(U.get(x.get('use'), {'en': x.get('use', '')}), lang)
        h = x.get('height_m')
        hs = (f'{h:g}'.replace('.', ',') if lang == 'pt' else f'{h:g}') if h else ''
        yr = f'{x["year"]}{"*" if x.get("planned") else ""}' if x.get('year') else ''
        rows += (f'<tr class="card" data-type="{esc(x.get("use", ""))}" data-name="{esc((x["name"] + " " + x.get("suburb", "")).lower())}">'
                 + (f'<td data-v="{x["rank"]}">{x["rank"]}</td>' if ranked else '')
                 + f'<td data-v="{esc(x["name"])}">{nm}{f"<small>{esc(note)}</small>" if note else ""}</td>'
                 f'<td data-v="{h or 0}"><b>{hs}</b></td><td data-v="{x.get("floors") or 0}">{x.get("floors") or ""}</td>'
                 f'<td data-v="{x.get("year") or 0}">{yr}</td><td data-v="{esc(use)}">{esc(use)}</td><td data-v="{esc(x.get("suburb", ""))}">{sub}</td></tr>')
    heads = ([('#', True)] if ranked else []) + [(L('mayor_name', lang), False), (L('b_height', lang), True), (L('b_floors', lang), True),
                                                  (L('b_year', lang), True), (L('b_use', lang), False), (L('edu_where', lang), False)]
    th = sort_heads([h_ for h_, _ in heads], {i for i, (_, num) in enumerate(heads) if num})
    return sortable_table('geo edu-t bld-t', th, rows)


def buildings_page(lang):
    key = 'buildings'
    path = ROUTES[key][lang]
    rel = rel_prefix(path)
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    items = sorted(BUILDINGS['items'], key=lambda x: x['rank'])
    cons = BUILDINGS.get('construction') or []
    top = items[0]
    hs = lambda h: (f'{h:g}'.replace('.', ',') if lang == 'pt' else f'{h:g}')
    stats = (f'<p class="stats"><span><b>{hs(top["height_m"])} m</b>{esc(top["name"])}</span>'
             f'<span><b>{sum(1 for x in items if (x.get("height_m") or 0) >= 200)}</b>{esc(L("b_200", lang))}</span>'
             f'<span><b>{len(items)}</b>{esc(L("b_items", lang))}</span></p>')
    uses = [u for u in UI['b_uses'] if any(x.get('use') == u for x in items)]
    groups = [chips(lang, 'type', [(u, T(UI['b_uses'][u], lang)) for u in uses], L('b_use', lang))]
    jump = f'<nav class="jump"><a href="#all">{esc(L("b_all", lang))}</a>' + (f'<a href="#construction">{esc(L("b_construction", lang))}</a>' if cons else '') + '</nav>'
    body = (page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc), stats + jump)
            + f'<section class="wrap article">{paras(BUILDINGS.get("intro"), lang)}</section>'
            + fscope_table(lang, 'all', L('b_all', lang), len(items), L('b_items', lang), buildings_table(items, lang, rel), groups)
            + (f'<div data-fscope><div class="wrap sec-h" id="construction"><h2>{esc(L("b_construction", lang))}</h2><p class="count">{esc(L("b_planned_note", lang))}</p></div>'
               + buildings_table(cons, lang, rel, ranked=False) + '</div>' if cons else '')
            + f'<section class="wrap article">{sources_block(BUILDINGS.get("sources"), lang)}{checked_line(BUILDINGS.get("checked", TODAY), lang)}</section>')
    ld = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': title, 'url': BASE + path, 'numberOfItems': len(items),
          'itemListElement': [{'@type': 'ListItem', 'position': x['rank'], 'item': {'@type': 'LandmarksOrHistoricalBuildings', 'name': x['name']}} for x in items]}
    page(lang, path, key, title, desc, body, ld)


def sites_cards(group, lang):
    cards = []
    for s in group['sites']:
        url = T(s['url'], lang) if isinstance(s['url'], dict) else s['url']
        host = host_of(url).split('/')[0]
        cards.append(f'<article class="card site"><a href="{esc(url)}" rel="noopener nofollow" target="_blank"><div class="card-body"><div class="card-top"><span class="typ">{esc(host)}</span><span class="yr">↗</span></div>'
                     f'<h3>{esc(T(s["name"], lang))}</h3><p class="sum">{esc(T(s["desc"], lang))}</p></div></a></article>')
    return ''.join(cards)


def sites_page(lang):
    key = 'sites'
    path = ROUTES[key][lang]
    rel = rel_prefix(path)
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    groups = [g for g in SITES if g['id'] != 'news' and g.get('only') in (None, lang)]
    toc = ''.join(f'<a href="#{g["id"]}">{esc(T(g["name"], lang))}</a>' for g in groups)
    toc += f'<a href="{rel}{ROUTES["news"][lang]}">{esc(nav_label("news", lang))} →</a>'
    secs = ''.join(f'<section class="site-group" id="{g["id"]}"><h2>{esc(T(g["name"], lang))}</h2>{paras(g.get("desc"), lang)}<div class="grid cards">{sites_cards(g, lang)}</div></section>' for g in groups)
    page(lang, path, key, title, desc, page_head(lang, path, key, esc(L('sites_h1', lang)), esc(desc), f'<nav class="jump">{toc}</nav>') + f'<div class="wrap sites">{secs}</div>')


def ig_url(h):
    return f'https://www.instagram.com/{h}/'


def ig_summary(lang):
    """'98 Instagram accounts about Brisbane, in 5 groups: Official (19), …': the page's opening line, meta description and llms entry."""
    groups = IG['groups']
    parts = [f'{T(g["name"], lang)} ({len(g["accounts"])})' for g in groups]
    joined = ', '.join(parts[:-1]) + (' e ' if lang == 'pt' else ' and ') + parts[-1]
    return L('ig_count', lang).format(n=sum(len(g['accounts']) for g in groups), g=len(groups), list=joined)


def follow_page(lang):
    """Instagram accounts about Brisbane to follow, as simple name + @handle cards in five groups."""
    key = 'follow'
    path = ROUTES[key][lang]
    accounts = [a for g in IG['groups'] for a in g['accounts']]
    title = site_title(T(UI['seo_titles'][key], lang).format(n=len(accounts)), lang)
    lede, summary = T(UI['section_lede'][key], lang), ig_summary(lang)
    ig = BZ_SOCIAL[0][2]
    toc, secs = '', ''
    for g in IG['groups']:
        cards = ''
        for a in g['accounts']:
            own = a['h'] == 'brisbanised'  # listed like any other guide; rel="me" still ties the profile to this site
            cards += (f'<li class="ig-card"><a href="{ig_url(esc(a["h"]))}" rel="{"me noopener" if own else "noopener nofollow"}" target="_blank">'
                      f'<svg viewBox="0 0 24 24" aria-hidden="true">{ig}</svg><span class="ig-n">{esc(T(a["n"], lang))}</span><span class="ig-h">@{esc(a["h"])}</span></a></li>')
        toc += f'<a href="#{g["id"]}">{esc(T(g["name"], lang))}</a>'
        secs += (f'<section class="ig-group ig-{g["id"]}" id="{g["id"]}"><h2>{esc(T(g["name"], lang))} <small>{len(g["accounts"])}</small></h2>'
                 f'{paras(g.get("desc"), lang)}<ul class="ig-grid">{cards}</ul></section>')
    main = f'<p class="ig-intro">{esc(summary)}</p>' + secs + paras(IG.get('note'), lang) + checked_line(IG.get('checked', TODAY), lang)  # no sources: the links are public profiles
    ld = {'@context': 'https://schema.org', '@type': 'CollectionPage', 'name': title, 'url': BASE + path, 'inLanguage': HTML_LANG[lang],
          'description': f'{summary} {lede}', 'dateModified': IG.get('checked', TODAY),
          'about': {'@type': 'City', 'name': 'Brisbane', 'sameAs': 'https://en.wikipedia.org/wiki/Brisbane'},
          'mainEntity': {'@type': 'ItemList', 'name': T(UI['seo_titles'][key], lang).format(n=len(accounts)), 'numberOfItems': len(accounts),
                         'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': f'{T(a["n"], lang)} (@{a["h"]})', 'url': ig_url(a['h'])}
                                             for i, a in enumerate(accounts)]}}
    page(lang, path, key, title, f'{summary} {lede}', page_head(lang, path, key, esc(L('ig_h1', lang)), esc(lede), f'<nav class="jump">{toc}</nav>') + f'<div class="wrap ig-page">{main}</div>', ld)


def ig_llms(lang):
    """The Instagram page for llms.txt and llms-full.txt: every account as a link, by group."""
    out = [f"\n## {L('ig_h1', lang)} ({BASE}{ROUTES['follow'][lang]})\n", ig_summary(lang) + '\n']
    for g in IG['groups']:
        out.append(f"\n### {T(g['name'], lang)}\n")
        out += [f"- [{T(a['n'], lang)} (@{a['h']})]({ig_url(a['h'])})" for a in g['accounts']]
    return out


AW_ICON = ('<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0V4zM17 6h3v1a3 3 0 0 1-3 3M7 6H4v1a3 3 0 0 0 3 3" '
           'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>')


def awards_page(lang):
    """Awards and prizes in Brisbane, in groups, each with who runs it, who can enter, the prize, when and its sources."""
    key = 'awards'
    path = ROUTES[key][lang]
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    toc, secs = '', ''
    for g in AWARDS['groups']:
        cards = ''
        for a in g['awards']:
            ended = a.get('status') == 'discontinued'
            rows = ''.join(f'<div><dt>{esc(L(lab, lang))}</dt><dd>{esc(T(a[k], lang))}</dd></div>'
                           for k, lab in (('org', 'aw_by'), ('who', 'aw_who'), ('prize', 'aw_prize'), ('when', 'when')) if a.get(k))
            if a.get('since'):
                rows += f'<div><dt>{esc(L("aw_since", lang))}</dt><dd>{a["since"]}</dd></div>'
            last = f' · {L("aw_last", lang)} {a["last"]}' if a.get('last') else ''
            badge = f'<span class="aw-ended">{esc(L("aw_ended", lang) + last)}</span>' if ended else ''
            link = f'<a class="aw-link" href="{esc(a["url"])}" rel="noopener nofollow" target="_blank">{esc(L("official_site", lang))} ↗</a>' if a.get('url') else ''
            cards += (f'<article class="aw-card{" is-ended" if ended else ""}" id="{a["slug"]}"><div class="aw-top"><svg viewBox="0 0 24 24" aria-hidden="true">{AW_ICON}</svg>'
                      f'<h3>{esc(T(a["name"], lang))}</h3></div>{badge}<p class="aw-what">{esc(T(a["what"], lang))}</p>'
                      f'<details class="aw-more"><summary>{esc(L("aw_more", lang))}</summary><dl class="aw-facts">{rows}</dl>{link}{sources_block(a.get("sources"), lang)}</details></article>')
        toc += f'<a href="#{g["id"]}">{esc(T(g["name"], lang))}</a>'
        secs += (f'<section class="aw-group aw-{g["id"]}" id="{g["id"]}"><h2>{esc(T(g["name"], lang))} <small>{len(g["awards"])}</small></h2>'
                 f'{paras(g.get("desc"), lang)}<div class="aw-grid">{cards}</div></section>')
    main = paras(AWARDS.get('intro'), lang) + secs + checked_line(AWARDS.get('checked', TODAY), lang)
    page(lang, path, key, title, desc, page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc), f'<nav class="jump">{toc}</nav>') + f'<div class="wrap aw-page">{main}</div>')


AZ_SKIP = ('section', 'school', 'building', 'dogs', 'skate', 'music')  # search-only groups: article sections and rows of table pages


def az_entries(lang):
    out = [(n, k, p) for g, n, k, p, x in index_entries(lang) if g not in AZ_SKIP and p != ROUTES['az'][lang]]

    def skey(n):
        n = re.sub(r'^(the|a|o|os|as)\s+', '', n.strip(), flags=re.I)
        return unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower()
    seen, uniq = set(), []
    for n, k_, h in sorted(out, key=lambda x: skey(x[0])):
        if (n, h) not in seen:
            seen.add((n, h))
            uniq.append((n, k_, h, skey(n)))
    return uniq


def az_page(lang):
    key = 'az'
    path = ROUTES[key][lang]
    rel = rel_prefix(path)
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    items = az_entries(lang)
    by = {}
    for n, k, h, s in items:
        by.setdefault(s[:1].upper() if s[:1].isalpha() else '#', []).append((n, k, h))
    letters = sorted(by, key=lambda x: (x == '#', x))
    jump = ''.join(f'<a href="#az-{c}">{c}</a>' if c in by else f'<span>{c}</span>' for c in [chr(i) for i in range(65, 91)])
    blocks = ''.join(f'<section class="az-letter" id="az-{c}"><h2>{c}</h2><ul>'
                     + ''.join(f'<li class="card" data-name="{esc(n.lower())} {esc(k.lower())}"><a href="{rel}{h}"><b>{esc(n)}</b><span>{esc(k)}</span></a></li>' for n, k, h in by[c])
                     + '</ul></section>' for c in letters)
    ld = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': title, 'url': BASE + path, 'numberOfItems': len(items),
          'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': n, 'url': BASE + h} for i, (n, k, h, s) in enumerate(items)]}
    body = (page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc), f'<p class="count"><b data-count>{len(items)}</b> {esc(L("entries", lang))}</p><nav class="az-jump" aria-label="A-Z">{jump}</nav>')
            + filter_bar(lang, []) + f'<div class="wrap az" data-cards>{blocks}</div><p class="wrap empty" data-empty hidden>{esc(L("no_results", lang))}</p>')
    page(lang, path, key, title, desc, body, ld)


# ================================================================ To Live =====

def live_tiles(lang, path, exclude=()):
    rel = rel_prefix(path)
    out = ''
    for k in [k for k in NAV_GROUPS['live'] if k not in exclude] + ['geography']:
        lede = T(ARTICLES[k].get('lede'), lang) if k in ARTICLES else T(UI['section_lede'].get(k), lang)
        out += f'<a class="live-tile lt-{k}" href="{rel}{ROUTES[k][lang]}"><b>{esc(nav_label(k, lang))}</b><span>{esc(lede[:150] + ("…" if len(lede) > 150 else ""))}</span></a>'
    return f'<div class="live-tiles">{out}</div>'


def live_page(lang):
    key = 'live'
    path = ROUTES[key][lang]
    a = ARTICLES.get('living')
    title = page_title(key, lang)
    desc = T(a.get('lede'), lang) if a else T(UI['section_lede'][key], lang)
    top = (f'<section class="wrap block">{widgets(lang, path, True)}</section>'
           f'<section class="wrap block"><h2 class="line-h">{esc(L("explore_live", lang))}</h2>{live_tiles(lang, path, ("live",))}</section>')
    body = page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc)) + top
    if a:
        secs, toc = article_sections(a, lang)
        body += doc_layout(lang, path, toc, ''.join(secs) + sources_block(a.get('sources'), lang) + f'{checked_line(a.get("checked", TODAY), lang)}')
    page(lang, path, key, title, desc, body, {'@context': 'https://schema.org', '@type': 'Article', 'headline': title, 'url': BASE + path, 'inLanguage': HTML_LANG[lang]})


def weather_board(lang):
    return (f'<section class="wrap block"><div class="wx-board" data-wx="full"><p class="wg-sub">…</p></div>'
            f'<p class="note small">{esc(L("weather_credit", lang))} <a href="https://www.bom.gov.au/location/australia/queensland/southeast-coast/bqld_pt001-brisbane" rel="noopener" target="_blank">bom.gov.au ↗</a></p></section>')


def weather_page(lang):
    key = 'weather'
    article_page(key, lang, weather_board(lang))


def news_page(lang):
    key = 'news'
    path = ROUTES[key][lang]
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    g = next(g for g in SITES if g['id'] == 'news')
    body = (page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc))
            + f'<div class="wrap sites"><section class="site-group"><h2 class="vh">{esc(L("h_outlets", lang))}</h2>{paras(g.get("desc"), lang)}<div class="grid cards">{sites_cards(g, lang)}</div></section></div>')
    page(lang, path, key, title, desc, body)


# ================================================================ blog ========

def latest_posts(n):
    """The n most recent posts, newest first (same order as the blog's 'newest first')."""
    return sorted(POSTS, key=lambda po: (po.get('date', ''), po.get('order', 99), po['slug']), reverse=True)[:n]


def post_cover(po):
    im = media_img(po.get('image'))
    if im:
        return im
    for it in po.get('items', []):
        im = media_img(it.get('image')) or (place_img(it['place_slug']) if it.get('place_slug') else None)
        if im:
            return im
    return None


def post_date(po, lang):
    d = po.get('date', TODAY)
    y, m, dd = d.split('-')
    months = {'en': 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec', 'pt': 'jan fev mar abr mai jun jul ago set out nov dez'}[lang].split()
    return f'<time class="post-date" datetime="{d}">{int(dd)} {months[int(m) - 1]} {y}</time>'


def post_card(po, lang, path, cls='', n=None):
    rel = rel_prefix(path)
    t = T(po['title'], lang)
    data = f' data-n="{n}"' if n is not None else ''
    return (f'<article class="card post{(" " + cls) if cls else ""}"{data}><a href="{rel}{path_of('post', po, lang)}">{card_media(post_cover(po), t, rel)}<div class="card-body">'
            f'<h3>{esc(t)}</h3><p class="sum">{esc(T(po.get("dek"), lang))}</p></div></a></article>')


def blog_page(lang):
    key = 'blog'
    path = ROUTES[key][lang]
    title, desc = page_title(key, lang), T(UI['section_lede'][key], lang)
    # newest first by default; the sort buttons reorder the cards in the browser (data-n = publication order)
    chrono = sorted(POSTS, key=lambda p: (p.get('date', TODAY), p.get('order', 99), p['slug']))
    newest = list(reversed(chrono))
    cards = ''.join(post_card(po, lang, path, 'feature' if i == 0 else '', chrono.index(po)) for i, po in enumerate(newest))
    sort = (f'<div class="chips blog-sort" role="group" aria-label="{esc(L("sort_posts", lang))}">'
            f'<button type="button" class="on" data-bsort="new" aria-pressed="true">{esc(L("newest_first", lang))}</button>'
            f'<button type="button" data-bsort="old" aria-pressed="false">{esc(L("oldest_first", lang))}</button></div>')
    body = (page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc), f'<p class="count"><b>{len(POSTS)}</b> {esc(L("posts", lang))}</p>')
            + f'<section class="wrap block"><h2 class="vh">{esc(L("all_posts", lang))}</h2>{sort}<div class="grid cards feat-grid posts" data-blog>{cards}</div></section>')
    ld = {'@context': 'https://schema.org', '@type': 'Blog', 'name': title, 'url': BASE + path, 'inLanguage': HTML_LANG[lang],
          'blogPost': [{'@type': 'BlogPosting', 'headline': T(po['title'], lang), 'url': BASE + path_of('post', po, lang), 'datePublished': po.get('date', TODAY)} for po in POSTS]}
    page(lang, path, key, title, desc, body, ld)


def post_page(po, lang):
    path = path_of('post', po, lang)
    rel = rel_prefix(path)
    t = T(po['title'], lang)
    dek = T(po.get('dek'), lang)
    items, toc, srcs = [], [], list(po.get('sources') or [])
    for i, it in enumerate(po.get('items', []), 1):
        sid = f'i{i}'
        it_t = T(it['title'], lang)
        toc.append((sid, f'<b>{i:02d}</b> {esc(it_t)}', 'toc-tl'))
        pl = PLACE_BY_SLUG.get(it.get('place_slug', ''))
        im = media_img(it.get('image')) or (place_img(pl['slug']) if pl else None)
        link = f'<p class="pi-link"><a href="{rel}{path_of('place', pl, lang)}">{esc(L("see_page", lang))}: {esc(T(pl["name"], lang))} →</a></p>' if pl else ''
        srcs += it.get('sources') or []
        im2 = media_img(it.get('image2'))
        figs = f'<div class="fig-pair">{figure(im, it_t, rel, lang)}{figure(im2, it_t, rel, lang)}</div>' if im and im2 else figure(im, it_t, rel, lang)
        # official site and social accounts of the thing the item is about (each checked on the official site)
        follow = ''.join(f'<a class="btn small" href="{esc(l["u"])}" rel="noopener" target="_blank">{esc(L("official_site", lang) if l.get("k") == "site" else l.get("k", "").capitalize())}'
                         f'{(" " + esc(l["h"])) if l.get("h") else ""} ↗</a>' for l in it.get('links') or [])
        follow = f'<p class="pi-follow">{follow}</p>' if follow else ''
        items.append(f'<li class="pi" id="{sid}"><span class="pi-n">{i:02d}</span><h2>{esc(it_t)}</h2>{figs}{paras(it.get("text"), lang)}{follow}{link}</li>')
    cta = ''
    if po.get('cta') and po['cta'].get('route') in ROUTES:
        c = po['cta']
        cta = f'<p class="post-cta"><a class="btn big" href="{rel}{ROUTES[c["route"]][lang]}{("#" + c["hash"]) if c.get("hash") else ""}">{esc(T(c["label"], lang))} →</a></p>'
    cover = media_img(po.get('image'))
    others = [x for x in POSTS if x['slug'] != po['slug']]
    idx = next((i for i, x in enumerate(POSTS) if x['slug'] == po['slug']), 0)
    nxt = (others[idx:] + others[:idx])[:3]
    main = (figure(cover, t, rel, lang, 'fig hero-fig', True) + f'<div class="post-intro">{paras(po.get("intro"), lang)}</div>'
            + f'<ol class="post-items">{"".join(items)}</ol>' + paras(po.get('outro'), lang) + cta + sources_block(srcs, lang))
    body = (page_head(lang, path, 'blog', esc(t), esc(dek), post_date(po, lang), t) + doc_layout(lang, path, toc, main)
            + f'<section class="wrap block"><h2 class="line-h">{esc(L("related", lang))}</h2><div class="grid cards">{"".join(post_card(x, lang, path) for x in nxt)}</div></section>')
    ld = {'@context': 'https://schema.org', '@type': 'BlogPosting', 'headline': t, 'description': dek, 'url': BASE + path,
          'inLanguage': HTML_LANG[lang], 'datePublished': po['date'], 'dateModified': po['date'],
          'author': BIBLIOVERSE, 'publisher': BIBLIOVERSE}
    cv = post_cover(po)
    if cv:
        ld['image'] = BASE + cv['src']
    page(lang, path, 'blog', site_title(t, lang), dek, body, ld, '', (BASE + cv['src']) if cv else None)


# ================================================================ other =======

def home_page(lang):
    key = 'home'
    path = ROUTES[key][lang]
    rel = rel_prefix(path)
    title, desc = T(UI['site_title'], lang), T(UI['site_desc'], lang)
    h = HOME
    nums = ''.join(f'<div class="num"><b>{esc(T(n["v"], lang))}</b><span>{esc(T(n["l"], lang))}</span></div>' for n in h.get('numbers', []))
    pillars = ''.join(f'<div class="pillar {pk}"><h2>{esc(T(UI["pillars"][pk], lang))}</h2><p>{esc(T(UI["pillar_desc"][pk], lang))}</p>'
                      f'<div class="plinks">{"".join(f"<a href=\"{rel}{ROUTES[k][lang]}\">{esc(nav_label(k, lang))}</a>" for k in NAV_GROUPS[pk])}</div></div>' for pk in ('know', 'do', 'live'))
    feat = [PLACE_BY_SLUG[s] for s in h.get('featured', []) if s in PLACE_BY_SLUG]
    feat_cards = ''.join(place_card(p, lang, path) for p in feat)
    tiles = []
    for s in SECTIONS:
        cover = section_cover(s)
        bg = f' style="--tile-img:url({rel}{cover["src"]})"' if cover else ''
        tiles.append(f'<a class="tile {s}{" has-img" if cover else ""}" href="{rel}{ROUTES[s][lang]}"{bg}><b>{len(sec_items(s))}</b><span>{esc(nav_label(s, lang))}</span></a>')
    ev_cover = next((im for im in [event_img(e) for k in ('new-years-eve-fireworks', 'riverfire', 'brisbane-festival') for e in EVENTS if e.get('slug') == k] + [major_img(m) for m in MAJOR_LIST] if im), None)
    ev_bg = f' style="--tile-img:url({rel}{ev_cover["src"]})"' if ev_cover else ''
    tiles.append(f'<a class="tile events{" has-img" if ev_cover else ""}" href="{rel}{ROUTES["events"][lang]}"{ev_bg}><b>{len(EVENTS)}</b><span>{esc(nav_label("events", lang))}</span></a>')
    blog = (f'<div class="band"><section class="wrap block rv"><div class="sec-h"><h2 class="line-h">Blog</h2><a href="{rel}{ROUTES["blog"][lang]}">{esc(L("all_posts", lang))} →</a></div>'
            f'<div class="grid cards four-up">{"".join(post_card(po, lang, path) for po in latest_posts(4))}</div></section></div>')
    ld = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'WebSite', '@id': BASE + '#website', 'url': BASE, 'name': 'Brisbanised', 'alternateName': ['Brisbanised: the encyclopedia and guide to Brisbane'], 'inLanguage': ['en-AU', 'pt-BR'],
         'publisher': BIBLIOVERSE, 'sameAs': [u for _, u, _ in BZ_SOCIAL],
         'potentialAction': {'@type': 'SearchAction', 'target': BASE + ROUTES['az']['en'] + '?q={search_term_string}', 'query-input': 'required name=search_term_string'}},
        {'@type': 'WebPage', '@id': BASE + served(path) + '#page', 'url': BASE + served(path), 'name': title, 'description': desc, 'inLanguage': HTML_LANG[lang],
         'isPartOf': {'@id': BASE + '#website'}, 'about': {'@type': 'City', 'name': 'Brisbane', 'sameAs': 'https://en.wikipedia.org/wiki/Brisbane'}, 'dateModified': TODAY}]}
    body = f'''
<section class="hero" id="hero">
  <div class="wrap hero-in">
    <div class="hero-text">
      <h1>{T(h['h1'], lang)}</h1>
      <p class="lede">{esc(T(h['lede'], lang))}</p>
      <div class="actions"><a class="btn" href="{rel}{ROUTES['visit'][lang]}">{esc(L('explore', lang))}</a><a class="btn ghost" href="{rel}{ROUTES['bucket'][lang]}">{esc(nav_label('bucket', lang))}</a></div>
      {social_row(lang, 'soc-hero')}
    </div>
  </div>
  <figure class="hero-art"><img src="{rel}images/hero-art-1400.webp" srcset="{rel}images/hero-art-800.webp 800w, {rel}images/hero-art-1400.webp 1400w" sizes="(min-width: 900px) 65vw, 100vw" width="1400" height="970" fetchpriority="high" alt="{esc(L('hero_art_alt', lang))}"/></figure>
</section>
<div class="band lime"><section class="wrap numbers rv" aria-label="{esc(L('in_numbers', lang))}">{nums}</section></div>
<div class="band"><section class="wrap pillars rv">{pillars}</section></div>
<div class="band"><section class="wrap block rv"><h2 class="line-h">{esc(L('featured', lang))}</h2><div class="grid cards feat-grid feat-even">{feat_cards}</div></section></div>
<div class="band cyan"><section class="wrap tiles rv">{''.join(tiles)}</section></div>
<div class="band pink"><section class="wrap coming rv"><h2 class="line-h">{esc(L('coming_up', lang))}</h2><div class="grid cards four-up" data-coming></div></section></div>
{blog}
<div class="band"><section class="wrap block home-live rv"><h2 class="line-h">{esc(nav_label('live', lang))}</h2>{widgets(lang, path, True)}</section></div>
<div class="band"><section class="wrap intro rv">{paras(h.get('intro'), lang)}</section></div>
'''
    page(lang, path, key, title, desc, body, ld)


def plain_page(key, lang):
    """A page of text sections with no sources: About and Privacy."""
    path = ROUTES[key][lang]
    a = ARTICLES[key]
    title, desc = page_title(key, lang), T(a.get('lede'), lang)
    secs, toc = article_sections(a, lang)
    main = ''.join(secs) + (checked_line(a['checked'], lang) if a.get('checked') else '')
    page(lang, path, key, title, desc, page_head(lang, path, key, esc(nav_label(key, lang)), esc(desc)) + doc_layout(lang, path, toc, main))


def not_found():
    body = '<section class="page-head wrap"><h1>404</h1><p class="lede">This page does not exist. · Esta página não existe.</p><p><a class="btn" href="/">Brisbanised (English)</a> <a class="btn ghost" href="/pt/">Brisbanised (Português)</a></p></section>'
    html = head('en', '404.html', '404 · Brisbanised', 'Page not found') + header('en', '404.html', '404') + body + footer('en', '404.html')
    # GitHub Pages serves this file at any missing address, so its links must start from the root, not from the page
    html = re.sub(r'\b((?:href|src|action)=")(?![a-z]+:|/|#)', r'\1/', html).replace('="/./"', '="/"').replace('data-rel=""', 'data-rel="/"')
    write('404.html', html.replace('<head>', '<head>\n<meta name="robots" content="noindex"/>', 1))


# ================================================================ assets ======

def index_entries(lang):
    """Everything the search box can find, in search order, as (group, name, kind, path, extra).
    The A-Z page lists the same entries minus the groups in AZ_SKIP (article sections and table rows)."""
    out = []

    def add(group, name, kind, path, extra=''):
        out.append((group, name, kind, path, extra))
    for p in PLACES:
        add('place', T(p['name'], lang), type_label(p['type'], lang), path_of('place', p, lang), p.get('suburb', ''))
    for e in EVENTS:
        add('event', T(e['name'], lang), T(UI['labels']['az_kinds']['event'], lang), path_of('event', e, lang), T(e.get('when'), lang))
    for po in POSTS:
        add('post', T(po['title'], lang), 'Blog', path_of('post', po, lang))
    for t in TIMELINE:
        add('history', T(t['title'], lang), f"{T(UI['labels']['az_kinds']['history'], lang)} · {year_label(t, lang)}", f"{ROUTES['history'][lang]}#y{t['year']}")
    for a in BIO_LIST:
        add('bio', T(a['name'], lang), nav_label(a['_kind'], lang), path_of(a['_kind'], a, lang), a.get('sci', ''))
    for keys in list(NAV_GROUPS.values()) + [['az']]:
        for k in keys:
            add('page', nav_label(k, lang), T(UI['labels']['az_kinds']['page'], lang), ROUTES[k][lang])
    for k in ('transport', 'driving', 'climate', 'living', 'weather', 'work', 'taxes', 'documents', 'waste'):
        rk = 'live' if k == 'living' else k
        for i, s in enumerate(ARTICLES[k].get('sections', [])):
            add('section', T(s['h'], lang), nav_label(rk, lang), f"{ROUTES[rk][lang]}#{s.get('id') or 's' + str(i + 1)}")
    for x in LOCS:
        add('suburb', x['name'], loc_kind(x, lang), path_of('suburb', x, lang), x.get('postcode', ''))
    for n in NBS:
        add('beyond', n['name'], L('beyond', lang), path_of('beyond', n, lang), n.get('lga', ''))
    for g in GEO['lgas']:
        add('council', council_name(g, lang), L('lga', lang), path_of('council', g, lang), g.get('seat', ''))
    for x in PEOPLE:
        add('person', x['name'], person_cat_label(x, lang), f"{ROUTES['people'][lang]}#{x['slug']}", T(x.get('role'), lang))
    music_index(lang, add)
    for m in MAJOR_LIST:
        add('major', T(m['name'], lang), L('major_h', lang), path_of('major', m, lang), str(m.get('year', '')))
    for th in TL_THEMES:
        add('timeline', T(th['name'], lang), L('tl_kind', lang), path_of('timeline', th, lang), tl_span(th))
        for e, i in zip(th['entries'], tl_ids(th['entries'])):
            add('tl_entry', T(e['title'], lang), f"{T(th['name'], lang)} · {year_label(e, lang)}", f"{path_of('timeline', th, lang)}#{i}")
    skate_index(lang, add)
    itineraries_index(lang, add)
    for x in DOGS['rows']:
        add('dogs', T(x['name'], lang), type_label('dog-' + x['kind'], lang), f"{ROUTES['dogs'][lang]}#{x['slug']}", x.get('suburb', ''))
    for g, x in edu_items():
        add('school', x['name'], T(UI['edu_types'].get(x.get('type'), {'en': ''}), lang), f"{ROUTES['education'][lang]}#{x['slug']}", x.get('suburb', ''))
    for x in BUILDINGS['items']:
        if not site_place_for(x['name'], x.get('wiki')):
            add('building', x['name'], nav_label('buildings', lang), ROUTES['buildings'][lang], x.get('suburb', ''))
    return out


def search_index(lang):
    """Rows for the search box (script.js reads them as [name, kind, url, extra]); localities show their postcode."""
    return [[n, f'{k} · {x}' if g == 'suburb' else k, p, x] for g, n, k, p, x in index_entries(lang)]


def data_js():
    sk = skate_page_slugs()
    items = [{'slug': p['slug'], 's': p['section'], **({'a': list(p.get('also') or []) + (['skate'] if p['slug'] in sk else [])} if p.get('also') or p['slug'] in sk else {}), 't': p['type'], 'n': p['name'], 'sub': p.get('suburb', ''),
              'lat': p['lat'], 'lng': p['lng'], 'u': {lg: path_of('place', p, lg) for lg in LANGS}, 'b': p.get('bucket'), 'sum': p.get('summary'),
              'img': (place_img(p['slug']) or {}).get('src')} for p in PLACES if 'lat' in p]
    items += [{'slug': x['slug'], 's': 'dogs', 't': 'dog-' + x['kind'], 'n': x['name'], 'sub': x.get('suburb', ''), 'lat': x['lat'], 'lng': x['lng'],
               'u': {lg: f"{ROUTES['dogs'][lg]}#{x['slug']}" for lg in LANGS}, 'sum': x.get('note')} for x in DOGS['rows']]
    items += skate_map_items()
    events = [{'slug': e['slug'], 'n': e['name'], 'm': e.get('months', []), 'w': e.get('when'), 'k': e.get('kind'), 'sum': e.get('summary'),
               'u': {lg: path_of('event', e, lg) for lg in LANGS}} for e in EVENTS]
    ui = {'types': UI['types'], 'labels': UI['labels'], 'months': UI['months']}
    data = {'items': items, 'events': events, 'cal': cal_data(), 'ui': ui,
            'search': {lg: search_index(lg) for lg in LANGS}}
    write('data.js', 'window.BNE=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n')


def all_paths():
    return ([r[lg] for r in ROUTES.values() for lg in LANGS]
            + [path_of(kind, x, lg) for kind, items in ITEMS.items() for x in items for lg in LANGS])


PAGE_DATES = os.path.join(ROOT, 'tools', 'page_dates.json')


REDIRECTS = load('redirects.json')['pages'] if os.path.exists(os.path.join(DATA, 'redirects.json')) else {}


def redirects():
    """GitHub Pages has no server redirects: each moved address gets a page that points to the new one
    (canonical + refresh), kept out of the sitemap and the index."""
    for old, new in REDIRECTS.items():
        lg = 'pt' if old.startswith('pt/') else 'en'
        write(old, f'<!DOCTYPE html><html lang="{HTML_LANG[lg]}"><head><meta charset="utf-8"/><title>Brisbanised</title><link href="{BASE}{new}" rel="canonical"/>'
                   f'<meta content="noindex" name="robots"/><meta content="0; url=/{new}" http-equiv="refresh"/></head>'
                   f'<body><a href="/{new}">{BASE}{new}</a></body></html>\n')


def sitemap():
    """lastmod is the day a page's content last changed (tools/page_dates.json keeps each page's hash and that day),
    not the build day: a sitemap that marks every page as new on every build teaches search engines to ignore it."""
    old = json.load(open(PAGE_DATES, encoding='utf-8')) if os.path.exists(PAGE_DATES) else {}
    dates = {}
    for u in all_paths():
        h = PAGE_HASH.get(u)
        dates[u] = old[u] if u in old and (h is None or old[u][0] == h) else [h, TODAY]
    with open(PAGE_DATES, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(dates, f, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
        f.write('\n')
    body = ''.join(f'<url><loc>{BASE}{served(u)}</loc><lastmod>{dates[u][1]}</lastmod></url>' for u in all_paths())
    write('sitemap.xml', f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>\n')
    write('robots.txt', f'User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n')


def manifest():
    m = {'name': 'Brisbanised', 'short_name': 'Brisbanised', 'start_url': '/', 'scope': '/', 'display': 'standalone',
         'background_color': '#ffffff', 'theme_color': '#2A5AEA', 'lang': 'en-AU',
         'icons': [{'src': '/images/icon-192.png', 'sizes': '192x192', 'type': 'image/png'}, {'src': '/images/icon-512.png', 'sizes': '512x512', 'type': 'image/png'},
                   {'src': '/images/icon-maskable-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'}, {'src': '/images/icon.svg', 'sizes': 'any', 'type': 'image/svg+xml'}]}
    write('manifest.webmanifest', json.dumps(m, ensure_ascii=False, indent=1))
    write('service-worker.js', f'''const V='bne-{VERSION}';const CORE=['/','/styles.css?v={VERSION}','/script.js?v={VERSION}','/data.js?v={VERSION}','/images/icon.svg','/fonts/Basteleur-Bold.woff2','/fonts/Basteleur-Moonlight.woff2','/fonts/Questrial-Regular.woff2'];
self.addEventListener('install',e=>{{e.waitUntil(caches.open(V).then(c=>c.addAll(CORE)).then(()=>self.skipWaiting()))}});
self.addEventListener('activate',e=>{{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==V).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))}});
self.addEventListener('fetch',e=>{{const u=new URL(e.request.url);if(e.request.method!=='GET'||u.origin!==location.origin)return;
e.respondWith(fetch(e.request).then(r=>{{const c=r.clone();caches.open(V).then(x=>x.put(e.request,c));return r}}).catch(()=>caches.match(e.request).then(r=>r||caches.match('/'))))}});
''')
    write('sw-register.js', "if('serviceWorker' in navigator&&location.protocol==='https:'){window.addEventListener('load',()=>navigator.serviceWorker.register('/service-worker.js').catch(()=>{}))}\n")


def llms():
    out = [f"# Brisbanised · to know, to do, to live\n\n> {T(UI['site_desc'], 'en')}\n",
           "English at the root, Portuguese under /pt/. Every entry cites its sources.\n"]
    for s in SECTIONS:
        out.append(f"\n## {nav_label(s, 'en')} ({BASE}{ROUTES[s]['en']})\n")
        out += [f"- [{T(p['name'], 'en')}]({BASE}{path_of('place', p, 'en')}): {T(p.get('summary'), 'en')}" for p in PLACES if p['section'] == s]
    out += music_llms()
    out += numbers_llms()
    out += skate_llms()
    out += itineraries_llms()
    out += roadtrip_llms()
    out.append(f"\n## {nav_label('dogs', 'en')} ({BASE}{ROUTES['dogs']['en']})\n")
    out += [f"- {T(x['name'], 'en')} ({'dog beach' if x['kind'] == 'beach' else 'dog park'}, {x.get('suburb', '')}): {T(x.get('note'), 'en')}" for x in DOGS['rows']]
    out.append(f"\n## {nav_label('events', 'en')} ({BASE}{ROUTES['events']['en']})\n")
    out += [f"- [{T(e['name'], 'en')}]({BASE}{path_of('event', e, 'en')}): {T(e.get('when'), 'en')}. {T(e.get('summary'), 'en')}" for e in EVENTS]
    out += ig_llms('en')
    out.append(f"\n## Blog ({BASE}{ROUTES['blog']['en']})\n")
    out += [f"- [{T(po['title'], 'en')}]({BASE}{path_of('post', po, 'en')}): {T(po.get('dek'), 'en')}" for po in POSTS]
    out.append('\n## Pages\n')
    out += [f"- [{nav_label(k, 'en')}]({BASE}{ROUTES[k]['en']})" for keys in list(NAV_GROUPS.values()) + [['az']] for k in keys]
    write('llms.txt', '\n'.join(out) + '\n')
    for lg in LANGS:
        full = [f"# {T(UI['site'], lg)} · {T(UI['tagline'], lg)}\n"]
        for s in SECTIONS:
            full.append(f"\n## {nav_label(s, lg)}\n")
            for p in PLACES:
                if p['section'] == s:
                    full.append(f"\n### {T(p['name'], lg)}\n{type_label(p['type'], lg)} · {p.get('suburb', '')}\n\n{strip_tags(T(p.get('desc'), lg))}\n")
                    full += [f"- {strip_tags(T(f, lg))}" for f in p.get('facts', [])]
        full.append(f"\n## {nav_label('events', lg)}\n")
        for e in EVENTS:
            full.append(f"\n### {T(e['name'], lg)}\n{T(e.get('when'), lg)}\n\n{strip_tags(T(e.get('desc'), lg))}\n")
            if e.get('first_nations'):
                full.append(f"{L('first_nations', lg)}: {strip_tags(T(e['first_nations'], lg))}\n")
        full.append(f"\n## {nav_label('history', lg)}\n")
        full += [f"- {year_label(t, lg)}: {T(t['title'], lg)}. {strip_tags(T(t['text'], lg))}" for t in TIMELINE]
        full.append(f"\n## {L('major_h', lg)}\n")
        for m in MAJOR_LIST:
            full.append(f"\n### {T(m['name'], lg)}\n{T(m.get('dates'), lg)}\n\n{strip_tags(T(m.get('desc'), lg))}\n")
        full += itineraries_full(lg)
        full += ig_llms(lg)
        full.append(f"\n## {nav_label('people', lg)}\n")
        full += [f"- {x['name']} ({T(x['role'], lg)}; {T(x.get('tie'), lg)}): {strip_tags(T(x['desc'], lg))}" for x in PEOPLE]
        for k, a in sorted(ARTICLES.items()):
            if k in ('history', 'about', 'privacy'):
                continue
            full.append(f"\n## {T(a['title'], lg)}\n\n{T(a.get('lede'), lg)}\n")
            for s in a.get('sections', []):
                full.append(f"\n### {T(s['h'], lg)}\n\n{strip_tags(T(s.get('p'), lg))}\n")
                full += [f"- {strip_tags(T(x, lg))}" for x in s.get('list', [])]
        for po in POSTS:
            full.append(f"\n## {T(po['title'], lg)}\n\n{strip_tags(T(po.get('intro'), lg))}\n")
            full += [f"- {T(it['title'], lg)}: {strip_tags(T(it.get('text'), lg))}" for it in po.get('items', [])]
        write('llms-full.txt' if lg == 'en' else 'pt/llms-full.txt', '\n'.join(full) + '\n')


# ================================================================ main ========

def check():
    problems, slugs = [], set()
    for p in PLACES:
        for k in ('slug', 'section', 'type', 'name', 'summary', 'desc', 'sources'):
            if k not in p:
                problems.append(f"{p.get('slug', '?')}: missing {k}")
        if p['slug'] in slugs:
            problems.append(f"duplicate slug {p['slug']}")
        slugs.add(p['slug'])
        if p.get('section') not in SECTIONS:
            problems.append(f"{p['slug']}: bad section")
        if p.get('type') not in UI['types']:
            problems.append(f"{p['slug']}: unknown type {p.get('type')}")
    for po in POSTS:
        for it in po.get('items', []):
            if it.get('place_slug') and it['place_slug'] not in PLACE_BY_SLUG:
                problems.append(f"post {po['slug']}: unknown place_slug {it['place_slug']}")
    missing_media = sorted({x for x in [po.get('image') for po in POSTS] + [it.get('image') for po in POSTS for it in po.get('items', [])]
                            + [a.get('image') for a in BIO_LIST] + [m.get('image') for m in MAJOR_LIST] if x and x not in MEDIA})
    if missing_media:
        problems.append(f'{len(missing_media)} Commons images not downloaded yet (run tools/media.py)')
    return problems


def clean():
    """After writing: remove the pages of the item folders that this run did not write (items renamed or dropped).
    Running it last, not first, means an interrupted or overlapping build never leaves the site with pages missing."""
    for d in {d for folders in DIRS.values() for d in folders.values()}:
        full = os.path.join(ROOT, d)
        if not os.path.isdir(full):
            continue
        for f in os.listdir(full):
            if f.endswith('.html') and f'{d}/{f}'.replace('\\', '/') not in WRITTEN:
                os.remove(os.path.join(full, f))


def check_subtxt():
    out = []
    slugs = {x['slug'] for x in LOCS}
    for s, d in SUBTXT.items():
        if s not in slugs:
            out.append(f'suburbs/{s}.json: no locality with this slug')
        for k in ('intro',):
            if not all((d.get(k) or {}).get(lg) for lg in LANGS):
                out.append(f'suburbs/{s}.json: {k} missing a language')
        if len(d.get('sources') or []) < 2:
            out.append(f'suburbs/{s}.json: fewer than 2 sources')
        for kf in d.get('known_for', []):
            if not all(kf.get(lg) for lg in LANGS):
                out.append(f'suburbs/{s}.json: known_for line missing a language')
    return out


def check_people():
    out, seen = [], set()
    for x in PEOPLE:
        s = x.get('slug')
        if not s or s in seen:
            out.append(f'people: missing or duplicate slug {s} ({x.get("name")})')
        seen.add(s)
        for c in [x.get('cat')] + list(x.get('also_cats') or []):
            if c not in UI['people_cats']:
                out.append(f'people/{s}: unknown category {c}')
        for k in ('role', 'desc'):
            if not all((x.get(k) or {}).get(lg) for lg in LANGS):
                out.append(f'people/{s}: {k} missing a language')
        if len(x.get('sources') or []) < (1 if x.get('one_source') else 2):  # one_source: a written reason why a single source is accepted
            out.append(f'people/{s}: fewer than 2 sources')
    return out


def main():
    probs = check() + check_subtxt() + check_people() + check_music() + check_numbers() + check_skate() + check_roadtrip(B=sys.modules[__name__]) + check_itineraries(B=sys.modules[__name__]) + [f'skate: no place {sl}' for sl in skate_page_slugs() if sl not in PLACE_BY_SLUG]
    for p in probs:
        print('WARN', p)
    for lg in LANGS:
        home_page(lg)
        visit_page(lg)
        for s in SECTIONS:
            section_page(s, lg)
        for p in PLACES:
            detail_page(p, lg)
        events_page(lg)
        for e in EVENTS:
            event_page(e, lg)
        for m in MAJOR_LIST:
            major_page(m, lg)
        map_page(lg)
        bucket_page(lg)
        history_page(lg)
        timelines_page(lg)
        for th in TL_THEMES:
            timeline_theme_page(th, lg)
        geography_page(lg)
        for x in LOCS:
            suburb_page(x, lg)
        for n in NBS:
            beyond_page(n, lg)
        for g in GEO['lgas']:
            council_page(g, lg)
        article_page('climate', lg)
        wildlife_page(lg)
        wildlife_page(lg, 'flora')
        for a in BIO_LIST:
            animal_page(a, lg)
        sites_page(lg)
        follow_page(lg)
        awards_page(lg)
        people_page(lg)
        music_page(lg)
        numbers_page(lg)
        education_page(lg)
        dogs_page(lg)
        skate_page(lg)
        roadtrip_page(lg)
        itineraries_page(lg)
        for t in TOURS:
            tour_page(t, lg)
        heritage_page(lg)
        facts_page(lg)
        buildings_page(lg)
        az_page(lg)
        live_page(lg)
        for k in ('transport', 'driving', 'work', 'taxes', 'documents', 'waste'):
            article_page(k, lg)
        weather_page(lg)
        calendar_page(lg)
        news_page(lg)
        blog_page(lg)
        for po in POSTS:
            post_page(po, lg)
        plain_page('about', lg)
        plain_page('privacy', lg)
    not_found()
    data_js()
    redirects()
    sitemap()
    manifest()
    llms()
    write('CNAME', 'brisbanised.com\n')
    clean()
    print(f'built {len(PLACES)} places, {len(EVENTS)} events, {len(POSTS)} posts, {len(ANIMAL_LIST)} animals, {len(PLANT_LIST)} plants, {len(PEOPLE)} people, {len(LOCS)} suburbs ({len(SUBTXT)} described), {len(NBS)} neighbours, {len(ARTICLES)} articles, '
          f'{len(probs)} warnings')


if __name__ == '__main__':
    main()
