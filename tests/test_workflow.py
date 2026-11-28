import csv
from io import StringIO
from fastapi.testclient import TestClient
from tareproof.api import app
from tareproof.profile import tare_BASE_CAPACITY


def test_api_runs_full_business_document(monkeypatch,tmp_path):
    monkeypatch.setenv('DECISION_LOG',str(tmp_path/'decisions.db'))
    tare_client=TestClient(app)
    assert tare_client.get('/health').json()['status']=='ok'
    before=tare_client.get('/api/plan').json()['report']
    assert before['summary']['used']>0
    assert before['evidence']['validation']['count']>25
    tare_response=tare_client.post('/api/preview',json={'capacity':0})
    assert tare_response.status_code==200
    after=tare_response.json()['report']
    assert after['summary']['used']==0
    assert tare_response.json()['comparison']['changed']
    tare_first=before['queue'][0]['reference']
    assert tare_client.get('/api/records/'+tare_first).json()['reference']==tare_first
    assert tare_client.get('/api/records/not-found').status_code==404
    tare_rejected=tare_client.get('/api/rejections').json()['rows']
    assert len(tare_rejected)==before['evidence']['source']['rejected']
    tare_csv_result=tare_client.get('/api/export?capacity=0')
    rows=list(csv.DictReader(StringIO(tare_csv_result.content.decode('utf-8-sig'))))
    assert len(rows)==after['summary']['total'] and sum(int(row['units']) for row in rows)==0
    payload={'capacity':0,'unavailable':[],'fingerprint':after['fingerprint'],'operator':'验收复核员',
             'key':'check-end-to-end','expected_revision':0}
    tare_issue=tare_client.post('/api/issue',json=payload)
    assert tare_issue.status_code==201 and tare_issue.json()['revision']==1
    assert tare_client.post('/api/issue',json=payload).status_code==200
    assert tare_client.post('/api/issue',json={**payload,'capacity':tare_BASE_CAPACITY}).status_code==409
    assert tare_client.get('/api/issued/1').json()==tare_issue.json()


def test_diagnostics_and_records_cite_same_training_window(monkeypatch,tmp_path):
    monkeypatch.setenv('DECISION_LOG',str(tmp_path/'decisions.db'))
    tare_client=TestClient(app)
    reference=tare_client.get('/api/plan').json()['report']['queue'][0]['reference']
    tare_detail=tare_client.get('/api/records/'+reference).json()
    assert {row['field'] for row in tare_detail['measurement_bounds']}=={row['field'] for row in tare_detail['signals']}
    tare_horizon=tare_client.get('/api/diagnostics').json()
    assert sum(row['observed'] for row in tare_horizon['residuals']['bands'])>25
    assert len(tare_horizon['area_impact'])==3
    assert tare_horizon['capacity_sensitivity'][0]['capacity']==0
    assert tare_horizon['timeline']['queued']==tare_horizon['outlier_reasons']['items']
