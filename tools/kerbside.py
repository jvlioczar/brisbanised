# -*- coding: utf-8 -*-
"""Snapshot of Brisbane City Council's kerbside large item collection schedule (Open Data, CC BY 4.0).

    python tools/kerbside.py

Saves tools/data/kerbside.json. The bins page reads the live feed in the browser and falls back to this
snapshot when the feed can't be reached, so rerun it each June when the council publishes the new financial year.
"""
import datetime
import json
import os
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'tools', 'data', 'kerbside.json')
API = 'https://data.brisbane.qld.gov.au/api/explore/v2.1/catalog/datasets/kerbside-large-item-collection-schedule/records'
UA = {'User-Agent': 'KerbsideSnapshot/1.0 (static site build script)'}


def main():
    rows, offset, total = [], 0, 1
    while offset < total and offset < 2000:
        q = urllib.parse.urlencode({'select': 'week,suburb,date_of_collection,items_out_on_footpath,geo_point_2d',
                                    'order_by': 'week,suburb', 'limit': 100, 'offset': offset})
        with urllib.request.urlopen(urllib.request.Request(API + '?' + q, headers=UA), timeout=60) as r:
            j = json.load(r)
        total = j.get('total_count', 0)
        for x in j.get('results', []):
            g = x.get('geo_point_2d') or {}
            rows.append({'week': x['week'], 'suburb': x['suburb'], 'collection': x['date_of_collection'],
                         'items_out': x['items_out_on_footpath'], 'lat': g.get('lat'), 'lng': g.get('lon')})
        offset += 100
    if not rows:
        raise SystemExit('no rows: kept the old snapshot')
    first = min(r['collection'] for r in rows)
    y = int(first[:4]) if first[5:7] >= '07' else int(first[:4]) - 1
    data = {'source': 'Kerbside large item collection schedule — Brisbane City Council Open Data (CC BY 4.0)',
            'source_url': 'https://data.brisbane.qld.gov.au/explore/dataset/kerbside-large-item-collection-schedule/',
            'api': API, 'snapshot': datetime.date.today().isoformat(), 'financial_year': f'{y}-{str(y + 1)[2:]}', 'rows': rows}
    json.dump(data, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(len(rows), 'suburbs,', len({r['week'] for r in rows}), 'weeks, financial year', data['financial_year'])


if __name__ == '__main__':
    main()
