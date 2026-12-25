import os, tempfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app import db,services
from app.main import app
from app.engine import ROOT,load_params

@pytest.fixture()
def api(tmp_path,monkeypatch):
    monkeypatch.setattr(db,'DB_FILE',str(tmp_path/'test.db'))
    with TestClient(app) as client:
        yield client

def test_health_openapi_and_bootstrap(api):
    assert api.get('/health').json()['status']=='ok'
    assert '/api/forecasts' in api.get('/openapi.json').json()['paths']
    init=api.post('/api/bootstrap')
    assert init.status_code==200
    assert init.json()['imported']==4
    assert len(api.get('/api/datasets').json())==4
    assert api.post('/api/bootstrap').json()['imported']==0

def test_forecast_history_replay_and_audit(api):
    api.post('/api/bootstrap')
    response=api.post('/api/forecasts',json={'dataset_id':4,'version_id':1})
    assert response.status_code==200,response.text
    r=response.json();assert r['status']=='completed'
    assert r['metrics']['dc']>=0.85
    fid=r['id']
    detail=api.get(f'/api/forecasts/{fid}').json()
    assert len(detail['points'])==40
    assert detail['snapshot']['params']['K']>0
    assert len(api.get('/api/forecasts').json())==1
    matched=api.post(f'/api/forecasts/{fid}/replay').json()
    assert matched['matched'] is True and matched['compared_points']==40
    actions=[row['action'] for row in api.get('/api/audit').json()]
    assert 'FORECAST_STARTED' in actions and 'FORECAST_COMPLETED' in actions and 'FORECAST_REPLAYED' in actions

def test_scheme_version_creation_and_switch(api):
    api.post('/api/bootstrap')
    prm=load_params(ROOT/'phase1/results/calibrated_params.csv')
    prm['K']+=0.001
    v=api.post('/api/schemes',json={'name':'一期率定参数','params':prm})
    assert v.status_code==200
    assert v.json()['version']==2
    s=api.post('/api/schemes/1/select/2')
    assert s.status_code==200 and s.json()['active_version']==2
    assert api.get('/api/schemes').json()[0]['version']==2
    assert api.post('/api/schemes/1/select/999999').status_code==404
    assert api.post('/api/schemes',json={'name':'bad','params':{'K':1}}).status_code==422

def test_data_quality_and_reject_invalid(api):
    api.post('/api/bootstrap')
    path=ROOT/'phase1/events/event1.csv'
    content=path.read_text(encoding='utf-8-sig')
    lines=content.splitlines()
    # Force missing rain value in a row
    part=lines[2].split(',');part[1]='';lines[2]=','.join(part)
    invalid='\n'.join(lines)+'\n'
    r=api.post('/api/datasets/import',data={'name':'异常数据集','event':'event1'},files={'file':('bad.csv',invalid,'text/csv')})
    assert r.status_code==200
    did=r.json()['id']
    assert r.json()['flagged']>0
    assert api.get(f'/api/datasets/{did}').json()['quality']['flagged']>0
    refused=api.post('/api/forecasts',json={'dataset_id':did,'version_id':1})
    assert refused.status_code==422
    assert api.post('/api/forecasts',json={'dataset_id':999,'version_id':1}).status_code==404

def test_bootstrap_and_initial_parameters_not_modified(api):
    api.post('/api/bootstrap')
    dataset=api.get('/api/datasets/4').json()
    assert dataset['event']=='event4' and dataset['quality']['rows']==40
    assert dataset['quality']['flagged']==0
    assert api.get('/api/schemes/versions/1').json()['version']==1
