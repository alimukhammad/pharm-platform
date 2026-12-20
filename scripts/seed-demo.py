"""Seed invented guard/watch examples only; never actual source records."""
import argparse
import getpass
import json
import os
import urllib.request
from uuid import NAMESPACE_URL, uuid5
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.demo_samples import extra_prices, extra_scenarios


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
