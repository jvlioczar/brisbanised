# -*- coding: utf-8 -*-
"""Walking routes for the itineraries: distance, time and the line to draw on the map, for every walking leg.

    python tools/itinerary_routes.py           # only tours without routes yet
    python tools/itinerary_routes.py --all     # every tour again

Asks the public OSRM server of FOSSGIS (routing.openstreetmap.de, foot profile, OpenStreetMap data) once per leg
and writes tools/data/itinerary_routes.json: {tour slug: [{"km", "min", "line": [[lat, lng], ...]} or null]}.
Legs that are not on foot (CityCat, bus, train) get null and are drawn as a dashed straight line.
"""
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
OUT = os.path.join(DATA, 'itinerary_routes.json')
UA = {'User-Agent': 'brisbanised-data-check/1.0'}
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


def leg(a, b):
    u = URL.format(a=f"{a['lng']},{a['lat']}", b=f"{b['lng']},{b['lat']}")
    r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40))['routes'][0]
    line = [[round(y, 5), round(x, 5)] for x, y in r['geometry']['coordinates']]
    return {'km': round(r['distance'] / 1000, 2), 'min': max(1, round(r['duration'] / 60)), 'line': simplify(line)}


def main():
    tours = json.load(open(os.path.join(DATA, 'itineraries.json'), encoding='utf-8'))['tours']
    old = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
    P = places()
    out = {}
    for t in tours:
        stops = [P[s['place']] for s in t['stops']]
        modes = [lg['mode'] for lg in t['legs']]
        if '--all' not in sys.argv and t['slug'] in old and len(old[t['slug']]) == len(modes):
            out[t['slug']] = old[t['slug']]
            continue
        legs = []
        for m, a, b in zip(modes, stops, stops[1:]):
            legs.append(leg(a, b) if m == 'walk' else None)
            time.sleep(1)
        out[t['slug']] = legs
        print(t['slug'], [(x['km'], x['min']) if x else m for x, m in zip(legs, modes)])
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
        f.write('\n')


if __name__ == '__main__':
    main()
