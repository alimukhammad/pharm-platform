"""Offline connector contract. No outbound HTTP or auto-promotion; operator-owned download."""
import argparse
import hashlib
import json
import os
from datetime import date
from pathlib import Path
from .security import UPLOAD_LIMIT, safe_filename
from .staging_adapters import SOURCES
from .staging_store import Store

FORMATS = {'mpa-reference-prices': {'.csv','.xlsx','.xlsm'},
           'state-register': {'.csv','.xlsx','.xlsm','.zip'},
           'un-comtrade': {'.json'}}

def intake(store, manifest, artifact):
    required = {'source_id','sha256','source_date','authorized_use'}
    if not isinstance(manifest,dict) or set(manifest)!=required:
        raise ValueError('Manifest must contain exactly source_id, sha256, source_date, authorized_use')
    source=manifest['source_id']
    if not isinstance(source,str) or source not in FORMATS or manifest['authorized_use'] is not True:
        raise ValueError('Unsupported source or authorization not confirmed')
    source_date=manifest['source_date']
    if not isinstance(source_date,str) or date.fromisoformat(source_date).isoformat()!=source_date or date.fromisoformat(source_date)>date.today():
        raise ValueError('Use the actual source publication/export date, not a future date')
    path=Path(artifact)
    if not path.is_file() or path.suffix.lower() not in FORMATS[source]:
        raise ValueError('Unsupported or absent local artifact')
    with path.open('rb') as f: content=f.read(UPLOAD_LIMIT+1)
    if not content or len(content)>UPLOAD_LIMIT: raise ValueError('Artifact empty or too large')
    if hashlib.sha256(content).hexdigest()!=manifest['sha256']: raise ValueError('Artifact checksum mismatch')
    # Same bounded parser, deduplication, original bytes and human review as manual upload.
    return store.upload(source,safe_filename(path.name),content,'DataAdmin',source_date)

def source_health(store):
    with store.connection() as c:
        from .schema_manager import status
        if not status(c,store.sqlite)['current']: raise ValueError('Schema not ready')
        rows=store.query(c,'''SELECT source_id,COUNT(*) AS batches,
            SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) AS failed,
            MAX(uploaded_at) AS latest_received,
            MAX(CASE WHEN status IN ('validated','approved','promoted') THEN source_date END) AS latest_reviewable_source_date
            FROM sprint04_batches GROUP BY source_id''').fetchall()
    by={r['source_id']:dict(r) for r in rows}
    return [{'source_id':sid,'source_url':SOURCES[sid],'allowed_formats':sorted(FORMATS[sid]),
             'mode':'authorized_local_file','live_enabled':False,'freshness':'unknown_unverified_cadence',
             **by.get(sid,{'batches':0,'failed':0,'latest_received':None,'latest_reviewable_source_date':None})}
            for sid in FORMATS]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path);p.add_argument('artifact',type=Path)
    args=p.parse_args()
    try:
        with args.manifest.open('rb') as f: raw=f.read(16385)
        if len(raw)>16384: raise ValueError('Manifest too large')
        d=intake(Store(os.environ.get('DATABASE_URL','')),json.loads(raw),args.artifact)
        print(json.dumps({k:d[k] for k in ('id','source_id','sha256','status','total','errors','duplicate')}))
        return int(d['status']=='failed')
    except Exception:
        print('Connector intake failed; verify authorization, date, source, checksum, format and database configuration.',file=__import__('sys').stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
