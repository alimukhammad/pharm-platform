"""Executive chart series remain segregated by exact World scope and observed year."""
import json,unittest
import test_staging_sprint04 as old
class DashboardTests(unittest.TestCase):
    setUp=old.StagingTests.setUp
    tearDown=old.StagingTests.tearDown
    upload=old.StagingTests.upload
    action=old.StagingTests.action
    def test_chart_series_scope_and_missing_year(self):
        self.assertEqual(self.client.get('/api/v1/executive/overview').status_code,401)
        source=json.loads(old.TRADE);r=source['data'][0]
        source['data']=[r,dict(r,period='2023',primaryValue=42),dict(r,period='2024',partnerCode=156,partnerISO='CHN',primaryValue=999),dict(r,period='2024',flowCode='X',primaryValue=71),dict(r,period='2024',classificationCode='H5',primaryValue=83)]
        source['count']=len(source['data']);b=self.upload(json.dumps(source).encode()).json()
        self.assertEqual(b['errors'],0)
        for a,role in [('validate',old.ADMIN),('approve',old.REVIEW),('promote',old.REVIEW)]:self.assertEqual(self.action(b,a,role).status_code,200)
        out=self.client.get('/api/v1/executive/overview',headers=old.VIEW).json()['trade']
        by={(x['classification'],x['flow']):x['points'] for x in out['annual_world_series']}
        self.assertEqual(set(by),{('H6','M'),('H6','X'),('H5','M')})
        self.assertEqual([x['period'] for x in by[('H6','M')]],['2023','2025'])
        self.assertEqual(by[('H6','M')][0]['value_usd'],'42')
        self.assertFalse(out['series_truncated'])
        self.assertTrue(all(x['sha256']==b['sha256'] for rows in by.values() for x in rows))
