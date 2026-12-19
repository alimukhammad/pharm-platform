import unittest
from uuid import uuid4
import test_staging_sprint04 as old
from app.guard_demo import evaluate,REFERENCES,seed_observations,digest
from app.guard_store import GuardStore

BASE='/api/v1/guard/demo'
ADMIN,REVIEW,VIEW=old.ADMIN,old.REVIEW,old.VIEW
BASE_INPUT=seed_observations()[0][1]

class GuardTests(unittest.TestCase):
    setUp=old.StagingTests.setUp
    tearDown=old.StagingTests.tearDown
    def create(self,auth=ADMIN,request_id=None,**kwargs):
        body=dict(BASE_INPUT,request_id=str(request_id or uuid4()),**{})
        body.update(kwargs)
        return self.client.post(BASE+'/observations',headers=auth,json=body)
    def get(self,path,auth=VIEW,**params):
        return self.client.get(BASE+path,headers=auth,params=params)
    def seed(self,auth=ADMIN): return self.client.post(BASE+'/seed',headers=auth)
    def review(self,oid,target,expected='needs_verification',ack=True,auth=REVIEW,note='Synthetic example review only'):
        return self.client.post(BASE+'/observations/'+oid+'/review',headers=auth,json={'status':target,'expected_status':expected,'acknowledge':ack,'note':note})
    def test_seed_roles_counts_and_isolation(self):
        self.assertEqual(self.get('/summary',{}).status_code,401)
        self.assertEqual(self.seed(REVIEW).status_code,403)
        self.assertEqual(self.seed().json()['created'],11)
        self.assertEqual(self.seed().json()['existing'],11)
        d=self.get('/summary').json()
        self.assertEqual(d['count'],11)
        self.assertEqual(d['groups']['outcome'],{'review_candidate':1,'no_exceedance':2,'blocked':8})
        self.assertEqual(d['groups']['review_status'],{'needs_verification':1,'not_applicable':10})
        rs=self.get('/observations',outcome='blocked',limit=3,offset=2).json()
        self.assertEqual(rs['count'],8);self.assertEqual(len(rs['items']),3)
        self.assertTrue(all(r['evaluation']['variance_pct'] is None for r in rs['items']))
        with GuardStore(self.url).transaction() as c:
            for table in ('sprint04_batches','sprint05_snapshots','sprint06_runs'):
                self.assertEqual(c.execute('SELECT COUNT(*) AS n FROM '+table).fetchone()['n'],0)
    def test_exact_decimal_variance_and_idempotence(self):
        request_id=uuid4()
        r=self.create(request_id=request_id).json()
        self.assertFalse(r['duplicate']);self.assertEqual(r['outcome'],'review_candidate')
        ev=r['evaluation'];self.assertEqual(ev['variance_amount'],'2500.00');self.assertEqual(ev['variance_pct'],'20.8333')
        self.assertEqual(ev['severity'],'high');self.assertEqual(ev['fixture_sha256'],digest(REFERENCES))
        self.assertTrue(ev['price_comparison_performed']);self.assertTrue(all(c['passed'] for c in ev['checks']))
        self.assertEqual(ev['reference_snapshot']['reference_price'],'12000.00')
        self.assertEqual(self.create(request_id=request_id).json()['id'],r['id'])
        self.assertTrue(self.create(request_id=request_id).json()['duplicate'])
        self.assertEqual(self.create(request_id=request_id,observed_price='15000').status_code,409)
        self.assertEqual(self.get('/observations/'+r['id']).json()['events'][0]['new_status'],'needs_verification')
        tiny=self.create(observed_price='12000.01').json()
        self.assertEqual(tiny['outcome'],'review_candidate')
        self.assertEqual(tiny['evaluation']['variance_amount'],'0.01')
        equal=self.create(observed_price='12000').json()
        self.assertEqual(equal['outcome'],'no_exceedance')
        self.assertEqual(equal['evaluation']['variance_pct'],'0.0000')
    def test_fail_closed_all_dimensions(self):
        cases=[
         ({'pharm_id':'DEMO-PHARM-B'},'exact_identity','conflicting_identifiers'),
         ({'package_id':'DEMO-PACK-UNKNOWN'},'exact_identity','unmatched'),
         ({'package_id':'DEMO-PACK-C','pharm_id':'DEMO-PHARM-C','pack_quantity':20},'exact_identity','ambiguous'),
         ({'currency':'USD'},'currency','exact_synthetic'),
         ({'price_basis':'retail_per_unit'},'price_basis','exact_synthetic'),
         ({'price_basis':'wholesale_per_pack'},'price_basis','exact_synthetic'),
         ({'pack_quantity':20},'pack_quantity','exact_synthetic'),
         ({'vat_included':False},'vat','exact_synthetic'),
         ({'observed_on':'2025-12-31'},'effective_date','exact_synthetic'),
         ({'observed_on':'2027-01-01'},'effective_date','exact_synthetic')]
        for overrides,reason,status in cases:
            with self.subTest(reason=reason,overrides=overrides):
                r=self.create(**overrides).json()
                self.assertEqual(r['outcome'],'blocked')
                ev=r['evaluation'];self.assertEqual(ev['match_status'],status)
                self.assertIsNone(ev['variance_amount']);self.assertIsNone(ev['variance_pct'])
                self.assertFalse(ev['price_comparison_performed'])
                self.assertIn(reason,[c['check'] for c in ev['checks'] if not c['passed']])
                self.assertEqual(self.review(r['id'],'assigned').status_code,409)
        for d in ['2026-01-01','2026-12-31']:
            self.assertEqual(self.create(observed_on=d).json()['outcome'],'review_candidate')
    def test_invalid_inputs_and_reference_gates(self):
        self.assertEqual(self.create(auth=VIEW).status_code,403)
        for overrides in [{'is_synthetic':False},{'is_synthetic':'true'},{'package_id':'819'},{'pharm_id':'1010002'},{'observed_price':'-1'},{'observed_price':'NaN'},{'observed_price':'0'},{'observed_price':'1e3'},{'observed_price':'1.005'},{'pack_quantity':0},{'pack_quantity':True},{'vat_included':'true'},{'real_pharmacy':'example'}]:
            self.assertEqual(self.create(**overrides).status_code,422,overrides)
        for ref in [dict(REFERENCES[0],reference_price='0'),dict(REFERENCES[0],reference_price='NaN'),dict(REFERENCES[0],data_class='user_supplied_public_source_unverified')]:
            r=evaluate(BASE_INPUT,[ref]);self.assertFalse(r['price_comparison_performed']);self.assertEqual(r['outcome'],'blocked')
        self.assertEqual(evaluate(dict(BASE_INPUT,pharm_id=''))['match_status'],'incomplete_identity')
    def test_role_review_transition_audit_and_persistence(self):
        r=self.create().json();oid=r['id']
        self.assertEqual(self.review(oid,'assigned',auth=ADMIN).status_code,403)
        self.assertEqual(self.review(oid,'assigned',ack=False).status_code,409)
        self.assertEqual(self.review(oid,'resolved').status_code,409)
        self.assertEqual(self.review(oid,'assigned').status_code,200)
        self.assertEqual(self.review(oid,'dismissed').status_code,409)
        self.assertEqual(self.review(oid,'resolved',expected='assigned').status_code,200)
        self.assertEqual(self.review(oid,'needs_verification',expected='resolved').status_code,200)
        stored=GuardStore(self.url).detail(oid)
        self.assertEqual(stored['review_status'],'needs_verification')
        self.assertEqual([e['new_status'] for e in stored['events']],['needs_verification','assigned','resolved','needs_verification'])
        self.assertEqual(stored['evaluation'],r['evaluation'])
        self.assertEqual(self.get('/observations',review_status='needs_verification').json()['count'],1)
        self.assertEqual(self.get('/observations/missing').status_code,404)
        self.assertEqual(self.client.patch('/api/v1/guard/alerts/guard-obs-001',json={'status':'resolved','note':'legacy write'}).status_code,410)
