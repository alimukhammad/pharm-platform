import json
import os
import tempfile
import unittest
import uuid
from urllib.parse import urlsplit,urlunsplit
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app
from app.staging_store import Store
from app.staging_adapters import parse

ROOT=Path(__file__).resolve().parents[2]
TRADE=(ROOT/'project/fixtures/comtrade-test-only.json').read_bytes()
BASE='/api/v1/ingestion'
ADMIN={'Authorization':'Bearer admin-test-token'}
REVIEW={'Authorization':'Bearer reviewer-test-token'}
VIEW={'Authorization':'Bearer viewer-test-token'}

class StagingTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.env={k:os.environ.get(k) for k in ('DATABASE_URL','INGEST_ADMIN_TOKEN','INGEST_REVIEWER_TOKEN','INGEST_VIEWER_TOKEN')}
        self.pg=os.getenv('TEST_POSTGRES_URL')
        if self.pg:
            # The configured server must be disposable. Every test creates and drops its own database.
            import psycopg
            from psycopg import sql
            self.dbname='sprint04_test_'+uuid.uuid4().hex
            with psycopg.connect(self.pg,autocommit=True) as c:
                c.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(self.dbname)))
            parsed=urlsplit(self.pg)
            self.url=urlunsplit(parsed._replace(path='/'+self.dbname))
        else:
            self.url='sqlite:///'+str(Path(self.temp.name)/'demo.db')
        os.environ.update(DATABASE_URL=self.url,INGEST_ADMIN_TOKEN='admin-test-token',INGEST_REVIEWER_TOKEN='reviewer-test-token',INGEST_VIEWER_TOKEN='viewer-test-token')
        self.client=TestClient(app)
    def tearDown(self):
        self.client.close()
        for k,v in self.env.items():
            if v is None: os.environ.pop(k,None)
            else: os.environ[k]=v
        if self.pg:
            import psycopg
            from psycopg import sql
            with psycopg.connect(self.pg,autocommit=True) as c:
                c.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(self.dbname)))
        self.temp.cleanup()
    def upload(self,content=TRADE,source='un-comtrade',name='trade.json',auth=ADMIN,authorized=True):
        return self.client.post(BASE+'/batches',headers=auth,data={'source_id':source,'authorized_use':str(authorized).lower()},files={'file':(name,content)})
    def action(self,b,action,auth=REVIEW,ack=True):
        return self.client.post(BASE+'/batches/'+b['id']+'/'+action,headers=auth,json={'note':'Test review only: source and limitations acknowledged','acknowledge':ack})
    def test_roles_and_attestation(self):
        self.assertEqual(self.upload(auth={}).status_code,401)
        self.assertEqual(self.upload(auth=REVIEW).status_code,403)
        self.assertEqual(self.upload(authorized=False).status_code,422)
    def test_persistence_and_idempotency(self):
        if self.pg:
            import psycopg
            with psycopg.connect(self.url) as c:
                c.execute((ROOT/'infra/schema.sql').read_text())
        b=self.upload().json()
        self.assertEqual(b['status'],'staged')
        self.assertEqual(Store(self.url).detail(b['id'])['sha256'],b['sha256'])
        second=self.upload(name='renamed.json').json()
        self.assertTrue(second['duplicate'])
        self.assertEqual(b['id'],second['id'])
        with Store(self.url).transaction() as c:
            self.assertEqual(bytes(c.execute('SELECT raw_bytes FROM sprint04_batches').fetchone()['raw_bytes']),TRADE)
        self.assertEqual(len(Store(self.url).detail(b['id'])['audit']),1)
    def test_state_roles_and_promotion(self):
        b=self.upload().json()
        self.assertEqual(self.action(b,'promote').status_code,409)
        self.assertEqual(self.action(b,'validate').status_code,403)
        self.assertEqual(self.action(b,'validate',ADMIN).status_code,200)
        self.assertEqual(self.action(b,'approve',ADMIN).status_code,403)
        self.assertEqual(self.action(b,'approve',ack=False).status_code,409)
        self.assertEqual(self.action(b,'approve').status_code,200)
        self.assertEqual(self.action(b,'promote').status_code,200)
        self.assertEqual(self.action(b,'promote').status_code,409)
        tr=self.client.get(BASE+'/promoted/trade',headers=VIEW).json()['items']
        self.assertEqual(len(tr),1)
        self.assertEqual(tr[0]['weight_kg'],'12345.678')
        self.assertEqual(tr[0]['value_usd'],'1234567.0')
        self.assertIs(tr[0]['isReported'],False)
        self.assertEqual(tr[0]['level'],'aggregate_trade')
        self.assertEqual(len(Store(self.url).detail(b['id'])['audit']),4)
    def test_duplicate_natural_key_different_file(self):
        b=self.upload().json()
        for a,role in [('validate',ADMIN),('approve',REVIEW),('promote',REVIEW)]: self.assertEqual(self.action(b,a,role).status_code,200)
        b2=self.upload(TRADE+b'\n ').json()
        self.assertFalse(b2['duplicate'])
        for a,role in [('validate',ADMIN),('approve',REVIEW)]: self.assertEqual(self.action(b2,a,role).status_code,200)
        self.assertEqual(self.action(b2,'promote').status_code,409)
        self.assertEqual(Store(self.url).detail(b2['id'])['status'],'approved')
        self.assertEqual(len(Store(self.url).trade(50,0)),1)
    def test_invalid_and_failed_preserved(self):
        doc=json.loads(TRADE);doc['data'][0]['primaryValue']=-1
        b=self.upload(json.dumps(doc).encode()).json()
        self.assertEqual(b['errors'],1)
        self.assertEqual(self.action(b,'validate',ADMIN).status_code,200)
        self.assertEqual(self.action(b,'approve').status_code,409)
        self.assertEqual(self.action(b,'reject').status_code,200)
        broken=self.upload(b'{').json()
        self.assertEqual(broken['status'],'failed')
        self.assertEqual(Store(self.url).records(broken['id'],50,0)['count'],1)
    def test_mpa_research_only(self):
        csv='Pharm ID,Торговая марка,МНН,Производитель,Упаковка ЛП,Номер регистрации,Валюта,Предельная цена  (*для отечественных производителей НДС включен в предельную цену),Оптовая цена (с НДС),Розничная цена UZS (с НДС),ИД упаковки\n,Test,INN,Maker,10 tablets,REG,Доллар США,1.25,20000,24000,123\n'
        b=self.upload(csv.encode(),'mpa-reference-prices','p.csv').json()
        self.assertEqual((b['total'],b['errors'],b['warnings']),(1,0,1))
        r=Store(self.url).records(b['id'],10,0)['items'][0]
        n=r['normalized'];self.assertEqual(n['reference_currency'],'USD');self.assertEqual(n['retail_currency'],'UZS');self.assertIsNone(n['wholesale_currency'])
        self.assertIn('missing_effective_date',[x['code'] for x in r['issues']])
        self.assertFalse(n['operational_price_eligible'])
        self.assertEqual(self.action(b,'validate',ADMIN).status_code,200)
        self.assertEqual(self.action(b,'approve').status_code,200)
        self.assertEqual(self.action(b,'promote').status_code,409)
        self.assertEqual(self.client.get(BASE+'/batches/'+b['id']+'/records',headers=VIEW).status_code,403)
    def test_comtrade_scope(self):
        doc=json.loads(TRADE);doc['data'][0]['cmdCode']='3003'
        self.assertEqual(self.upload(json.dumps(doc).encode()).json()['errors'],1)
    def test_duplicates_within_trade(self):
        doc=json.loads(TRADE);doc['data']*=2;doc['count']=2
        self.assertEqual(self.upload(json.dumps(doc).encode()).json()['errors'],2)
    def test_promotion_is_atomic_on_cross_batch_conflict(self):
        b=self.upload().json()
        for a,role in [('validate',ADMIN),('approve',REVIEW),('promote',REVIEW)]: self.assertEqual(self.action(b,a,role).status_code,200)
        doc=json.loads(TRADE)
        other=dict(doc['data'][0],partnerCode=156,partnerISO='CHN')
        doc['data'].insert(0,other);doc['count']=2
        second=self.upload(json.dumps(doc).encode()).json()
        for a,role in [('validate',ADMIN),('approve',REVIEW)]: self.assertEqual(self.action(second,a,role).status_code,200)
        self.assertEqual(self.action(second,'promote').status_code,409)
        self.assertEqual(len(Store(self.url).trade(50,0)),1)
        self.assertEqual(Store(self.url).detail(second['id'])['status'],'approved')
    def test_state_register_provisional_and_no_promotion(self):
        content=b'Product,Registration number,Manufacturer\nDemo medicine,REG-1,Maker\n'
        b=self.upload(content,'state-register','state.csv').json()
        self.assertEqual((b['total'],b['errors'],b['warnings']),(1,0,1))
        self.assertFalse(b['promotion_eligible'])
        self.assertEqual(self.action(b,'validate',ADMIN).status_code,200)
        self.assertEqual(self.action(b,'approve').status_code,200)
        self.assertEqual(self.action(b,'promote').status_code,409)
    def test_real_workbook(self):
        path=os.getenv('TEST_REFERENCE_WORKBOOK')
        if not path: self.skipTest('Supply exact workbook path using TEST_REFERENCE_WORKBOOK')
        content=Path(path).read_bytes()
        b=self.upload(content,'mpa-reference-prices','referent-prices.xlsx').json()
        self.assertEqual((b['total'],b['errors'],b['warnings']),(12879,0,12879))
        self.assertFalse(b['promotion_eligible'])
        self.assertEqual(Store(self.url).records(b['id'],1,12878)['count'],12879)
        first=Store(self.url).records(b['id'],1,0)['items'][0]['normalized']
        self.assertEqual(first['pharm_id'],'1010002')
        self.assertEqual(first['package_id'],'819')
        self.assertEqual(first['retail_uzs_vat'],'20092.80')
        self.assertEqual(self.upload(content,'mpa-reference-prices','renamed.xlsx').json()['id'],b['id'])

if __name__=='__main__': unittest.main()
