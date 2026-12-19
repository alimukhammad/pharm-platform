"""Seed invented guard/watch examples only; never actual source records."""
import argparse
import getpass
import json
import os
import urllib.request
from uuid import NAMESPACE_URL, uuid5


def extra_prices():
    # Monthly prices per pack for the two unambiguous 2026 demo references.
    series = [
        ('A', 10, 'A', [11500, 11800, 12000, 12400, 13500, 14200]),
        ('A', 10, 'B', [14400, 13800, 12800, 12000, 11900, 11600]),
        ('A', 10, 'C', [11950, 12050, 11900, 12100, 11800, 12000]),
        ('B', 16, 'A', [19000, 18700, 19300, 19800, 19000, 18600]),
        ('B', 16, 'B', [18200, 18600, 19000, 20500, 21900, 22600]),
        ('B', 16, 'C', [23000, 22000, 21100, 19600, 18800, 18200]),
    ]
    for month in range(6):
        for pack, quantity, region, prices in series:
            yield dict(is_synthetic=True, package_id='DEMO-PACK-' + pack,
                       pharm_id='DEMO-PHARM-' + pack, pack_quantity=quantity,
                       region='Demo region ' + region, observed_on=f'2026-{month+7:02d}-01',
                       observed_price=f'{prices[month]}.00', currency='UZS',
                       price_basis='retail_per_pack', vat_included=True)


def extra_scenarios():
    # Compare three delivery times with the same starting stock and demand.
    for product, demand in [('A', 15), ('B', 32), ('C', 48)]:
        for region, cover, delays in [
            ('A', 8, (-2, 3, 7)), ('B', 14, (0, 5, 10)), ('C', 21, (-4, 1, 14))
        ]:
            for delay in delays:
                yield dict(is_synthetic=True, product='Demo product ' + product,
                           region='Demo region ' + region, available_units=cover*demand,
                           avg_daily_demand=f'{demand}.00', lead_time_days=f'{cover+delay}.00')


def post(token, path, payload=None):
    url = 'http://127.0.0.1:8000/api/v1/' + path
    headers = {'Authorization': 'Bearer ' + token}
    body = None
    if payload is not None:
        key = 'pharm-platform/demo/v1/' + path + '/' + json.dumps(payload, sort_keys=True)
        body = json.dumps(dict(payload, request_id=str(uuid5(NAMESPACE_URL, key)))).encode()
        headers['Content-Type'] = 'application/json'
    request = urllib.request.Request(url, data=body, headers=headers, method='POST')
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expanded', action='store_true',
                        help='Also add 36 monthly price observations and 27 inventory scenarios.')
    args = parser.parse_args()
    token=os.getenv('INGEST_ADMIN_TOKEN') or getpass.getpass('Local DataAdmin role token: ')
    if not token: return 1
    try:
        for module, endpoint, examples in [
            ('guard', 'observations', extra_prices), ('watch', 'scenarios', extra_scenarios)
        ]:
            prefix = module + '/demo/'
            result = post(token, prefix + 'seed')
            if args.expanded:
                for row in examples():
                    saved = post(token, prefix + endpoint, row)
                    result['existing' if saved['duplicate'] else 'created'] += 1
            print(json.dumps({'module': module, 'data_class': 'synthetic',
                              'created': result['created'], 'existing': result['existing']}))
        return 0
    except (ValueError,OSError):
        print('Demo seed failed. Check local API and DataAdmin access; no source data created.')
        return 1
if __name__=='__main__':raise SystemExit(main())
