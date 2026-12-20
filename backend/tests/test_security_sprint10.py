import asyncio,io,json,os,sqlite3,tempfile,unittest,zipfile
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
import test_staging_sprint04 as old
import test_reconciliation_sprint06 as rec
from app.staging_store import Store
from app.security import LocalBoundary, BODY_LIMIT, MULTIPART_LIMIT, authenticate, validate_local_config, safe_filename, origins
from app.schema_manager import expected,LEDGER
from app.release import verify,sqlite_backup
from app.local_env import init_env

ADMIN,REVIEW,VIEW=old.ADMIN,old.REVIEW,old.VIEW
BASE='/api/v1/ingestion'
def zfile(entries):
    buff=io.BytesIO()
    with zipfile.ZipFile(buff,'w',zipfile.ZIP_DEFLATED) as z:
        for n,d in entries:z.writestr(n,d)
    return buff.getvalue()
class SecurityTests(unittest.TestCase):
    setUp=old.StagingTests.setUp
    tearDown=old.StagingTests.tearDown
    upload=old.StagingTests.upload
    action=old.StagingTests.action
    stage=rec.ReconciliationTests.stage
    fixture=rec.ReconciliationTests.fixture
    run_create=rec.ReconciliationTests.run_create
    def test_boundary_roles_retired_and_public_routes(self):
        for path in ['/api/v1/sources','/api/v1/requirements','/health']:
            self.assertEqual(self.client.get(path).status_code,200)
        for path in ['/api/v1/ingestion/batches','/api/v1/catalogue/snapshots','/api/v1/reconciliation/runs','/api/v1/guard/demo/summary','/api/v1/watch/trade/records','/api/v1/executive/overview']:
            r=self.client.get(path);self.assertEqual(r.status_code,401,path)
            self.assertEqual(r.headers['www-authenticate'],'Bearer')
            self.assertEqual(r.headers['cache-control'],'no-store')
        for method,path in [('POST','/api/v1/ingestion/inspect'),('POST','/api/v1/ingestion/match-preview'),('GET','/api/v1/medicines'),('GET','/api/v1/guard/alerts'),('GET','/api/v1/prices/observations'),('POST','/api/v1/watch/scenarios'),('GET','/api/v1/watch/imports')]:
            self.assertEqual(self.client.request(method,path,headers=ADMIN).status_code,410,path)
            self.assertEqual(self.client.request(method,path).status_code,410,path)
        self.assertEqual(self.client.get(BASE+'/batches',headers=VIEW).json()['role'],'ExecutiveViewer')
        self.assertEqual(self.client.post(BASE+'/batches',headers=REVIEW,content=b'malformed').status_code,403)
    def test_request_limits_and_validation_redaction(self):
        p='/api/v1/executive/reports'
        r=self.client.post(p,headers=ADMIN,content=b'x'*(BODY_LIMIT+1))
        self.assertEqual(r.status_code,413)
        r=self.client.post(BASE+'/batches',headers={**ADMIN,'Content-Length':str(MULTIPART_LIMIT+1)},content=b'x')
        self.assertEqual(r.status_code,413)
        r=self.client.post(p,headers=ADMIN,json={'kind':'not-a-kind-PRIVATE-MARKER','request_id':'malformed'})
        self.assertEqual(r.status_code,422);self.assertNotIn('PRIVATE-MARKER',r.text)
    def test_chunked_asgi_limit(self):
        async def go():
            called=[];sent=[]
            async def downstream(scope,receive,send):called.append(True)
            app=LocalBoundary(downstream)
            chunks=iter([{'type':'http.request','body':b'a'*BODY_LIMIT,'more_body':True},{'type':'http.request','body':b'b','more_body':False}])
            async def receive():return next(chunks)
            async def send(msg):sent.append(msg)
            await app({'type':'http','method':'POST','path':'/api/v1/executive/reports','headers':[(b'authorization',b'Bearer admin-test-token')]},receive,send)
            self.assertFalse(called);self.assertEqual(sent[0]['status'],413)
        asyncio.run(go())
    def test_cors_and_token_fail_closed(self):
        self.assertIsNone(authenticate('Bearer \u00e9'))
        with patch.dict(os.environ,INGEST_ADMIN_TOKEN='same-token',INGEST_VIEWER_TOKEN='same-token'):
            self.assertIsNone(authenticate('Bearer same-token'))
        r=self.client.options('/api/v1/executive/overview',headers={'Origin':'http://localhost:5173','Access-Control-Request-Method':'GET','Access-Control-Request-Headers':'Authorization'})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.headers['access-control-allow-origin'],'http://localhost:5173')
        self.assertNotIn('access-control-allow-credentials',r.headers)
        r=self.client.options('/api/v1/executive/overview',headers={'Origin':'https://not-authorized.example','Access-Control-Request-Method':'GET'})
        self.assertEqual(r.status_code,400);self.assertNotIn('access-control-allow-origin',r.headers)
    def test_public_demo_origins(self):
        with patch.dict(os.environ, APP_MODE='public_demo'):
            os.environ.pop('ALLOWED_ORIGINS', None)
            self.assertEqual(set(origins()), {'https://pharm.grader.uz', 'https://alimukhammad.github.io'})
            os.environ['ALLOWED_ORIGINS'] = 'https://custom.example'
            self.assertEqual(origins(), ['https://custom.example'])
            os.environ.pop('ALLOWED_ORIGINS')
            os.environ['APP_MODE'] = 'local'
            self.assertNotIn('https://pharm.grader.uz', origins())

    def test_analyst_role_manual_synthetic_only(self):
        from app.guard_demo import seed_observations
        from app.watch import seed_scenarios
        token={'Authorization':'Bearer analyst-test-token'}
        with patch.dict(os.environ,INGEST_ANALYST_TOKEN='analyst-test-token'):
            self.assertEqual(self.client.get('/api/v1/executive/overview',headers=token).json()['role'],'Analyst')
            self.assertEqual(self.upload(auth=token).status_code,403)
            for path in ['/api/v1/guard/demo/seed','/api/v1/watch/demo/seed']:
                self.assertEqual(self.client.post(path,headers=token).status_code,403)
            guard=dict(seed_observations()[0][1],request_id=str(uuid4()))
            r=self.client.post('/api/v1/guard/demo/observations',headers=token,json=guard)
            self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(r.json()['actor'],'Analyst')
            u='/api/v1/guard/demo/observations/'+r.json()['id']+'/review'
            self.assertEqual(self.client.post(u,headers=token,json={'status':'assigned','expected_status':'needs_verification','acknowledge':True,'note':'Analyst must not review'}).status_code,403)
            scenario=dict(seed_scenarios()[0][1],request_id=str(uuid4()))
            r=self.client.post('/api/v1/watch/demo/scenarios',headers=token,json=scenario)
            self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(r.json()['actor'],'Analyst')
            self.assertEqual(self.client.post('/api/v1/executive/reports',headers=token,json={'kind':'scenario','request_id':str(uuid4())}).status_code,200)
    def test_archive_limits_and_failed_batch(self):
        # Constructed adversarial fixtures only; no external data.
        unsafe=zfile([('../escape.csv',b'Product,Registration number,Manufacturer\na,b,c\n')])
        d=self.upload(unsafe,'state-register','unsafe.zip').json()
        self.assertEqual(d['status'],'failed')
        dtd=zfile([('xl/worksheets/sheet1.xml',b'<!DOCTYPE abc [<!ENTITY x "x">]><worksheet>&x;</worksheet>')])
        self.assertEqual(self.upload(dtd,'mpa-reference-prices','bad.xlsx').json()['status'],'failed')
        coord=zfile([('xl/worksheets/sheet1.xml',b'<worksheet><row r="100001"><c r="ZZ1"/></row></worksheet>')])
        self.assertEqual(self.upload(coord,'mpa-reference-prices','wide.xlsx').json()['status'],'failed')
        from app.staging_adapters import InputBudget,bounded_zip
        from unittest.mock import patch as p
        budget=InputBudget()
        with p('app.staging_adapters.MAX_EXPANDED',100):
            nested=zfile([('a.csv',b'a'*60)])
            bounded_zip(nested,budget)
            with self.assertRaises(ValueError):bounded_zip(nested,budget)
        self.assertEqual(safe_filename('C:\\private\\file.xlsx'),'file.xlsx')
    def test_viewer_notes_redacted_across_workflows(self):
        a,b=self.fixture()
        rid=self.run_create(a,b).json()['id']
        note='Internal reviewer free text not for executive viewer'
        u='/api/v1/reconciliation/runs/'+rid+'/results/1'
        self.assertEqual(self.client.post(u+'/review',headers=REVIEW,json={'decision':'research_link_confirmed','acknowledge':True,'note':note}).status_code,200)
        cat='/api/v1/catalogue/snapshots/'+a['id']+'/records/1'
        self.assertEqual(self.client.post(cat+'/review',headers=REVIEW,json={'decision':'research_reviewed','acknowledge':True,'note':note}).status_code,200)
        self.client.post('/api/v1/guard/demo/seed',headers=ADMIN)
        g='/api/v1/guard/demo/observations'
        oid=self.client.get(g,headers=VIEW,params={'outcome':'review_candidate'}).json()['items'][0]['id']
        url=g+'/'+oid
        self.assertEqual(self.client.post(url+'/review',headers=REVIEW,json={'status':'assigned','expected_status':'needs_verification','acknowledge':True,'note':note}).status_code,200)
        for p in [u,cat,url,BASE+'/batches/'+a['id']]:
            self.assertNotIn(note,self.client.get(p,headers=VIEW).text,p)
            self.assertIn(note,self.client.get(p,headers=REVIEW).text,p)
    def test_migration_adoption_readiness_and_checksum_drift(self):
        store=Store(self.url)
        self.assertEqual(self.client.get('/ready').status_code,503)
        b=self.upload().json()
        self.assertEqual(self.client.get('/ready').json()['schema']['applied'],len(expected()))
        with store.connection() as c:
            c.execute('DROP TABLE '+LEDGER);c.commit()
        self.assertEqual(self.client.get('/ready').status_code,503)
        self.assertEqual(store.migrate(),len(expected()))
        self.assertEqual(store.detail(b['id'])['sha256'],b['sha256'])
        with store.connection() as c:before=[dict(x) for x in c.execute('SELECT * FROM '+LEDGER+' ORDER BY name').fetchall()]
        store.migrate()
        with store.connection() as c:after=[dict(x) for x in c.execute('SELECT * FROM '+LEDGER+' ORDER BY name').fetchall()]
        self.assertEqual(before,after)
        with store.transaction(write=True) as c:store.query(c,'UPDATE '+LEDGER+' SET sha256=? WHERE name=?',('tampered',expected()[0][0]))
        self.assertEqual(self.client.get('/ready').status_code,503)
        self.assertEqual(self.client.get('/api/v1/executive/overview',headers=VIEW).status_code,503)
    def test_readiness_missing_critical_object(self):
        store=Store(self.url);store.migrate()
        self.assertEqual(self.client.get('/ready').status_code,200)
        with store.connection() as c:c.execute('DROP TABLE sprint09_reports');c.commit()
        self.assertEqual(self.client.get('/ready').status_code,503)
    def test_integrity_verify_db(self):
        store=Store(self.url);b=self.upload().json()
        r=self.client.post('/api/v1/executive/reports',headers=VIEW,json={'kind':'overview','request_id':str(uuid4())})
        self.assertEqual(r.status_code,200)
        d=verify(store);self.assertEqual((d['source_artifacts'],d['report_payloads'],d['errors']),(1,1,0))
        with store.transaction(write=True) as c:store.query(c,'UPDATE sprint04_batches SET raw_bytes=? WHERE id=?',(b'changed',b['id']))
        self.assertEqual(verify(store)['errors'],1)

