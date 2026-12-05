# -*- coding: utf-8 -*-
"""Find official social media accounts for people on the People page, from Wikidata.

    python tools/social.py

For every person whose links include an English Wikipedia article, look up the article's Wikidata
item and read the account properties recorded for that exact person (Instagram, X/Twitter, TikTok,
YouTube, Facebook, Bluesky). Statements with deprecated rank or an end date are skipped, and so are
people who have died. Nothing is matched by name, so a namesake can never be linked by mistake.
Results go to tools/data/people_social.json ({slug: [{"t": "Instagram", "u": "..."}]}), which
build.py merges into each person's links. Re-run any time; the file is rewritten.
"""
import glob
import io
import json
import os
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'tools', 'data')
UA = {'User-Agent': 'brisbanised-site-builder/1.0 (static site; social link check)'}
PROPS = [  # Wikidata property, label, URL pattern
    ('P2003', 'Instagram', 'https://www.instagram.com/{}/'),
    ('P2002', 'X (Twitter)', 'https://x.com/{}'),
    ('P7085', 'TikTok', 'https://www.tiktok.com/@{}'),
    ('P2397', 'YouTube', 'https://www.youtube.com/channel/{}'),
    ('P2013', 'Facebook', 'https://www.facebook.com/{}'),
    ('P12361', 'Bluesky', 'https://bsky.app/profile/{}'),
]


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
        return json.load(r)


def chunks(xs, n):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def main():
    people = []
    for f in sorted(glob.glob(os.path.join(DATA, 'people', '*.json'))):
        people += json.load(io.open(f, encoding='utf-8')).get('people', [])
    title_of = {}
    for x in people:
        if x.get('died'):
            continue
        for l in x.get('links', []):
            u = l.get('u', '')
            if u.startswith('https://en.wikipedia.org/wiki/'):
                title_of[x['slug']] = urllib.parse.unquote(u.rsplit('/wiki/', 1)[1]).replace('_', ' ')
                break
    # Wikipedia title -> Wikidata item (follows redirects)
    qid_of_title = {}
    titles = sorted(set(title_of.values()))
    for part in chunks(titles, 50):
        q = 'https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode(
            {'action': 'query', 'prop': 'pageprops', 'ppprop': 'wikibase_item', 'redirects': 1, 'format': 'json', 'titles': '|'.join(part)})
        d = get(q)['query']
        alias = {r['from']: r['to'] for r in d.get('redirects', [])}
        alias.update({n['from']: n['to'] for n in d.get('normalized', [])})
        found = {p['title']: p.get('pageprops', {}).get('wikibase_item') for p in d['pages'].values()}
        for t in part:
            tt = alias.get(alias.get(t, t), alias.get(t, t))
            qid_of_title[t] = found.get(tt)
        time.sleep(1)
    qids = sorted({q for q in qid_of_title.values() if q})
    claims = {}
    for part in chunks(qids, 50):
        q = 'https://www.wikidata.org/w/api.php?' + urllib.parse.urlencode(
            {'action': 'wbgetentities', 'ids': '|'.join(part), 'props': 'claims', 'format': 'json'})
        for qid, ent in get(q).get('entities', {}).items():
            claims[qid] = ent.get('claims', {})
        time.sleep(1)
    out = {}
    for slug, t in sorted(title_of.items()):
        qid = qid_of_title.get(t)
        if not qid:
            continue
        links = []
        for prop, label, pat in PROPS:
            for st in claims.get(qid, {}).get(prop, []):
                if st.get('rank') == 'deprecated' or 'P582' in st.get('qualifiers', {}):
                    continue
                v = st.get('mainsnak', {}).get('datavalue', {}).get('value')
                if isinstance(v, str) and v:
                    links.append({'t': label, 'u': pat.format(urllib.parse.quote(v, safe='._-@'))})
                    break  # one account per network
        if links:
            out[slug] = links
    json.dump(out, io.open(os.path.join(DATA, 'people_social.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'people with Wikipedia: {len(title_of)}; with Wikidata item: {sum(1 for t in title_of.values() if qid_of_title.get(t))}; with social accounts: {len(out)}')
    for slug, ls in list(out.items())[:8]:
        print('  ', slug, [l['t'] for l in ls])


if __name__ == '__main__':
    main()
