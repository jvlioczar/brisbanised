# -*- coding: utf-8 -*-
"""Routes for the itineraries: every leg between two stops, and the trip from the city and back, with times and the
line to draw on the map.

    python tools/itinerary_routes.py           # only tours whose stops or legs changed
    python tools/itinerary_routes.py --all     # every tour again

Walking: the public OSRM server of FOSSGIS (routing.openstreetmap.de, foot profile, OpenStreetMap data).
Bus, train, CityCat and ferry: Translink's timetable (GTFS), through tools/transit.py.
Legs given with a fixed "min" in the data (services that are not in Translink's timetable) are kept as they are.

Writes tools/data/itinerary_routes.json:
    {tour slug: {"sig": ..., "legs": [leg, ...], "from": [hop, ...], "back": [hop, ...]}}
    walk leg:    {"mode": "walk", "km", "min", "segs": [{"line", "d": false}]}
    transit leg: {"mode", "routes", "board", "alight", "ride", "every", "walk1", "walk2", "min", "segs": [...]}
                 (walk1 / walk2: minutes on foot to the first stop and from the last one; "d": true for the ride)
"""
import hashlib
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import transit as TR  # noqa: E402

DATA = os.path.join(HERE, 'data')
OUT = os.path.join(DATA, 'itinerary_routes.json')
UA = TR.UA
URL = 'https://routing.openstreetmap.de/routed-foot/route/v1/foot/{a};{b}?overview=full&geometries=geojson'


def places():
    out = {}
    for f in sorted(os.listdir(os.path.join(DATA, 'places'))):
        if f.endswith('.json'):
            for p in json.load(open(os.path.join(DATA, 'places', f), encoding='utf-8')):
                out[p['slug']] = p
    return out


def simplify(pts, tol=0.00004):
    """Douglas-Peucker on [lat, lng] points (tolerance in degrees, about 4 m)."""
    if len(pts) < 3:
        return pts
    (ax, ay), (bx, by) = pts[0], pts[-1]
    dx, dy = bx - ax, by - ay
    n = (dx * dx + dy * dy) ** .5 or 1e-12
    far, idx = 0, 0
    for i, (x, y) in enumerate(pts[1:-1], 1):
        d = abs(dy * (x - ax) - dx * (y - ay)) / n
        if d > far:
            far, idx = d, i
    if far <= tol:
        return [pts[0], pts[-1]]
    return simplify(pts[:idx + 1], tol)[:-1] + simplify(pts[idx:], tol)


def walk(a, b):
    """On foot from a to b ((lat, lng) pairs): {km, min, line}; None when they are a few metres apart."""
    if TR.dist(a, b) < 40:
        return None
    u = URL.format(a=f'{a[1]},{a[0]}', b=f'{b[1]},{b[0]}')
    r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40))['routes'][0]
    time.sleep(1)
    line = [[round(y, 5), round(x, 5)] for x, y in r['geometry']['coordinates']]
    return {'km': round(r['distance'] / 1000, 2), 'min': max(1, round(r['duration'] / 60)), 'line': simplify(line)}


def ride(T, a, b, spec, day, hub=False):
    """A bus / train / ferry hop from a to b, with the walks at each end."""
    r = T.leg(a, b, spec['mode'], day, hub=hub, board=spec.get('board'), alight=spec.get('alight'))
    if not r:
        sys.exit(f'no direct {spec["mode"]} found from {a} to {b} ({spec}); pin "board" / "alight" or change the leg')
    return r


def finish(T, legs):
    """Walks at both ends, the ride's line, and the total minutes."""
    T.add_shapes([lg['_r'] for lg in legs if lg.get('_r')])
    out = []
    for lg in legs:
        r = lg.pop('_r', None)
        if r is None:
            out.append(lg)
            continue
        a, b, hub = lg.pop('_a'), lg.pop('_b'), lg.pop('_hub')
        w1 = None if hub else walk(a, r['board_ll'])
        w2 = walk(r['alight_ll'], b) if b else None
        segs = ([{'line': w1['line'], 'd': False}] if w1 else []) + [{'line': TR_simplify(r['shape']), 'd': True}] + ([{'line': w2['line'], 'd': False}] if w2 else [])
        out.append({'mode': lg['mode'], 'routes': r['routes'], 'headsign': r['headsign'], 'board': r['board'], 'alight': r['alight'],
                    'ride': r['ride'], 'every': r['every'], 'walk1': w1['min'] if w1 else 0, 'walk2': w2['min'] if w2 else 0,
                    'min': (w1['min'] if w1 else 0) + r['ride'] + (w2['min'] if w2 else 0), 'segs': segs, 'end': list(r['alight_ll'])})
    return out


