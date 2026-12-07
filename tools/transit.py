# -*- coding: utf-8 -*-
"""Public transport legs for the itineraries, worked out from Translink's published timetable (GTFS).

Used by tools/itinerary_routes.py. For a leg from place A to place B by bus, train or ferry, it finds the stops near
each place, the direct services between them on a reference day, and keeps the option with the least door-to-door
time: the walk to the stop, the ride (median of the services between 9 am and 5 pm), half the gap between services,
and the walk from the stop. It returns the stop names, the routes, the ride time, how often the services run and
the line of the ride (from the timetable's shapes), for the map.

The timetable (about 50 MB) is downloaded from Translink's open data on first use and kept outside the repository,
in the system temp folder; it is refreshed when it is more than 14 days old.
    Source: https://gtfsrt.api.translink.com.au/GTFS/SEQ_GTFS.zip (Translink, Queensland Government open data).
"""
import csv
import io
import math
import os
import statistics
import tempfile
import time
import urllib.request
import zipfile
from datetime import date

URL = 'https://gtfsrt.api.translink.com.au/GTFS/SEQ_GTFS.zip'
CACHE = os.path.join(tempfile.gettempdir(), 'brisbanised-gtfs', 'SEQ_GTFS.zip')
UA = {'User-Agent': 'brisbanised-data-check/1.0'}
TYPES = {'bus': {'3'}, 'train': {'2'}, 'citycat': {'4'}, 'ferry': {'4'}, 'tram': {'0'}}
RADIUS = 900          # metres from a place to the stops considered
HUB = (-27.4658, 153.0258)  # Central station, the "from the city" starting point
WINDOW = (9 * 3600, 17 * 3600)


def dist(a, b):
    """Metres between two (lat, lng) points."""
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371000 * 2 * math.asin(math.sqrt(h))


def walk_est(m):
    """Rough walking minutes for a straight-line distance (streets add about 30 %)."""
    return m * 1.3 / 75


def secs(t):
    h, m, s = t.split(':')
    return int(h) * 3600 + int(m) * 60 + int(s)


def feed():
    if not os.path.exists(CACHE) or time.time() - os.path.getmtime(CACHE) > 14 * 86400:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        print('downloading the Translink timetable...')
        with urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300) as r, open(CACHE + '.part', 'wb') as f:
            f.write(r.read())
        os.replace(CACHE + '.part', CACHE)
    return zipfile.ZipFile(CACHE)


def rows(z, name):
    return csv.DictReader(io.TextIOWrapper(z.open(name), 'utf-8-sig'))


