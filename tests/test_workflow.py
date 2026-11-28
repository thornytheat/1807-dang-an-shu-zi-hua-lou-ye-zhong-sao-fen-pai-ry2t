import csv
from io import StringIO
from fastapi.testclient import TestClient
from scanproof.api import app
from scanproof.profile import rescan_BASE_CAPACITY


def test_api_runs_full_business_document(monkeypatch,tmp_path):
    monkeypatch.setenv('DECISION_LOG',str(tmp_path/'decisions.db'))
    rescan_client=TestClient(app)
    assert rescan_client.get('/health').json()['status']=='ok'
    before=rescan_client.get('/api/plan').json()['report']
    assert before['summary']['used']>0
    assert before['evidence']['validation']['count']>25
    rescan_response=rescan_client.post('/api/preview',json={'capacity':0})
    assert rescan_response.status_code==200
    after=rescan_response.json()['report']
    assert after['summary']['used']==0
    assert rescan_response.json()['comparison']['changed']
    rescan_first=before['queue'][0]['reference']
    assert rescan_client.get('/api/records/'+rescan_first).json()['reference']==rescan_first
    assert rescan_client.get('/api/records/not-found').status_code==404
    rescan_rejected=rescan_client.get('/api/rejections').json()['rows']
    assert len(rescan_rejected)==before['evidence']['source']['rejected']
    rescan_csv_result=rescan_client.get('/api/export?capacity=0')
    rows=list(csv.DictReader(StringIO(rescan_csv_result.content.decode('utf-8-sig'))))
    assert len(rows)==after['summary']['total'] and sum(int(row['units']) for row in rows)==0
    payload={'capacity':0,'unavailable':[],'fingerprint':after['fingerprint'],'operator':'验收复核员',
             'key':'check-end-to-end','expected_revision':0}
    rescan_issue=rescan_client.post('/api/issue',json=payload)
    assert rescan_issue.status_code==201 and rescan_issue.json()['revision']==1
    assert rescan_client.post('/api/issue',json=payload).status_code==200
    assert rescan_client.post('/api/issue',json={**payload,'capacity':rescan_BASE_CAPACITY}).status_code==409
    assert rescan_client.get('/api/issued/1').json()==rescan_issue.json()


def test_diagnostics_and_records_cite_same_training_window(monkeypatch,tmp_path):
    monkeypatch.setenv('DECISION_LOG',str(tmp_path/'decisions.db'))
    rescan_client=TestClient(app)
    reference=rescan_client.get('/api/plan').json()['report']['queue'][0]['reference']
    rescan_detail=rescan_client.get('/api/records/'+reference).json()
    assert {row['field'] for row in rescan_detail['measurement_bounds']}=={row['field'] for row in rescan_detail['signals']}
    rescan_horizon=rescan_client.get('/api/diagnostics').json()
    assert sum(row['observed'] for row in rescan_horizon['residuals']['bands'])>25
    assert len(rescan_horizon['area_impact'])==3
    assert rescan_horizon['capacity_sensitivity'][0]['capacity']==0
    assert rescan_horizon['timeline']['queued']==rescan_horizon['outlier_reasons']['items']