def TR_simplify(line):
    return simplify(line, 0.00008)


def pt(p):
    return (p['lat'], p['lng'])


def stop(P, s):
    """The place of a stop, or the stop's own spot (a point without a page)."""
    return P[s['place']] if s.get('place') else s['spot']


def sig(t):
    return hashlib.sha1(json.dumps([t['stops'], t['legs'], t.get('from'), t.get('back'), t.get('day')], sort_keys=True).encode()).hexdigest()[:12]


def plan(T, t, P):
    """Every leg and hop of one tour, before the walks are filled in."""
    stops = [stop(P, s) for s in t['stops']]
    day = t.get('day', 'weekday')
    legs = []
    for lg, a, b in zip(t['legs'], stops, stops[1:]):
        if lg['mode'] == 'walk':
            w = walk(pt(a), pt(b))
            legs.append({'mode': 'walk', 'km': w['km'], 'min': w['min'], 'segs': [{'line': w['line'], 'd': False}]})
        elif lg.get('min'):
            legs.append({'mode': lg['mode'], 'min': lg['min'], 'manual': True, 'segs': [{'line': [list(pt(a)), list(pt(b))], 'd': True}]})
        else:
            legs.append({'mode': lg['mode'], '_r': ride(T, pt(a), pt(b), lg, day), '_a': pt(a), '_b': pt(b), '_hub': False})

    def hops(spec, start, end, from_hub):
        """end: the first stop (trip from the city, walked to at the end) or None (trip back: ends near Central)."""
        out, here = [], start
        for i, h in enumerate(spec):
            last = i == len(spec) - 1
            target = end if last else None
            if h.get('min'):
                to = tuple(h['to']) if h.get('to') else end
                out.append({'mode': h['mode'], 'min': h['min'], 'manual': True, 'segs': [{'line': [list(here), list(to)], 'd': True}], 'end': list(to)})
                here = to
                continue
            r = ride(T, here, target or (TR.HUB if last else here), h, day, hub=from_hub and i == 0)
            out.append({'mode': h['mode'], '_r': r, '_a': here, '_b': target, '_hub': from_hub and i == 0})
            here = r['alight_ll']
        return out

    fr = hops(t['from'], TR.HUB, pt(stops[0]), True) if t.get('from') else []
    bk = hops(t['back'], pt(stops[-1]), None, False) if t.get('back') else []
    return legs, fr, bk


def main():
    tours = json.load(open(os.path.join(DATA, 'itineraries.json'), encoding='utf-8'))['tours']
    old = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
    P = places()
    todo = [t for t in tours if '--all' in sys.argv or not isinstance(old.get(t['slug']), dict) or old[t['slug']].get('sig') != sig(t)]
    T = None
    if any(lg['mode'] != 'walk' and not lg.get('min') for t in todo for lg in t['legs'] + (t.get('from') or []) + (t.get('back') or [])):
        days, a, b = TR.ref_days()
        pts = [pt(stop(P, s)) for t in todo for s in t['stops']] + [TR.HUB]
        names = {n for t in todo for h in t['legs'] + (t.get('from') or []) + (t.get('back') or []) for n in (h.get('board'), h.get('alight')) if n}
        print(f'timetable {a}–{b}, reference days {days}')
        T = TR.Timetable(pts, days, names)
    out = {t['slug']: old[t['slug']] for t in tours if t not in todo and t['slug'] in old}
    for t in todo:
        legs, fr, bk = plan(T, t, P)
        out[t['slug']] = {'sig': sig(t), 'legs': finish(T, legs) if T else legs, 'from': finish(T, fr) if T else fr, 'back': finish(T, bk) if T else bk}
        o = out[t['slug']]
        print(t['slug'], [(x['mode'], x['min'], x.get('routes', '')) for x in o['from'] + o['legs'] + o['back']])
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        json.dump({t['slug']: out[t['slug']] for t in tours if t['slug'] in out}, f, ensure_ascii=False, separators=(',', ':'))
        f.write('\n')


if __name__ == '__main__':
    main()
