import os
import unittest
from pathlib import Path
import test_staging_sprint04 as old
from app.staging_store import Store

BASE='/api/v1/catalogue/snapshots'
ADMIN,REVIEW,VIEW=old.ADMIN,old.REVIEW,old.VIEW
HEADER='Pharm ID,Торговая марка,МНН,Производитель,Упаковка ЛП,Номер регистрации,Валюта,Предельная цена  (*для отечественных производителей НДС включен в предельную цену),Оптовая цена (с НДС),Розничная цена UZS (с НДС),ИД упаковки\n'
ROW='101,Тест,INN,Maker,10 tablets,REG,Доллар США,1.25,20000,24000,123\n'
BODY={'decision':'research_reviewed','note':'Research review only; source remains unverified','acknowledge':True}
class CatalogueTests(unittest.TestCase):
    setUp=old.StagingTests.setUp
    tearDown=old.StagingTests.tearDown
    upload=old.StagingTests.upload
    action=old.StagingTests.action
    def mpa(self,rows=ROW,validate=True):
        b=self.upload((HEADER+rows).encode(),'mpa-reference-prices','p.csv').json()
        if validate: self.assertEqual(self.action(b,'validate',ADMIN).status_code,200)
        return BASE+'/'+b['id'],b
    def get(self,path,auth=VIEW,**params):
        return self.client.get(path,headers=auth,params=params)
    def index(self,path,auth=ADMIN):
        return self.client.post(path+'/index',headers=auth)
    def test_roles_and_lifecycle(self):
        path,b=self.mpa(validate=False)
        self.assertEqual(self.get(BASE,{}).status_code,401)
        self.assertEqual(self.index(path).status_code,409)
        self.assertEqual(self.action(b,'validate',ADMIN).status_code,200)
        self.assertEqual(self.get(path+'/records').status_code,409)
        self.assertEqual(self.index(path,REVIEW).status_code,403)
        self.assertFalse(self.index(path).json()['duplicate'])
        self.assertTrue(self.index(path).json()['duplicate'])
        self.assertEqual(self.get(BASE).json()['items'][0]['row_count'],1)
        self.assertEqual(self.get(path+'/records/1').status_code,200)
        self.assertNotIn('original',self.get(path+'/records/1').json())
        self.assertIn('original',self.get(path+'/records/1',REVIEW).json())
        self.assertEqual(self.action(b,'approve').status_code,200)
        self.assertEqual(self.action(b,'promote').status_code,409)
        self.assertEqual(self.action(b,'reject').status_code,200)
        self.assertEqual(self.get(BASE).json()['items'],[])
        for suffix in ('/records','/records/1','/summary','/records/1/history'):
            self.assertEqual(self.get(path+suffix).status_code,409)
        trade=self.upload().json()
        self.assertEqual(self.action(trade,'validate',ADMIN).status_code,200)
        self.assertEqual(self.index(BASE+'/'+trade['id']).status_code,409)
    def test_search_and_duplicate_flags(self):
        path,_=self.mpa(ROW+ROW.replace('Тест','Тест2').replace('24000','25000')+ROW.replace('101,',' ,').replace('123','456').replace('Тест','Percent%'))
        self.assertEqual(self.index(path).status_code,200)
        data=self.get(path+'/summary').json()
        self.assertEqual(data['counts']['rows'],3)
        self.assertEqual(data['counts']['conflicts'],2)
        self.assertEqual(data['counts']['distinct_package_ids'],2)
        self.assertEqual(data['counts']['missing_pharm_id'],1)
        for params,n in [({'q':'тЕст'},2),({'q':'%'},1),({'package_id':'123'},2),({'pharm_id':'101'},2),({'pharm_id':'10'},0),({'currency':'USD'},3),({'quality':'missing_pharm_id'},1),({'quality':'identifier_conflict'},2)]:
            self.assertEqual(self.get(path+'/records',**params).json()['count'],n)
        self.assertEqual(len(self.get(path+'/records',limit=1,offset=1).json()['items']),1)
        row=self.get(path+'/records/1').json()
        self.assertEqual(row['reference_value'],'1.25')
        self.assertEqual(row['reference_currency'],'USD')
        self.assertEqual(row['retail_currency'],'UZS')
        self.assertEqual(row['wholesale_currency'],'')
        self.assertFalse(row['operational_price_eligible'])
        self.assertEqual(row['missing_effective'],1)
        self.assertEqual(self.get(path+'/records/99').status_code,404)
    def test_history_respects_exact_ids_and_rejection(self):
        a,_=self.mpa()
        b,batch=self.mpa(ROW.replace('24000','25000'))
        c,_=self.mpa(ROW.replace('Maker','Other manufacturer'))
        d,_=self.mpa(ROW.replace('123','999'))
        for p in (a,b,c,d): self.assertEqual(self.index(p).status_code,200)
        h=self.get(a+'/records/1/history').json()
        self.assertEqual(h['count'],3)
        self.assertEqual(sum(r['identity_status']=='same_source_fields_unverified' for r in h['items']),2)
        self.assertEqual(sum(r['identity_status']=='manual_reconciliation_required' for r in h['items']),1)
        self.assertEqual(self.action(batch,'reject').status_code,200)
        self.assertEqual(self.get(a+'/records/1/history').json()['count'],2)
    def test_row_reviews_retained_without_promotion(self):
        p,b=self.mpa(ROW+ROW.replace('101','102').replace('123','456').replace('1.25','-1'))
        self.assertEqual(self.index(p).status_code,200)
        def review(num,auth=REVIEW,**kwargs):
            return self.client.post(p+f'/records/{num}/review',headers=auth,json=dict(BODY,**kwargs))
        self.assertEqual(review(1,ADMIN).status_code,403)
        self.assertEqual(review(1,acknowledge=False).status_code,409)
        self.assertEqual(review(2).status_code,409)
        self.assertEqual(review(2,decision='follow_up',acknowledge=False).status_code,200)
        self.assertEqual(review(1,decision='follow_up').status_code,200)
        self.assertEqual(review(1).status_code,200)
        r=self.get(p+'/records/1',REVIEW).json()
        self.assertEqual(r['review_status'],'research_reviewed')
        self.assertEqual(len(r['reviews']),2)
        self.assertFalse(r['operational_price_eligible'])
        self.assertEqual(self.get(p+'/records',review_status='research_reviewed').json()['count'],1)
        self.assertEqual(self.get(p+'/summary').json()['counts']['pending_review'],0)
        self.assertEqual(len([x for x in Store(self.url).detail(b['id'])['audit'] if x['action'].startswith('catalogue_row')]),3)
    def test_actual_reference_workbook(self):
        workbook=os.getenv('TEST_REFERENCE_WORKBOOK')
        if not workbook: self.skipTest('Set TEST_REFERENCE_WORKBOOK to the supplied actual workbook')
        b=self.upload(Path(workbook).read_bytes(),'mpa-reference-prices','referent-prices.xlsx').json()
        self.assertEqual(self.action(b,'validate',ADMIN).status_code,200)
        p=BASE+'/'+b['id']
        self.assertEqual(self.index(p).json()['row_count'],12879)
        summary=self.get(p+'/summary').json()
        c=summary['counts']
        self.assertEqual((c['rows'],c['distinct_package_ids'],c['missing_pharm_id'],c['missing_effective']),(12879,12879,179,12879))
        self.assertEqual(dict((x['label'],x['count']) for x in summary['groups']['reference_currency']),{'USD':6376,'UZS':5679,'EUR':523,'RUB':301})
        result=self.get(p+'/records',package_id='819').json()
        self.assertEqual(result['count'],1)
        self.assertEqual(result['items'][0]['pharm_id'],'1010002')
        self.assertEqual(result['items'][0]['retail_value'],'20092.80')
        self.assertEqual(self.get(p+'/records',quality='missing_pharm_id').json()['count'],179)
        self.assertGreater(self.get(p+'/records',q='золан').json()['count'],0)
        self.assertEqual(self.get(p+'/records/1/history').json()['count'],1)

if __name__=='__main__': unittest.main()
