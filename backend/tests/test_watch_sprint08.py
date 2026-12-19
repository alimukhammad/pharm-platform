import json
import unittest
from uuid import uuid4
import test_staging_sprint04 as old
from app.watch import compare_trade,scenario_result,seed_scenarios
from app.watch_store import WatchStore

BASE='/api/v1/watch';ADMIN,REVIEW,VIEW=old.ADMIN,old.REVIEW,old.VIEW
RAW=json.loads(old.TRADE)['data'][0]
SCENARIO=seed_scenarios()[0][1]

class WatchTests(unittest.TestCase):
    setUp=old.StagingTests.setUp
    tearDown=old.StagingTests.tearDown
    upload=old.StagingTests.upload
    action=old.StagingTests.action
    def get(self,path,auth=VIEW,**params): return self.client.get(BASE+path,headers=auth,params=params)
    def promote(self,rows):
        b=self.upload(json.dumps({'elapsedTime':'test','count':len(rows),'data':rows,'error':''}).encode(),'un-comtrade','test-trade.json').json()
        for action,role in [('validate',ADMIN),('approve',REVIEW),('promote',REVIEW)]:self.assertEqual(self.action(b,action,role).status_code,200)
        return b
    def compare(self,**kwargs):
        p=dict(classification='H6',flow='M',partner_code=0,year_from=2024,year_to=2025);p.update(kwargs)
        return self.get('/trade/compare',**p).json()
    def create(self,auth=ADMIN,request_id=None,**kwargs):
        p=dict(SCENARIO,request_id=str(request_id or uuid4()));p.update(kwargs)
        return self.client.post(BASE+'/demo/scenarios',headers=auth,json=p)
    def test_test_only_response_review_gate(self):
        self.assertEqual(self.get('/trade/dimensions',{}).status_code,401)
        self.assertEqual(self.get('/trade/dimensions').json()['count'],0)
        b=self.upload().json()
        self.assertEqual(self.action(b,'validate',ADMIN).status_code,200)
        self.assertEqual(self.action(b,'approve',REVIEW).status_code,200)
        self.assertEqual(self.get('/trade/records').json()['count'],0)
        self.assertEqual(self.action(b,'promote',REVIEW).status_code,200)
        d=self.get('/trade/dimensions').json();self.assertEqual((d['world_count'],d['non_world_count']),(1,0))
        r=self.get('/trade/records').json()['items'][0]
        self.assertEqual(r['value_usd'],'1234567.0')
        self.assertEqual(r['weight_kg'],'12345.678')
        self.assertEqual(r['sha256'],b['sha256']);self.assertEqual(r['batch_id'],b['id'])
        self.assertEqual(r['locator'],'data[0]');self.assertEqual(r['partner_desc'],'World')
        self.assertEqual(r['data_class'],'user_supplied_public_source_unverified')
        self.assertIs(r['isReported'],False)
        self.assertIs(r['isAggregate'],True)
        d=self.compare();self.assertEqual(d['status'],'blocked');self.assertEqual(d['candidate_counts'],{'from':0,'to':1})
        self.assertEqual(d['metrics'],{})
        self.assertIn('not independently verified',d['notice'])
    def test_filter_comparison_no_double_count(self):
        # Invented historical/partner variants ONLY in disposable QA, not claims of source values.
        prior=dict(RAW,period='2024',primaryValue=1000000,netWgt=10000)
        country=dict(RAW,partnerCode=156,partnerISO='CHN',partnerDesc='Synthetic test partner',primaryValue=250000000,netWgt=5000000)
        different=dict(prior,classificationCode='H5',primaryValue=999)
        export=dict(prior,flowCode='X',primaryValue=7)
        self.promote([RAW,prior,country,different,export])
        d=self.get('/trade/dimensions').json();self.assertEqual((d['count'],d['world_count'],d['non_world_count']),(5,4,1))
        self.assertEqual(self.get('/trade/records',scope='all',period=2025).json()['count'],2)
        self.assertEqual(self.get('/trade/records',scope='non_world',period=2025).json()['items'][0]['partnerCode'],156)
        d=self.get('/trade/records',scope='all',classification='H6',flow='M',limit=1,offset=1).json()
        self.assertEqual(d['count'],3);self.assertEqual(len(d['items']),1);self.assertEqual(d['aggregation'],'none')
        d=self.compare();self.assertEqual(d['status'],'compared')
        self.assertEqual(d['metrics']['value_usd']['delta'],'234567.00')
        self.assertEqual(d['metrics']['value_usd']['change_pct'],'23.4567')
        self.assertEqual(d['metrics']['weight_kg']['delta'],'2345.678')
        self.assertEqual(d['source_flags']['isReported'],{'from':False,'to':False})
        for args in [{'classification':'H5'},{'flow':'X'},{'partner_code':156},{'year_from':2025,'year_to':2024}]:
            self.assertEqual(self.compare(**args)['status'],'blocked')
    def test_zero_baseline_and_incompatible_partner(self):
        self.promote([dict(RAW,period='2024',primaryValue=0,netWgt=0),RAW])
        d=self.compare();self.assertEqual(d['status'],'compared')
        self.assertIsNone(d['metrics']['value_usd']['change_pct']);self.assertIsNone(d['metrics']['weight_kg']['change_pct'])
        self.assertEqual(d['metrics']['value_usd']['delta'],'1234567.00')
        rows=self.get('/trade/records',scope='all').json()['items']
        altered=[dict(r,partnerISO='XXX') if r['period']=='2024' else r for r in rows]
        self.assertEqual(compare_trade(altered,'H6','M',0,2024,2025)['status'],'blocked')
        duplicate=rows+[dict(rows[0])]
        self.assertEqual(compare_trade(duplicate,'H6','M',0,2024,2025)['status'],'blocked')
    def test_scenario_roles_seed_math_and_persistence(self):
        self.assertEqual(self.get('/demo/summary',{}).status_code,401)
        self.assertEqual(self.client.post(BASE+'/demo/seed',headers=REVIEW).status_code,403)
        self.assertEqual(self.client.post(BASE+'/demo/seed',headers=ADMIN).json()['created'],3)
        self.assertEqual(self.client.post(BASE+'/demo/seed',headers=ADMIN).json()['existing'],3)
        self.assertEqual(self.get('/demo/summary').json()['bands'],{'low':1,'moderate':1,'high':1})
        rid=uuid4();r=self.create(request_id=rid).json()
        self.assertEqual(r['result']['days_cover'],'6.0000')
        self.assertEqual(r['result']['projected_gap_days'],'4.0000')
        self.assertEqual(r['result']['projected_unmet_units'],'80.0000')
        self.assertEqual(r['risk_band'],'moderate')
        self.assertEqual(self.create(request_id=rid).json()['id'],r['id'])
        self.assertEqual(self.create(request_id=rid,available_units=121).status_code,409)
        self.assertEqual(WatchStore(self.url).scenario_detail(r['id'])['result'],r['result'])
        self.assertEqual(self.get('/demo/scenarios',risk_band='moderate',limit=1).json()['count'],2)
        self.assertEqual(self.get('/demo/scenarios/missing').status_code,404)
        self.assertEqual(self.get('/trade/dimensions').json()['count'],0)
    def test_scenario_boundaries_input_validation(self):
        for kwargs,band,gap in [
         ({'available_units':60},'high','7.0000'),({'available_units':61},'moderate','6.9500'),
         ({'available_units':200},'low','0.0000'),({'available_units':0,'lead_time_days':'0'},'low','0.0000'),
         ({'available_units':0,'lead_time_days':'1','avg_daily_demand':'0.25'},'moderate','1.0000'),
        ]:
            with self.subTest(kwargs=kwargs):
                r=self.create(**kwargs).json();self.assertEqual(r['risk_band'],band);self.assertEqual(r['result']['projected_gap_days'],gap)
        self.assertEqual(self.create(auth=VIEW).status_code,403)
        for inputs in [{'is_synthetic':False},{'is_synthetic':'true'},{'available_units':-1},{'available_units':True},{'avg_daily_demand':'0'},{'avg_daily_demand':'NaN'},{'avg_daily_demand':'1e3'},{'avg_daily_demand':'1.001'},{'lead_time_days':'-1'},{'lead_time_days':'Infinity'},{'product':'Actual medicine'},{'region':'Tashkent'},{'batch_id':'real-data'}]:
            self.assertEqual(self.create(**inputs).status_code,422,inputs)
        with self.assertRaises(ValueError):scenario_result(dict(SCENARIO,is_synthetic=False))
