import csv, io, json, os, unittest
from pathlib import Path
from uuid import uuid4
import test_staging_sprint04 as old
import test_reconciliation_sprint06 as rec
from app.guard_demo import digest
from app.executive import safe_cell
from app.executive_store import ExecutiveStore

BASE='/api/v1/executive'
ADMIN,REVIEW,VIEW=old.ADMIN,old.REVIEW,old.VIEW
class ExecutiveTests(unittest.TestCase):
    setUp=old.StagingTests.setUp
    tearDown=old.StagingTests.tearDown
    upload=old.StagingTests.upload
    action=old.StagingTests.action
    stage=rec.ReconciliationTests.stage
    fixture=rec.ReconciliationTests.fixture
    run_create=rec.ReconciliationTests.run_create
    def get(self,path,auth=VIEW,**params):return self.client.get(BASE+path,headers=auth,params=params)
    def create(self,kind='overview',auth=VIEW,request_id=None,**scope):
        return self.client.post(BASE+'/reports',headers=auth,json=dict(kind=kind,request_id=str(request_id or uuid4()),**scope))
    def check(self,r):
        self.assertEqual(r.status_code,200,r.text[:1000])
        d=r.json()
        self.assertEqual(d['payload_sha256'],digest(d['payload']))
        self.assertEqual(d['row_count'],len(d['payload']['rows']))
        return d
    def test_empty_auth_idempotence_integrity(self):
        self.assertEqual(self.get('/overview',{}).status_code,401)
        self.assertEqual(self.create(auth={}).status_code,401)
        for token in (VIEW,REVIEW,ADMIN):
            d=self.get('/overview',token).json()
            self.assertEqual(d['ingestion']['batches'],0)
            self.assertEqual(d['catalogue']['active_snapshots'],0)
            self.assertEqual(d['trade']['latest_world'],[])
            self.assertFalse(d['operational_price_comparison_enabled'])
        k=uuid4();d=self.check(self.create(request_id=k))
        self.assertEqual(d['data_class'],'separated_mixed_evidence')
        self.assertEqual(self.create(request_id=k).json()['id'],d['id'])
        self.assertEqual(self.create('guard',request_id=k).status_code,409)
        self.assertEqual(self.create('catalogue').status_code,422)
        self.assertEqual(self.create('overview',partner_code=0).status_code,422)
        self.assertEqual(self.create('scenario').status_code,409)
        p='/reports/'+d['id']
        self.assertEqual(self.get('/reports').json()['count'],1)
        self.assertEqual(self.get('/reports/missing').status_code,404)
        for typ in ('json','csv'):
            r=self.get(p+'/download',format=typ)
            self.assertEqual(r.status_code,200,r.text)
            self.assertIn('attachment',r.headers['content-disposition'])
            self.assertEqual(r.headers['cache-control'],'no-store')
            if typ=='json': self.assertEqual(digest(r.json()['payload']),d['payload_sha256'])
            else:
                rows=list(csv.DictReader(io.StringIO(r.content.decode('utf-8-sig'))))
                self.assertEqual(len(rows),d['row_count'])
                self.assertEqual({x['data_class'] for x in rows},{'synthetic','user_supplied_public_source_unverified'})
    def test_corrupted_payload_cannot_export(self):
        d=self.check(self.create())
        store=ExecutiveStore(self.url)
        p=dict(d['payload'],methodology='Tampered methodology')
        with store.transaction(write=True) as c:
            store.query(c,'UPDATE sprint09_reports SET payload_json=? WHERE id=?',(json.dumps(p),d['id']))
        path='/reports/'+d['id']
        self.assertEqual(self.get(path).status_code,409)
        self.assertEqual(self.get(path+'/download',format='csv').status_code,409)
        self.assertEqual(self.get('/reports').json()['count'],1)
    def test_actual_catalogue_and_rejected_dependency(self):
        workbook=os.environ.get('TEST_REFERENCE_WORKBOOK')
        if not workbook:self.skipTest('Supplied workbook required')
        b=self.stage('mpa-reference-prices','referent-prices.xlsx',Path(workbook).read_bytes())
        d=self.get('/overview').json()
        self.assertEqual(d['catalogue']['rows_across_snapshots'],12879)
        q=d['catalogue']['latest']['counts']
        self.assertEqual(q['missing_pharm_id'],179)
        self.assertEqual(q['missing_effective_date'],12879)
        d=self.check(self.create('catalogue',batch_id=b['id']))
        self.assertEqual(d['payload']['sources'][0]['sha256'],b['sha256'])
        self.assertEqual(d['payload']['catalogue']['reference_currencies'],{'USD':6376,'UZS':5679,'EUR':523,'RUB':301})
        self.assertNotIn('trade_name',d['payload']['rows'][0])
        path='/reports/'+d['id']
        self.assertEqual(self.action(b,'reject').status_code,200)
        self.assertEqual(self.get(path).status_code,409)
        self.assertEqual(self.get(path+'/download').status_code,409)
        self.assertEqual(self.get('/overview').json()['catalogue']['active_snapshots'],0)
        self.assertEqual(self.get('/report-options').json()['catalogue'],[])
        self.assertEqual(self.create('catalogue',batch_id=b['id']).status_code,409)
    def test_user_trade_and_synthetic_separation(self):
        b=self.upload().json()
        for a,role in [('validate',ADMIN),('approve',REVIEW)]:
            self.assertEqual(self.action(b,a,role).status_code,200)
        self.assertEqual(self.get('/overview').json()['trade']['count'],0)
        self.assertEqual(self.action(b,'promote',REVIEW).status_code,200)
        for path in ['/api/v1/guard/demo/seed','/api/v1/watch/demo/seed']:
            self.assertEqual(self.client.post(path,headers=ADMIN).status_code,200)
        d=self.get('/overview').json()
        self.assertEqual(d['guard']['count'],11)
        self.assertEqual(d['scenarios']['count'],3)
        w=d['trade']['latest_world'][0]
        self.assertEqual((w['value_usd'],w['weight_kg'],w['isReported']),('1234567.0','12345.678',False))
        scope=dict(period=2025,classification='H6',flow='M',scope='world')
        self.assertEqual(self.get('/report-options').json()['trade'],[scope])
        r=self.check(self.create('trade',**scope))
        self.assertEqual(r['row_count'],1)
        self.assertEqual(r['payload']['rows'][0]['source_evidence'][0]['sha256'],b['sha256'])
        p='/reports/'+r['id']+'/download'
        data=list(csv.DictReader(io.StringIO(self.get(p,format='csv').content.decode('utf-8-sig'))))[0]
        self.assertEqual(data['value_usd'],'1234567.0')
        self.assertEqual(data['isReported'],'false')
        self.assertEqual(self.create('trade',**dict(scope,scope='non_world')).status_code,409)
        self.assertEqual(self.create('trade',**dict(scope,partner_code=156)).status_code,422)
    def test_synthetic_report_immutable_and_private_notes(self):
        seed='/api/v1/guard/demo'
        self.client.post(seed+'/seed',headers=ADMIN)
        oid=self.client.get(seed+'/observations',headers=VIEW,params={'outcome':'review_candidate'}).json()['items'][0]['id']
        url=seed+'/observations/'+oid+'/review'
        self.assertEqual(self.client.post(url,headers=REVIEW,json=dict(status='assigned',expected_status='needs_verification',acknowledge=True,note='Private note do not export')).status_code,200)
        d=self.check(self.create('guard',outcome='review_candidate'))
        self.assertEqual(d['data_class'],'synthetic')
        self.assertEqual(d['payload']['rows'][0]['review_status'],'assigned')
        self.assertNotIn('Private note',json.dumps(d))
        self.assertEqual(self.client.post(url,headers=REVIEW,json=dict(status='resolved',expected_status='assigned',acknowledge=True,note='Synthetic resolved')).status_code,200)
        self.assertEqual(self.get('/reports/'+d['id']).json()['payload']['rows'][0]['review_status'],'assigned')
        self.client.post('/api/v1/watch/demo/seed',headers=ADMIN)
        d=self.check(self.create('scenario',risk_band='high'))
        self.assertEqual(d['row_count'],1)
        self.assertEqual(d['data_class'],'synthetic')
        self.assertEqual(d['payload']['rows'][0]['risk_band'],'high')
    def test_reconciliation_scope(self):
        a,b=self.fixture()
        r=self.run_create(a,b).json()
        d=self.get('/overview').json()
        self.assertEqual(d['reconciliation']['active_runs'],1)
        self.assertEqual(d['reconciliation']['latest']['groups']['match_status'],{'exact_research_candidate':1})
        d=self.check(self.create('reconciliation',run_id=r['id']))
        self.assertEqual({s['sha256'] for s in d['payload']['sources']},{a['sha256'],b['sha256']})
        self.assertEqual(self.action(b,'reject').status_code,200)
        self.assertEqual(self.get('/reports/'+d['id']).status_code,409)
        self.assertEqual(self.get('/report-options').json()['reconciliation'],[])
    def test_csv_formula_sanitization(self):
        for s in ['=1+1','\t=1+1','\r@foo',' ＋1','\u200b=1','-cmd']:
            self.assertTrue(safe_cell(s).startswith("'"),repr(s))
        self.assertEqual(safe_cell(123),'123')
        self.assertEqual(safe_cell(False),'false')
        self.assertEqual(safe_cell(None),'')
