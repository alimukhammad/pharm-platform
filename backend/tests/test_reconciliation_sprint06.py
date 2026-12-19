import os
import unittest
from pathlib import Path
import test_staging_sprint04 as old
from app.reconciliation import identity,build_lookup,compare,price_readiness
from datetime import date

BASE='/api/v1/reconciliation'; ADMIN,REVIEW,VIEW=old.ADMIN,old.REVIEW,old.VIEW
MPA_HEADER='Pharm ID,Торговая марка,МНН,Производитель,Упаковка ЛП,Номер регистрации,Валюта,Предельная цена (*для отечественных производителей НДС включен в предельную цену),Оптовая цена (с НДС),Розничная цена UZS (с НДС),ИД упаковки,valid from,valid to\n'
MPA_ROW='DEMO-PH,Demo medicine,Demo INN,Demo maker,10 tablets,DEMO-REG,Доллар США,1.25,20000,24000,DEMO-PACK,2026-01-01,2026-12-31\n'
STATE_HEADER='Pharm ID,Package ID,Product,INN,Manufacturer,Pack description,Registration number\n'
STATE_ROW='DEMO-PH,DEMO-PACK,Demo medicine,Demo INN,Demo maker,10 tablets,DEMO-REG\n'
class ReconciliationTests(unittest.TestCase):
    setUp=old.StagingTests.setUp
    tearDown=old.StagingTests.tearDown
    upload=old.StagingTests.upload
    action=old.StagingTests.action
    def stage(self,source,name,content):
        b=self.upload(content,source,name).json()
        self.assertEqual(self.action(b,'validate',ADMIN).status_code,200)
        if source=='mpa-reference-prices':
            self.assertEqual(self.client.post('/api/v1/catalogue/snapshots/'+b['id']+'/index',headers=ADMIN).status_code,200)
        return b
    def fixture(self,mpa=MPA_ROW,state=STATE_ROW):
        a=self.stage('mpa-reference-prices','synthetic-mpa.csv',(MPA_HEADER+mpa).encode())
        b=self.stage('state-register','synthetic-state.csv',(STATE_HEADER+state).encode())
        return a,b
    def run_create(self,a,b,auth=ADMIN):
        return self.client.post(BASE+'/runs',headers=auth,json={'mpa_batch_id':a['id'],'state_batch_id':b['id']})
    def get(self,path,auth=VIEW,**params):
        return self.client.get(BASE+path,headers=auth,params=params)
    def review(self,path,decision='research_link_confirmed',ack=True,auth=REVIEW):
        return self.client.post(BASE+path+'/review',headers=auth,json={'decision':decision,'acknowledge':ack,'note':'Synthetic fixture research review only'})
    def test_run_review_and_price_gate(self):
        a,b=self.fixture()
        self.assertEqual(self.get('/sources',{}).status_code,401)
        self.assertEqual(len(self.get('/sources').json()['state']),1)
        self.assertEqual(self.run_create(a,b,REVIEW).status_code,403)
        run=self.run_create(a,b).json();self.assertFalse(run['duplicate'])
        self.assertTrue(self.run_create(a,b).json()['duplicate'])
        p='/runs/'+run['id']
        self.assertEqual(self.get(p).json()['groups']['match_status'],{'exact_research_candidate':1})
        result=p+'/results/1'
        d=self.get(result).json()
        self.assertEqual(d['evidence']['selected_state_ordinal'],1)
        self.assertEqual(d['sources']['state']['sha256'],b['sha256'])
        self.assertEqual(d['mpa_locator'],'CSV:2')
        self.assertFalse(d['operational_price_eligible'])
        self.assertEqual(self.review(result,auth=ADMIN).status_code,403)
        self.assertEqual(self.review(result,ack=False).status_code,409)
        self.assertEqual(self.review(result).status_code,200)
        self.assertEqual(len(self.get(result).json()['reviews']),1)
        g=self.get(result+'/price-readiness',observed_on='2026-06-01',currency='UZS',package_id='DEMO-PACK').json()
        self.assertFalse(g['operational_price_eligible']);self.assertFalse(g['price_comparison_performed'])
        checks={x['check']:x['passed'] for x in g['checks']}
        self.assertTrue(checks['research_link']);self.assertTrue(checks['effective_date']);self.assertTrue(checks['currency'])
        self.assertFalse(checks['source_verification']);self.assertFalse(checks['canonical_identity'])
        g=self.get(result+'/price-readiness',observed_on='2027-01-01',currency='USD',package_id='WRONG').json()
        checks={x['check']:x['passed'] for x in g['checks']}
        self.assertFalse(checks['effective_date']);self.assertFalse(checks['currency']);self.assertFalse(checks['package'])
        self.assertEqual(self.get(p+'/results',review_status='research_link_confirmed').json()['count'],1)
        self.assertEqual(self.review(result,decision='follow_up',ack=False).status_code,200)
        self.assertEqual(len(self.get(result).json()['reviews']),2)
        self.assertEqual(self.get(p+'/results/999').status_code,404)
    def test_conflicts_and_registration_only(self):
        cases=[
         (STATE_ROW.replace('10 tablets','20 tablets'),'conflicting_identifiers'),
         (STATE_ROW.replace('DEMO-PH','OTHER-PH').replace('DEMO-PACK','OTHER-PACK'),'registration_only'),
         (STATE_ROW.replace('DEMO-PH','OTHER-PH'),'incomplete_identity'),
         (STATE_ROW+STATE_ROW.replace('Demo maker','Other maker'),'ambiguous'),
         (STATE_ROW.replace('10 tablets',''),'incomplete_identity'),
         (STATE_ROW.replace('DEMO-PH','OTHER').replace('DEMO-PACK','OTHER').replace('DEMO-REG','OTHER'),'unmatched'),
         (STATE_ROW.replace('Demo maker',''),'invalid_source')]
        a=self.stage('mpa-reference-prices','synthetic-mpa.csv',(MPA_HEADER+MPA_ROW).encode())
        for s,expected in cases:
            with self.subTest(expected=expected):
                b=self.stage('state-register','synthetic-state.csv',(STATE_HEADER+s).encode())
                p='/runs/'+self.run_create(a,b).json()['id']+'/results/1'
                self.assertEqual(self.get(p).json()['match_status'],expected)
                self.assertEqual(self.review(p).status_code,409)
                self.assertEqual(self.review(p,'follow_up',False).status_code,200)
    def test_split_ids_and_rejection(self):
        a,b=self.fixture(state=STATE_ROW.replace('DEMO-PH','OTHER-PH')+STATE_ROW.replace('DEMO-PACK','OTHER-PACK'))
        p='/runs/'+self.run_create(a,b).json()['id']
        self.assertEqual(self.get(p+'/results/1').json()['match_status'],'conflicting_identifiers')
        self.assertEqual(self.action(b,'reject').status_code,200)
        self.assertEqual(self.get('/runs').json()['items'],[])
        self.assertEqual(self.get(p).status_code,409)
        self.assertEqual(self.get(p+'/results').status_code,409)
        self.assertEqual(self.review(p+'/results/1',decision='follow_up').status_code,409)
        self.assertEqual(self.run_create(a,b).status_code,409)
    def test_missing_date_and_registry_scope(self):
        a,b=self.fixture(mpa=MPA_ROW.replace('2026-01-01,2026-12-31',','))
        p='/runs/'+self.run_create(a,b).json()['id']
        checks=self.get(p+'/results/1/price-readiness',observed_on='2026-06-01',currency='UZS',package_id='DEMO-PACK').json()['checks']
        self.assertFalse(next(x['passed'] for x in checks if x['check']=='effective_date'))
        self.assertEqual(self.run_create(a,a).status_code,409)
        self.assertEqual(self.action(a,'reject').status_code,200)
        self.assertEqual(self.get(p+'/results/1').status_code,409)
    def test_workbook_no_real_registry_inference(self):
        path=os.getenv('TEST_REFERENCE_WORKBOOK')
        if not path: self.skipTest('Exact reference workbook not supplied')
        a=self.stage('mpa-reference-prices','referent-prices.xlsx',Path(path).read_bytes())
        # Clearly synthetic non-overlapping fixture; not a State Register claim.
        b=self.stage('state-register','synthetic-unrelated-state.csv',(STATE_HEADER+STATE_ROW).encode())
        run=self.run_create(a,b).json()
        self.assertEqual(run['row_count'],12879)
        p='/runs/'+run['id']
        self.assertEqual(self.get(p).json()['groups']['match_status'],{'unmatched':12879})
        d=self.get(p+'/results',limit=5,offset=12874).json()
        self.assertEqual(d['count'],12879);self.assertEqual(len(d['items']),5)
        self.assertFalse(d['items'][0]['operational_price_eligible'])
        self.assertEqual(self.review(p+'/results/1').status_code,409)
