"""Transactional ingestion store. PostgreSQL target; explicit SQLite local/test mode."""
import hashlib
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from .staging_adapters import SOURCES, dump, issue, parse

from .schema_manager import migrate, status as schema_status
from .security import safe_filename
DEMO_STORAGE_BYTES=1536*1024
META='id,source_id,source_url,filename,sha256,uploaded_at,source_date,actor,status,total,errors,warnings'

class Conflict(Exception): pass
class Missing(Exception): pass

def now(): return datetime.now(timezone.utc).isoformat()
def uid(): return str(uuid.uuid4())

class Store:
    def __init__(self,url,*,demo=False):
        self.demo=demo
        self.url=url
        self.sqlite=url.startswith('sqlite:///')
        if self.demo and not self.sqlite:
            raise ValueError('Demo sessions require temporary SQLite storage')
        if not self.sqlite and not url.startswith(('postgresql://','postgresql+psycopg://')):
            raise ValueError('Configure PostgreSQL DATABASE_URL or explicit local SQLite URL')
    def query(self,c,sql,args=()):
        return c.execute(sql if self.sqlite else sql.replace('?','%s'),args)
    @contextmanager
    def connection(self):
        if self.sqlite:
            c=sqlite3.connect(self.url.removeprefix('sqlite:///'),timeout=30)
            c.row_factory=sqlite3.Row
            c.execute('PRAGMA foreign_keys=ON')
        else:
            import psycopg
            from psycopg.rows import dict_row
            c=psycopg.connect(self.url.replace('postgresql+psycopg://','postgresql://'),row_factory=dict_row,connect_timeout=5)
        try:
            if self.demo:
                # Enforce the limit during writes, even for concurrent report requests.
                page_size=c.execute('PRAGMA page_size').fetchone()[0]
                c.execute(f'PRAGMA max_page_count={DEMO_STORAGE_BYTES // page_size}')
            yield c
        except sqlite3.OperationalError as exc:
            if self.demo and getattr(exc,'sqlite_errorcode',None)==sqlite3.SQLITE_FULL:
                raise Conflict('Demo storage full. Exit and start a new demo.') from exc
            raise
        finally: c.close()
    def migrate(self):
        with self.connection() as c:return migrate(c,self.sqlite)
    def readiness(self):
        with self.connection() as c:return schema_status(c,self.sqlite)
    @contextmanager
    def transaction(self,write=False):
        with self.connection() as c:
            try:
                migrate(c,self.sqlite)
                if self.sqlite:c.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
                yield c
                c.commit()
            except BaseException:
                c.rollback()
                raise
    def batch(self,c,bid,lock=False):
        row=self.query(c,'SELECT '+META+' FROM sprint04_batches WHERE id=?'+(' FOR UPDATE' if lock and not self.sqlite else ''),(bid,)).fetchone()
        if row is None: raise Missing('Batch not found')
        return self.batch_meta(row)
    @staticmethod
    def batch_meta(row):
        data=dict(row)
        data['promotion_eligible']=data['source_id']=='un-comtrade' and data['errors']==0 and data['total']>0
        return data
    def audit(self,c,bid,actor,action,note):
        self.query(c,'INSERT INTO sprint04_audit VALUES(?,?,?,?,?,?)',(uid(),bid,actor,action,note,now()))
    def upload(self,source,filename,content,actor,source_date=None):
        sha=hashlib.sha256(content).hexdigest()
        with self.transaction() as c:
            existing=self.query(c,'SELECT id FROM sprint04_batches WHERE source_id=? AND sha256=?',(source,sha)).fetchone()
            if existing: return {**self.batch(c,existing['id']),'duplicate':True}
        try:
            rows=parse(source,filename,content, demo=self.demo)
            status='staged'
        except Exception as e:
            # Preserve failed uploads, without leaking parser internals or raw cell contents.
            rows=[dict(locator='file',kind='parse_failure',raw={},normalized={},natural_key=None,issues=[issue('parse_failure','file','Unreadable, unsupported or out-of-bounds input; see source format and limits')])]
            status='failed'
        errors=sum(any(i['severity']=='error' for i in r['issues']) for r in rows)
        warnings=sum(any(i['severity']=='warning' for i in r['issues']) for r in rows)
        bid=uid()
        with self.transaction(write=True) as c:
            result=self.query(c,'INSERT INTO sprint04_batches VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(source_id,sha256) DO NOTHING',(bid,source,SOURCES[source],safe_filename(filename),sha,now(),source_date,actor,status,content,len(rows) if status!='failed' else 0,errors,warnings))
            if result.rowcount!=1:
                existing=self.query(c,'SELECT id FROM sprint04_batches WHERE source_id=? AND sha256=?',(source,sha)).fetchone()
                return {**self.batch(c,existing['id']),'duplicate':True}
            for n,r in enumerate(rows,1):
                self.query(c,'INSERT INTO sprint04_records VALUES(?,?,?,?,?,?,?,?)',(bid,n,r['locator'],r['kind'],r['natural_key'],dump(r['raw']),dump(r['normalized']),dump(r['issues'])))
            self.audit(c,bid,actor,status,'Original bytes archived; source identity and rights remain subject to review.')
            return {**self.batch(c,bid),'duplicate':False}
    def list(self,limit,offset):
        with self.transaction() as c:
            return [self.batch_meta(r) for r in self.query(c,'SELECT '+META+' FROM sprint04_batches ORDER BY uploaded_at DESC,id LIMIT ? OFFSET ?',(limit,offset)).fetchall()]
    def detail(self,bid):
        with self.transaction() as c:
            data=self.batch(c,bid)
            data['audit']=[dict(r) for r in self.query(c,'SELECT actor,action,note,occurred_at FROM sprint04_audit WHERE batch_id=? ORDER BY occurred_at,id',(bid,)).fetchall()]
            return data
    def records(self,bid,limit,offset,issues_only=False):
        with self.transaction() as c:
            self.batch(c,bid)
            where='batch_id=?'+(" AND issues_json <> '[]'" if issues_only else '')
            count=self.query(c,'SELECT COUNT(*) AS n FROM sprint04_records WHERE '+where,(bid,)).fetchone()['n']
            rows=self.query(c,'SELECT ordinal,locator,kind,natural_key,raw_json,normalized_json,issues_json FROM sprint04_records WHERE '+where+' ORDER BY ordinal LIMIT ? OFFSET ?',(bid,limit,offset)).fetchall()
            return {'count':count,'items':[dict(ordinal=r['ordinal'],locator=r['locator'],kind=r['kind'],natural_key=r['natural_key'],original=json.loads(r['raw_json']),normalized=json.loads(r['normalized_json']),issues=json.loads(r['issues_json'])) for r in rows]}
    def transition(self,bid,action,actor,note='',ack=False):
        with self.transaction(write=True) as c:
            b=self.batch(c,bid,lock=True)
            allowed={'validate':('staged',),'approve':('validated',),'reject':('staged','validated','approved'),'promote':('approved',)}
            desired={'validate':'validated','approve':'approved','reject':'rejected','promote':'promoted'}[action]
            if b['status'] not in allowed[action]: raise Conflict('Invalid batch state transition')
            if action in ('approve','promote'):
                if b['errors'] or not b['total']: raise Conflict('Batch contains errors or no records')
                if action=='approve' and (not ack or len(note.strip())<10):
                    raise Conflict('Reviewer must acknowledge provenance, permitted use and warnings, with a note')
            if action=='promote':
                if not b['promotion_eligible']:
                    raise Conflict('Only aggregate trade records can be promoted in this sprint; medicine catalogue, pack and effective price dates remain unverified')
                for r in self.query(c,'SELECT ordinal,natural_key,normalized_json,kind FROM sprint04_records WHERE batch_id=? ORDER BY ordinal',(bid,)).fetchall():
                    if r['kind']!='aggregate_trade_observation' or not r['natural_key']: raise Conflict('Invalid promotion domain')
                    inserted=self.query(c,'INSERT INTO sprint04_trade VALUES(?,?,?,?) ON CONFLICT(natural_key) DO NOTHING',(r['natural_key'],bid,r['ordinal'],r['normalized_json']))
                    if inserted.rowcount!=1: raise Conflict('Trade observation already promoted; revisions require a separate workflow')
            self.query(c,'UPDATE sprint04_batches SET status=? WHERE id=?',(desired,bid))
            self.audit(c,bid,actor,desired,note)
            return self.batch(c,bid)
    def trade(self,limit,offset):
        with self.transaction() as c:
            rows=self.query(c,'SELECT t.normalized_json,t.batch_id,t.ordinal,b.source_date,b.uploaded_at,b.sha256,b.source_url FROM sprint04_trade t JOIN sprint04_batches b ON b.id=t.batch_id ORDER BY t.natural_key LIMIT ? OFFSET ?',(limit,offset)).fetchall()
            return [dict(json.loads(r['normalized_json']),batch_id=r['batch_id'],ordinal=r['ordinal'],source_date=r['source_date'],uploaded_at=r['uploaded_at'],sha256=r['sha256'],source_url=r['source_url'],review_status='reviewed_for_aggregate_analysis') for r in rows]
