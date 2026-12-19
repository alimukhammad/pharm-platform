"""Local release administration; commands never print secret values or raw data."""
import argparse
import hashlib
import json
import os
import secrets
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from .schema_manager import status
from .staging_store import Store
from .guard_demo import digest
from .security import validate_local_config

from .local_env import init_env

def verify(store):
    checks={'schema':None,'source_artifacts':0,'report_payloads':0,'errors':0}
    with store.connection() as c:
        if not store.sqlite:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        else:c.execute('BEGIN')
        checks['schema']=status(c,store.sqlite)
        if not checks['schema']['current']:raise ValueError('Schema not ready; migrate before verifying')
        if store.sqlite:
            checks['errors']+=int(c.execute('PRAGMA integrity_check').fetchone()[0]!='ok')
            checks['errors']+=len(c.execute('PRAGMA foreign_key_check').fetchall())
        # Verify source originals in small fetch batches and each report's stored payload.
        for table,columns,hash_fn,key in [
          ('sprint04_batches','raw_bytes,sha256',lambda r:hashlib.sha256(bytes(r['raw_bytes'])).hexdigest() == r['sha256'],'source_artifacts'),
          ('sprint09_reports','payload_json,payload_sha256',lambda r:digest(json.loads(r['payload_json']))==r['payload_sha256'],'report_payloads')]:
            cursor=c.cursor() if store.sqlite else c.cursor(name='release_verify_'+key)
            with closing(cursor):
                cursor.execute('SELECT '+columns+' FROM '+table)
                while rows:=cursor.fetchmany(1 if key=='source_artifacts' else 8):
                    for row in rows:
                        checks[key]+=1
                        try:checks['errors']+=int(not hash_fn(row))
                        except (ValueError,TypeError):checks['errors']+=1
        c.rollback()
    checks['status']='verified' if checks['errors']==0 else 'integrity_error'
    return checks

def file_sha(path):
    sha=hashlib.sha256()
    with open(path,'rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):sha.update(chunk)
    return sha.hexdigest()

def sqlite_backup(store,destination):
    if not store.sqlite:raise ValueError('Use PostgreSQL pg_dump for PostgreSQL; SQLite backup only accepts explicit SQLite URL')
    source=Path(store.url.removeprefix('sqlite:///'))
    dest=Path(destination)
    if not source.is_file():raise ValueError('Source database does not exist')
    if source.resolve()==dest.resolve():raise ValueError('Backup must be separate')
    if dest.exists():raise FileExistsError('Backup destination exists')
    # Reserve private temp file in same directory; atomic no-overwrite link on success.
    fd,tmp=tempfile.mkstemp(prefix='.pharma-backup-',dir=str(dest.parent))
    os.close(fd)
    try:
        with sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True) as src:
            with sqlite3.connect(tmp) as target:src.backup(target)
        result=verify(Store('sqlite:///'+tmp))
        if result['errors']:raise ValueError('Backup failed integrity verification')
        os.link(tmp,dest)
        return dict(result,backup=dest.name,sha256=file_sha(dest))
    finally:Path(tmp).unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    e=sub.add_parser('init-env');e.add_argument('path',nargs='?',default='.env')
    m=sub.add_parser('migrate');m.add_argument('--strict-config',action='store_true')
    sub.add_parser('verify')
    b=sub.add_parser('backup-sqlite');b.add_argument('destination')
    v=sub.add_parser('verify-sqlite');v.add_argument('path')
    args=p.parse_args()
    try:
        if args.command=='init-env':result=init_env(args.path)
        elif args.command=='verify-sqlite':
            if not Path(args.path).is_file():raise ValueError('Backup does not exist')
            result=verify(Store('sqlite:///'+str(Path(args.path).resolve())))
        else:
            store=Store(os.getenv('DATABASE_URL',''))
            if args.command=='migrate':
                if args.strict_config:validate_local_config()
                result={'status':'migrated','applied':store.migrate()}
            elif args.command=='verify':result=verify(store)
            else:result=sqlite_backup(store,args.destination)
        print(json.dumps(result,sort_keys=True))
        return 1 if result.get('errors',0) else 0
    except Exception as e:
        # Do not print DSNs, filenames of source uploads or driver internals.
        print('Release command failed: '+type(e).__name__+'; check configuration, permissions, schema and integrity.',file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
