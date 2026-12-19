"""Seed invented guard/watch examples only; never actual source records."""
import getpass
import json
import os
import urllib.request

def main():
    token=os.getenv('INGEST_ADMIN_TOKEN') or getpass.getpass('Local DataAdmin role token: ')
    if not token: return 1
    try:
        for module in ('guard','watch'):
            request=urllib.request.Request('http://127.0.0.1:8000/api/v1/'+module+'/demo/seed',
                headers={'Authorization':'Bearer '+token},method='POST')
            with urllib.request.urlopen(request,timeout=15) as response:
                result=json.load(response)
                print(json.dumps({'module':module,'data_class':'synthetic',
                    'created':result.get('created'),'existing':result.get('existing')}))
        return 0
    except (ValueError,OSError):
        print('Demo seed failed. Check local API and DataAdmin access; no source data created.')
        return 1
if __name__=='__main__':raise SystemExit(main())
