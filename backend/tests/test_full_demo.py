"""Visitor actions stay scoped to a disposable database even on a private host."""
import os
import unittest
from unittest.mock import patch
from uuid import uuid4

from app import demo_sessions
from app.demo_data import trade_example
from app.staging_adapters import parse
import test_staging_sprint04 as staging


class DemoTests(unittest.TestCase):
    setUp = staging.StagingTests.setUp
    tearDown = staging.StagingTests.tearDown

    def start(self):
        response = self.client.post('/api/v1/demo/sessions', json={})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['cache-control'], 'no-store')
        key = response.json()['session']
        self.addCleanup(demo_sessions.close, key)
        return {'Authorization': 'Bearer ' + key}

    @patch.dict(os.environ, APP_MODE='public_demo')
    def test_public_demo_ignores_private_credentials(self):
        with self.client:
            path = '/api/v1/executive/overview'
            self.assertEqual(self.client.get(path, headers=staging.ADMIN).status_code, 401)
            self.assertEqual(self.client.post('/api/v1/ingestion/batches', headers=staging.ADMIN).status_code, 401)
            os.environ.pop('DATABASE_URL', None)
            self.assertEqual(self.client.get('/ready').json(), {'status':'ready','mode':'public_demo'})
            visit = self.start()
            self.assertEqual(self.client.get(path, headers=visit).json()['role'], 'Demo')
            self.assertEqual(self.client.post('/api/v1/ingestion/batches', headers=visit).status_code, 403)

    def test_isolation_and_end(self):
        with self.client:
            first, second = self.start(), self.start()
            overview = '/api/v1/executive/overview'
            price = '/api/v1/guard/demo/observations'
            for visit in (first, second):
                data = self.client.get(overview, headers=visit).json()
                self.assertEqual(data['role'], 'Demo')
                self.assertEqual(data['guard']['count'], 65)
                self.assertEqual(data['scenarios']['count'], 48)
                self.assertEqual(data['trade']['count'], 20)
                self.assertEqual(data['trade']['non_world_count'], 10)
                self.assertEqual(data['catalogue']['latest']['counts']['rows'], 10)
                self.assertEqual(data['catalogue']['latest']['counts']['missing_effective_date'], 2)
                self.assertEqual(data['reconciliation']['latest']['groups']['match_status']['unmatched'], 2)
                self.assertGreater(data['guard']['groups']['review_status']['resolved'], 0)
                summary = self.client.get('/api/v1/watch/demo/summary',headers=visit).json()
                self.assertEqual(sum(summary['high_by_region'].values()), summary['bands']['high'])
                self.assertEqual(data['catalogue']['active_snapshots'], 1)
                self.assertEqual(data['reconciliation']['active_runs'], 1)
            case = self.client.get(price+'?outcome=review_candidate', headers=first).json()['items'][0]
            path = price + '/' + case['id']
            decision = dict(status='assigned', expected_status='needs_verification',
                            note='Demo review only', acknowledge=True)
            self.assertEqual(self.client.post(path+'/review', headers=first, json=decision).status_code, 200)
            self.assertEqual(self.client.get(path, headers=first).json()['review_status'], 'assigned')
            self.assertEqual(self.client.get(path, headers=second).json()['review_status'], 'needs_verification')
            self.assertEqual(self.client.get(path, headers=staging.ADMIN).status_code, 404)
            self.assertEqual(self.client.get(overview, headers=staging.ADMIN).json()['guard']['count'], 0)
            self.assertEqual(self.client.get(overview).status_code, 401)
            self.assertEqual(self.client.post('/api/v1/ingestion/batches', headers=first).status_code, 403)
            self.assertEqual(self.client.post('/api/v1/demo/sample', headers=staging.ADMIN).status_code, 403)
            self.assertNotIn('process', self.client.get('/api/v1/operations/status', headers=first).json())
            reports = '/api/v1/executive/reports'
            doc = self.client.post(reports, headers=first, json=dict(request_id=str(uuid4()),kind='overview')).json()
            self.assertEqual(doc['data_class'], 'synthetic')
            self.assertIn('DEMO ONLY', doc['payload']['limitations'][0])
            self.assertEqual(self.client.get(reports+'/'+doc['id'], headers=second).status_code, 404)
            self.assertEqual(self.client.post('/api/v1/demo/end', headers=first).status_code, 200)
            self.assertEqual(self.client.get(overview, headers=first).status_code, 401)
            self.assertEqual(self.client.get(overview, headers=second).status_code, 200)

    def test_storage_is_bounded(self):
        with self.client:
            visit = self.start()
            size = demo_sessions.sessions[visit['Authorization'][7:]].path.stat().st_size
            with patch('app.staging_store.DEMO_STORAGE_BYTES', size):
                result = self.client.post('/api/v1/executive/reports', headers=visit,
                                          json=dict(request_id=str(uuid4()),kind='guard'))
                self.assertEqual(result.status_code, 409)
                self.assertIn('storage full', result.json()['detail'])
            self.assertEqual(self.client.get('/api/v1/executive/reports',headers=visit).json()['count'], 0)

    def test_session_limits_and_expiry(self):
        with self.client, patch.object(demo_sessions, 'MAX_SESSIONS', 1):
            visit = self.start()
            key = visit['Authorization'][7:]
            demo = demo_sessions.sessions[key]
            self.assertEqual(self.client.post('/api/v1/demo/sessions',json={}).status_code, 429)
            demo.started -= demo_sessions.LIFETIME
            self.assertEqual(self.client.get('/api/v1/executive/overview',headers=visit).status_code, 401)
            self.assertFalse(demo.path.exists())
            self.start()
        with self.assertRaises(ValueError):
            parse('un-comtrade','practice.json',trade_example([2022]))