def test_config_and_env_generation():
    with tempfile.TemporaryDirectory() as t:
        path=Path(t)/'.env';init_env(path)
        assert path.stat().st_mode&0o777==0o600
        vals=dict(line.split('=',1) for line in path.read_text().splitlines() if line)
        with patch.dict(os.environ,vals):
            validate_local_config()
            with patch.dict(os.environ,INGEST_VIEWER_TOKEN=vals['INGEST_ADMIN_TOKEN']):
                try:validate_local_config()
                except ValueError:pass
                else:raise AssertionError('Duplicate role token accepted')
        try:init_env(path)
        except FileExistsError:pass
        else:raise AssertionError('Existing credentials overwritten')
    with patch.dict(os.environ,ALLOWED_ORIGINS='*'):
        try:origins()
        except ValueError:pass
        else:raise AssertionError('Wildcard CORS accepted')

def test_sqlite_backup_restore_drill():
    with tempfile.TemporaryDirectory() as t:
        p=Path(t);src=Store('sqlite:///'+str(p/'live.db'))
        b=src.upload('un-comtrade','sample.json',old.TRADE,'DataAdmin')
        backup=p/'backup.db';r=sqlite_backup(src,backup)
        assert r['source_artifacts']==1 and r['errors']==0
        assert backup.stat().st_mode&0o777==0o600
        # Independently open restored backup; mutate live data, ensure snapshot remains intact.
        src.upload('un-comtrade','more.json',old.TRADE+b'\n','DataAdmin')
        restored=Store('sqlite:///'+str(backup));assert verify(restored)['source_artifacts']==1
        assert restored.detail(b['id'])['sha256']==b['sha256']
        try:sqlite_backup(src,backup)
        except FileExistsError:pass
        else:raise AssertionError('Backup overwritten')
