"""Transactional, checksum-tracked migrations. Historical files must stay unchanged."""
import hashlib
import sqlite3
from pathlib import Path
from datetime import datetime,timezone

MIGRATIONS=sorted((Path(__file__).parent/'migrations').glob('*.sql'))
LEDGER='pharma_schema_migrations'
LOCK=42004004

class SchemaError(RuntimeError): pass

def expected():
    return [(p.name,hashlib.sha256(p.read_bytes()).hexdigest(),p) for p in MIGRATIONS]

def _ledger_exists(c,sqlite):
    if sqlite:return c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(LEDGER,)).fetchone() is not None
    return c.execute("SELECT to_regclass(%s) AS name",(LEDGER,)).fetchone()['name'] is not None

def _installed(c,sqlite):
    if not _ledger_exists(c,sqlite):return {}
    return {r['name']:r['sha256'] for r in c.execute(f'SELECT name,sha256 FROM {LEDGER}').fetchall()}

def _check(found,items):
    known={n:h for n,h,_ in items}
    if set(found)-set(known):raise SchemaError('Database contains unknown migrations; use the matching or newer release')
    for n,h in found.items():
        if h!=known[n]:raise SchemaError('Applied migration checksum differs from release: '+n)
    ordered=[n for n,_,_ in items]
    if set(found)!=set(ordered[:len(found)]):raise SchemaError('Migration ledger has a gap; restore or investigate')
    return len(found)==len(items)

# Critical objects from the historical additive release. A ledger is not
# proof that an existing table has the expected shape; test minimum columns.
CRITICAL={
    'sprint04_batches':'id,source_id,sha256,raw_bytes,status,total',
    'sprint04_records':'batch_id,ordinal,raw_json,normalized_json,issues_json',
    'sprint04_trade':'natural_key,batch_id,ordinal,normalized_json',
    'sprint04_audit':'id,batch_id,actor,action,note,occurred_at',
    'sprint05_snapshots':'batch_id,indexed_at,row_count',
    'sprint05_packages':'batch_id,ordinal,package_key,pharm_key,review_status',
    'sprint05_reviews':'id,batch_id,ordinal,decision,note',
    'sprint06_runs':'id,mpa_batch_id,state_batch_id,rule_version',
    'sprint06_results':'run_id,mpa_ordinal,evidence_json,match_status,review_status',
    'sprint06_reviews':'id,run_id,mpa_ordinal,decision,note',
    'sprint07_guard_observations':'id,input_json,evaluation_json,review_status',
    'sprint07_guard_events':'id,observation_id,previous_status,new_status,note',
    'sprint08_watch_scenarios':'id,input_json,result_json,risk_band',
    'sprint09_reports':'id,payload_json,payload_sha256,dependencies_json'
}
def _check_objects(c):
    for name,columns in CRITICAL.items():
        try:c.execute('SELECT '+columns+' FROM '+name+' LIMIT 0')
        except Exception as exc:raise SchemaError('Missing critical object or columns: '+name) from exc

def _statements(sql):
    # SQLite's tokenizer handles quoted text and comments correctly. The v0.10
    # SQL migrations use portable table/index DDL; use no procedural SQL blocks.
    current=''
    for line in sql.splitlines(keepends=True):
        current+=line
        if sqlite3.complete_statement(current):
            yield current
            current=''
    if current.strip() and not all(x.strip().startswith('--') for x in current.splitlines() if x.strip()):
        raise SchemaError('Incomplete migration statement')

def migrate(c,sqlite):
    items=expected()
    try:
        found=_installed(c,sqlite)
        complete=_check(found,items)
        if not sqlite:c.commit()
        if complete:return len(items)
        # Serialize first-time adoption and any new migration. Re-check once held.
        if sqlite:c.execute('BEGIN IMMEDIATE')
        else:c.execute('SELECT pg_advisory_xact_lock(%s)',(LOCK,))
        c.execute(f'CREATE TABLE IF NOT EXISTS {LEDGER} (name TEXT PRIMARY KEY,sha256 TEXT NOT NULL,applied_at TEXT NOT NULL)')
        found=_installed(c,sqlite)
        _check(found,items)
        for name,sha,path in items:
            if name in found:continue
            sql=path.read_text()
            if sqlite:sql=sql.replace('BYTEA','BLOB')
            for stmt in _statements(sql):c.execute(stmt)
            args=(name,sha,datetime.now(timezone.utc).isoformat())
            c.execute(f'INSERT INTO {LEDGER} VALUES('+('?,?,?' if sqlite else '%s,%s,%s')+')',args)
        _check_objects(c)
        c.commit()
        return len(items)
    except BaseException:
        c.rollback()
        raise

def status(c,sqlite):
    """Read-only readiness check; never creates schema."""
    found=_installed(c,sqlite)
    items=expected()
    current=_check(found,items)
    if current:_check_objects(c)
    return {'current':current,'applied':len(found),'expected':len(items)}
