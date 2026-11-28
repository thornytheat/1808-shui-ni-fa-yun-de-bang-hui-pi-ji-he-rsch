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


def test_label_review_end_to_end_through_api_and_signed_receipt(monkeypatch,tmp_path):
    monkeypatch.setenv('DECISION_LOG',str(tmp_path/'decisions.db'))
    tare_client=TestClient(app)
    report=tare_client.get('/api/plan').json()['report']
    payload={'capacity':report['scenario']['capacity'],'unavailable':report['scenario']['unavailable'],
             'fingerprint':report['fingerprint'],'operator':'验收复核员',
             'key':'signed-before-review','expected_revision':0}
    issued=tare_client.post('/api/issue',json=payload)
    assert issued.status_code==201 and issued.json()['revision']==1

    from tareproof.workflow import Session
    session=Session()
    pos=next(r for r in session.replay.fit.booked if r.outcome==1.0)
    neg=next(r for r in session.replay.fit.booked if r.outcome==0.0)
    booked=session.clock.scored.isoformat()
    review={'retrain_budget':6,'capacity':tare_BASE_CAPACITY,'signed_revision':1,
            'corrections':[
                {'reference':pos.reference,'corrected_target':0.0,'received':booked},
                {'reference':neg.reference,'corrected_target':1.0,'received':booked},
                {'reference':session.replay.live[0].reference,'corrected_target':1.0,'received':booked}]}
    response=tare_client.post('/api/label-review',json=review)
    assert response.status_code==200
    body=response.json()
    assert body['reproducible'] and body['baseline_verified'] and body['blocked_reason'] is None
    assert body['signed_receipts_immutable']
    assert len(body['admitted_corrections'])==2
    assert body['quarantined_corrections'][0]['reason']=='OUTSIDE_TRAINING_WINDOW'
    assert 0 < body['retrains_used']<=6 and body['studies']
    assert set(body['confirmed']).isdisjoint(body['pending'])
    # 已签回执未被复核改动
    assert tare_client.get('/api/issued/1').json()['fingerprint']==issued.json()['fingerprint']

    # 晚到的纠错入账前不参与
    late=dict(review['corrections'][0])
    late['received']='2026-01-01T00:00:00+08:00'
    late_body=tare_client.post('/api/label-review',json={**review,'corrections':[late]}).json()
    assert late_body['quarantined_corrections'][0]['reason']=='NOT_YET_BOOKED'
    assert len(late_body['studies'])==0 and len(late_body['vehicles'])==0

    # 重训上限为 0：只做复现核验，不下换位结论
    zero=tare_client.post('/api/label-review',json={**review,'retrain_budget':0}).json()
    assert zero['reproducible'] and zero['retrains_used']==0 and len(zero['vehicles'])==0
    assert len(zero['unstudied_singletons'])==2


def test_label_review_rejects_bad_requests(monkeypatch,tmp_path):
    monkeypatch.setenv('DECISION_LOG',str(tmp_path/'decisions.db'))
    tare_client=TestClient(app)
    base={'retrain_budget':1,'corrections':[
        {'reference':'TAR-00001','corrected_target':0.0,'received':'2025-12-27T00:00:00+08:00'}]}
    assert tare_client.post('/api/label-review',json={**base,'retrain_budget':-1}).status_code==422
    bad=dict(base['corrections'][0]); bad['corrected_target']=2.0
    assert tare_client.post('/api/label-review',json={**base,'corrections':[bad]}).status_code==422
    missing=dict(base); missing['signed_revision']=99
    assert tare_client.post('/api/label-review',json=missing).status_code==404
