from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_requirements_endpoint_returns_traceable_government_requirements():
    response = client.get('/api/v1/requirements')
    assert response.status_code == 200
    payload = response.json()
    assert payload['count'] >= 5
    item = next(x for x in payload['items'] if x['id'] == 'UZ-REG-3735-PACK-002')
    assert item['source_url'].startswith('https://www.lex.uz/')
    assert item['acceptance_criteria']


def test_requirements_can_be_filtered_by_module():
    response = client.get('/api/v1/requirements?module=PharmaGuard')
    assert response.status_code == 200
    assert all(x['module'] == 'PharmaGuard' for x in response.json()['items'])
