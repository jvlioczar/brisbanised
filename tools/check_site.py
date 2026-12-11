"""Scan the generated site: broken internal links, leftover placeholders, empty titles, wrong lang.
Usage: python tools/check_site.py   (after build.py)"""
import functools, glob, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
# skip the generator, the social-video projects and the Google Search Console ownership file (googleXXXX.html is not a page)
pages = [p.replace(os.sep, '/') for p in glob.glob('**/*.html', recursive=True) if not p.startswith(('tools', '_social')) and not re.fullmatch(r'google[0-9a-f]+\.html', p)]
bad_links, flags = set(), []
exists = functools.lru_cache(maxsize=None)(os.path.exists)  # the same few thousand targets are checked hundreds of thousands of times
for p in pages:
    s = open(p, encoding='utf-8').read()
    base = os.path.dirname(p)
    for h in re.findall(r'href="([^"#?]*)(?:[#?][^"]*)?"', s):
        if not h or h.startswith(('http', 'mailto:', 'data:')):
            continue
        t = h.lstrip('/') if h.startswith('/') else os.path.normpath(os.path.join(base, h)).replace(os.sep, '/')
        if t in ('', '.') or h.endswith('/'):  # a folder is served by its index.html
            t = 'index.html' if t in ('', '.') else t.rstrip('/') + '/index.html'
        if not exists(t):
            bad_links.add((p, h))
    body = re.sub(r'<script.*?</script>', '', s.split('</head>', 1)[-1], flags=re.S)
    body = re.sub(r'<style.*?</style>', '', body, flags=re.S)
    for pat in ('PLACEHOLDER', 'undefined', '>None<', '="None"', 'TODO', '{{', '}}'):
        if pat in body:
            flags.append((p, pat))
    t = re.search(r'<title>(.*?)</title>', s)
    if not t or not t.group(1).strip():
        flags.append((p, 'empty title'))
    if p.startswith('pt/') and 'lang="pt-BR"' not in s:
        flags.append((p, 'lang'))
print('pages', len(pages), '(en', len([p for p in pages if not p.startswith('pt/')]), '/ pt', len([p for p in pages if p.startswith('pt/')]), ')')
print('broken internal links', len(bad_links))
for x in sorted(bad_links)[:30]:
    print('  ', x)
print('flags', len(flags))
for x in flags[:30]:
    print('  ', x)
sys.exit(1 if bad_links or flags else 0)