class Timetable:
    def __init__(self, points, days, names=()):
        """points: every (lat, lng) a leg starts or ends at; days: {'weekday': date, ...} reference days;
        names: stop or station names pinned in the data, loaded wherever they are."""
        z = self.z = feed()
        self.stops = {}
        for s in rows(z, 'stops.txt'):
            self.stops[s['stop_id']] = s
        near = set()
        for sid, s in self.stops.items():
            if s['location_type'] in ('', '0'):
                p = (float(s['stop_lat']), float(s['stop_lon']))
                if any(dist(p, q) <= RADIUS for q in points) or s['stop_name'] in names or s['stop_name'].split(',')[0] in names:
                    near.add(sid)
        self.routes = {r['route_id']: r for r in rows(z, 'routes.txt')}
        cal = {c['service_id']: c for c in rows(z, 'calendar.txt')}
        extra = {}
        for c in rows(z, 'calendar_dates.txt'):
            extra.setdefault(c['service_id'], {})[c['date']] = c['exception_type']
        wd = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')
        self.services = {}
        for key, d in days.items():
            ds = d.strftime('%Y%m%d')
            on = set()
            for sid in set(cal) | set(extra):
                c = cal.get(sid)
                ok = bool(c and c['start_date'] <= ds <= c['end_date'] and c[wd[d.weekday()]] == '1')
                ex = extra.get(sid, {}).get(ds)
                ok = True if ex == '1' else False if ex == '2' else ok
                if ok:
                    on.add(sid)
            self.services[key] = on
        alls = set().union(*self.services.values())
        self.trips = {t['trip_id']: t for t in rows(z, 'trips.txt') if t['service_id'] in alls}
        self.calls = {}
        for st in rows(z, 'stop_times.txt'):
            if st['stop_id'] in near and st['trip_id'] in self.trips:
                self.calls.setdefault(st['trip_id'], []).append((int(st['stop_sequence']), st['stop_id'], secs(st['departure_time'])))
        for v in self.calls.values():
            v.sort()
        self._shapes = {}

    def name(self, sid):
        s = self.stops[sid]
        p = self.stops.get(s['parent_station'])
        return (p or s)['stop_name']

    def key(self, sid):
        """Platforms of one station count as one stop."""
        return self.stops[sid]['parent_station'] or sid

    def ll(self, sid):
        s = self.stops[self.key(sid)] if self.stops[sid]['parent_station'] in self.stops else self.stops[sid]
        return (float(s['stop_lat']), float(s['stop_lon']))

    def leg(self, a, b, mode, day='weekday', hub=False, board=None, alight=None):
        """Best direct service from point a to point b. hub=True: a is the city centre, so its walk is not counted.
        board / alight: stop or station names to use (otherwise the nearest stops that give the quickest trip)."""
        types = TYPES[mode]
        if hub and mode == 'train' and not board:
            board = 'Central station'
        groups = {}
        for tid, calls in self.calls.items():
            t = self.trips[tid]
            if t['service_id'] not in self.services[day] or self.routes[t['route_id']]['route_type'] not in types:
                continue
            if mode == 'citycat' and self.routes[t['route_id']]['route_short_name'] not in ('F1', 'F11'):
                continue
            for i, (_, s1, d1) in enumerate(calls):
                p1 = (float(self.stops[s1]['stop_lat']), float(self.stops[s1]['stop_lon']))
                w1 = dist(a, p1)
                if (self.name(s1) != board if board else w1 > RADIUS) or not WINDOW[0] <= d1 <= WINDOW[1]:
                    continue
                for _, s2, d2 in calls[i + 1:]:
                    p2 = (float(self.stops[s2]['stop_lat']), float(self.stops[s2]['stop_lon']))
                    w2 = dist(p2, b)
                    if self.name(s2) != alight if alight else w2 > RADIUS:
                        continue
                    g = groups.setdefault((self.key(s1), self.key(s2)), {'rides': [], 'deps': set(), 'routes': set(), 'w1': w1, 'w2': w2,
                                                                        'trip': tid, 's1': s1, 's2': s2})
                    g['rides'].append((d2 - d1) / 60)
                    g['deps'].add(d1)
                    g['routes'].add(t['route_id'])
                    break
        best = None
        for (k1, k2), g in groups.items():
            every = (WINDOW[1] - WINDOW[0]) / 60 / len(g['deps'])
            ride = statistics.median(g['rides'])
            cost = (0 if hub else walk_est(g['w1'])) + ride + walk_est(g['w2']) + min(every / 2, 30)
            if best is None or cost < best[0]:
                best = (cost, g, ride, every)
        if not best:
            return None
        _, g, ride, every = best
        rs = sorted({self.routes[r]['route_short_name'] for r in g['routes']})
        heads = sorted({self.trips[tid]['trip_headsign'] for tid in [g['trip']]})
        return {'mode': mode, 'board': self.name(g['s1']), 'alight': self.name(g['s2']), 'routes': rs, 'headsign': heads[0] if heads else '',
                'ride': round(ride), 'every': round(every), 'board_ll': self.ll(g['s1']), 'alight_ll': self.ll(g['s2']),
                '_ride': (g['trip'], g['s1'], g['s2'])}

    def add_shapes(self, legs):
        """Fill in 'shape' (the line of the ride) for the legs found, reading the shapes file once."""
        want = {self.trips[lg['_ride'][0]]['shape_id'] for lg in legs}
        pts = {}
        for r in rows(self.z, 'shapes.txt'):
            if r['shape_id'] in want:
                pts.setdefault(r['shape_id'], []).append((int(r['shape_pt_sequence']), float(r['shape_pt_lat']), float(r['shape_pt_lon'])))
        for k, v in pts.items():
            self._shapes[k] = [(y, x) for _, y, x in sorted(v)]
        for lg in legs:
            lg['shape'] = self.shape_between(*lg.pop('_ride'))

    def shape_between(self, tid, s1, s2):
        pts = self._shapes.get(self.trips[tid]['shape_id']) or []
        if not pts:
            return [list(self.ll(s1)), list(self.ll(s2))]
        p1 = (float(self.stops[s1]['stop_lat']), float(self.stops[s1]['stop_lon']))
        p2 = (float(self.stops[s2]['stop_lat']), float(self.stops[s2]['stop_lon']))
        i = min(range(len(pts)), key=lambda k: dist(pts[k], p1))
        j = min(range(i, len(pts)), key=lambda k: dist(pts[k], p2))
        return [[round(y, 5), round(x, 5)] for y, x in pts[i:j + 1]]


def ref_days():
    """A Wednesday, Saturday and Sunday in the last full week of the timetable (from feed_info.txt): the furthest
    from today's temporary closures and diversions that the timetable already knows about."""
    z = feed()
    fi = next(rows(z, 'feed_info.txt'))
    e = date(int(fi['feed_end_date'][:4]), int(fi['feed_end_date'][4:6]), int(fi['feed_end_date'][6:]))
    out = {}
    for n in range(1, 30):
        d = date.fromordinal(e.toordinal() - n)
        k = {2: 'weekday', 5: 'saturday', 6: 'sunday'}.get(d.weekday())
        if k and k not in out:
            out[k] = d
    return out, fi['feed_start_date'], fi['feed_end_date']
