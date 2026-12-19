import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import test_staging_sprint04 as old
from app.connectors import intake
from app.staging_store import Store

class OperationsTests(unittest.TestCase):
    setUp=old.StagingTests.setUp
    tearDown=old.StagingTests.tearDown
    upload=old.StagingTests.upload
    def test_operations_access_and_schema(self):
        url='/api/v1/operations/status'
        response=self.client.get(url)
        self.assertEqual(response.status_code,401)
        self.assertIn('camera=()',response.headers['permissions-policy'])
        self.assertEqual(self.client.get(url,headers=old.VIEW).status_code,403)
        self.assertEqual(self.client.get(url,headers=old.ADMIN).status_code,503)
        Store(self.url).migrate()
        data=self.client.get(url,headers=old.ADMIN).json()
        self.assertEqual(data['status'],'ready')
        self.assertEqual(len(data['connectors']),3)
        self.assertTrue(all(not x['live_enabled'] and x['freshness']=='unknown_unverified_cadence' for x in data['connectors']))
        self.assertIn('4xx',data['process']['http_status_groups'])
        self.assertNotIn('admin-test-token',str(data))
    def test_intake_checksum_and_idempotency(self):
        f=Path(self.temp.name)/'sample.json';f.write_bytes(old.TRADE)
        manifest={'source_id':'un-comtrade','source_date':'2025-12-31','sha256':hashlib.sha256(old.TRADE).hexdigest(),'authorized_use':True}
        store=Store(self.url)
        for change in ({'authorized_use':False},{'sha256':'0'*64},{'source_id':'https://not-a-source.example'},{'source_date':'2999-01-01'},{'url':'https://not-a-source.example'}):
            with self.assertRaises(ValueError): intake(store,{**manifest,**change},f)
        result=intake(store,manifest,f)
        self.assertEqual(result['status'],'staged')
        self.assertTrue(intake(store,manifest,f)['duplicate'])
        data=self.client.get('/api/v1/operations/status',headers=old.ADMIN).json()
        c=next(x for x in data['connectors'] if x['source_id']=='un-comtrade')
        self.assertEqual(c['batches'],1);self.assertIsNone(c['latest_reviewable_source_date'])
        self.assertTrue(c['latest_received'])
    def test_test_fixture_refused_in_local(self):
        with patch.dict(os.environ,APP_MODE='local'):
            result=self.upload().json()
            self.assertEqual(result['status'],'failed')
            self.assertFalse(result['promotion_eligible'])
    def test_index_migration_and_batch_list_single_query(self):
        store=Store(self.url);b=self.upload().json()
        with store.connection() as c:
            if store.sqlite:
                rows=c.execute("SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'pharma_%'").fetchall()
            else:
                rows=c.execute("SELECT indexname AS name FROM pg_indexes WHERE schemaname='public' AND indexname LIKE 'pharma_%' AND indexname <> 'pharma_schema_migrations_pkey'").fetchall()
            self.assertEqual(len(rows),9)
        with patch.object(store,'batch',side_effect=AssertionError('N+1 batch lookup')):
            self.assertEqual(store.list(50,0)[0]['id'],b['id'])
