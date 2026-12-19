"""Loopback health probe for cron/systemd or staging validation. No secrets in output."""
import json
import sys
import urllib.request
from urllib.error import URLError

def probe():
    result={}
    for name in ('health','ready'):
        try:
            with urllib.request.urlopen('http://127.0.0.1:5173/'+name,timeout=5) as response:
                data=json.load(response)
                result[name]=response.status==200 and data.get('status')==('ok' if name=='health' else 'ready')
        except (OSError,URLError,ValueError):
            result[name]=False
    print(json.dumps(result,sort_keys=True))
    return 0 if all(result.values()) else 1
if __name__=='__main__':sys.exit(probe())
