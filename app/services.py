from datetime import datetime,timezone
from pathlib import Path
import csv,io,json,uuid,math
from .db import connection
from .engine import ROOT,RAIN_COLS,PARAM_NAMES,compute,load_params

def now(): return datetime.now(timezone.utc).isoformat()
def js(x): return json.dumps(x,ensure_ascii=False,allow_nan=False)
def audit(db,action,resource,details): db.execute('INSERT INTO audit(at,action,resource,details) VALUES (?,?,?,?)',(now(),action,resource,js(details)))
def jsonrow(row): return dict(row) if row else None

def validate_rows(raw):
    if not raw: raise ValueError('文件为空')
    necessary=['时间',*RAIN_COLS,'蒸发皿EM(mm)','实测流量Q(m3/s)']
    if set(necessary)-set(raw[0]): raise ValueError('缺少列：'+','.join(set(necessary)-set(raw[0])))
    out=[]; previous=None
    from datetime import datetime
    for i,row in enumerate(raw):
        flags=[]; parsed={'时间':row.get('时间','').strip()}
        try:
            t=datetime.strptime(parsed['时间'],'%Y-%m-%d %H:%M')
            if previous is not None:
                if t<=previous: flags.append('TIME_ORDER')
                if (t-previous).total_seconds()!=21600: flags.append('TIME_GAP')
            previous=t
        except Exception: flags.append('INVALID_TIME')
        for k in necessary[1:]:
            rawval=row.get(k,'')
            try:
                x=float(rawval)
                if not math.isfinite(x): raise ValueError()
                parsed[k]=x
                if x<0: flags.append('NEGATIVE:'+k)
            except Exception:
                parsed[k]=None; flags.append('MISSING_OR_INVALID:'+k)
        out.append({'seq':i+1,'data':parsed,'flags':flags})
    return out

def import_dataset(name,event,csv_text):
    if event not in ['event1','event2','event3','event4']: raise ValueError('事件仅支持 event1-event4')
    records=validate_rows(list(csv.DictReader(io.StringIO(csv_text.lstrip('\ufeff')))))
    with connection() as db:
        cur=db.execute('INSERT INTO datasets(name,event,created_at) VALUES (?,?,?)',(name,event,now()))
        did=cur.lastrowid
        db.executemany('INSERT INTO observations(dataset_id,seq,time,payload,flags) VALUES (?,?,?,?,?)',[(did,r['seq'],r['data']['时间'],js(r['data']),js(r['flags'])) for r in records])
        audit(db,'DATASET_IMPORTED',str(did),{'name':name,'event':event,'rows':len(records)})
    return {'id':did,'name':name,'event':event,'rows':len(records),'flagged':sum(bool(r['flags']) for r in records)}

def get_dataset(did):
    with connection() as db:
        d=db.execute('SELECT * FROM datasets WHERE id=?',(did,)).fetchone()
        if not d: raise KeyError('数据集不存在')
        rows=db.execute('SELECT seq,payload,flags FROM observations WHERE dataset_id=? ORDER BY seq',(did,)).fetchall()
    records=[{'seq':r['seq'],'data':json.loads(r['payload']),'flags':json.loads(r['flags'])} for r in rows]
    return {'id':d['id'],'name':d['name'],'event':d['event'],'created_at':d['created_at'],'records':records,'quality':{'rows':len(records),'flagged':sum(bool(r['flags']) for r in records)}}

def create_scheme(name,params):
    if set(params)!=set(PARAM_NAMES): raise ValueError('必须提供完整16个参数')
    params={k:float(v) for k,v in params.items()}
    if any(not math.isfinite(v) for v in params.values()):raise ValueError('参数必须是有限数')
    if not (0<=params['IM']<1 and params['KE']>0 and 0<=params['X']<=0.5 and params['KE']*params['X']<=3 and all(params[k]>0 for k in ('WUM','WLM','WDM','SM'))): raise ValueError('参数不满足模型物理约束或马斯京根稳定性要求')
    with connection() as db:
        sch=db.execute('SELECT * FROM schemes WHERE name=?',(name,)).fetchone()
        if sch:
            sid=sch['id']; last=db.execute('SELECT MAX(version) FROM scheme_versions WHERE scheme_id=?',(sid,)).fetchone()[0] or 0
        else:
            sid=db.execute('INSERT INTO schemes(name) VALUES (?)',(name,)).lastrowid;last=0
        version=last+1
        vid=db.execute('INSERT INTO scheme_versions(scheme_id,version,params,created_at) VALUES (?,?,?,?)',(sid,version,js(params),now())).lastrowid
        if not sch: db.execute('UPDATE schemes SET active_version=? WHERE id=?',(vid,sid))
        audit(db,'SCHEME_VERSION_CREATED',str(sid),{'name':name,'version':version,'version_id':vid})
    return {'scheme_id':sid,'version':version,'version_id':vid,'name':name}

def select_version(sid,vid):
    with connection() as db:
        v=db.execute('SELECT id FROM scheme_versions WHERE scheme_id=? AND id=?',(sid,vid)).fetchone()
        if not v: raise KeyError('方案版本不存在')
        db.execute('UPDATE schemes SET active_version=? WHERE id=?',(vid,sid))
        audit(db,'SCHEME_SELECTED',str(sid),{'version_id':vid})
    return {'scheme_id':sid,'active_version':vid}

def list_schemes():
    with connection() as db:
        rows=db.execute('SELECT s.id,s.name,s.active_version,v.version FROM schemes s LEFT JOIN scheme_versions v ON s.active_version=v.id ORDER BY s.id').fetchall()
    return [dict(r) for r in rows]

def get_version(vid):
    with connection() as db:
        v=db.execute('SELECT * FROM scheme_versions WHERE id=?',(vid,)).fetchone()
    if not v:raise KeyError('方案版本不存在')
    return {'id':v['id'],'scheme_id':v['scheme_id'],'version':v['version'],'params':json.loads(v['params'])}

def run_forecast(did,vid,actor='manual'):
    dataset=get_dataset(did)
    version=get_version(vid)
    if dataset['quality']['flagged']>0:raise ValueError('数据质量未通过：存在缺测、异常或时间间隔错误；请先修正后重新导入')
    rows=[r['data'] for r in dataset['records']]
    snapshot={'event':dataset['event'],'rows':rows,'params':version['params'],'version_id':vid,'dataset_id':did,'actor':actor,'engine':'phase1.xaj_model'}
    fid=str(uuid.uuid4())
    with connection() as db:
        db.execute('INSERT INTO forecasts(id,dataset_id,version_id,status,created_at,snapshot) VALUES (?,?,?,?,?,?)',(fid,did,vid,'running',now(),js(snapshot)))
        audit(db,'FORECAST_STARTED',fid,{'dataset_id':did,'version_id':vid,'actor':actor})
    try:
        metrics,points=compute(snapshot['event'],snapshot['rows'],snapshot['params'])
        with connection() as db:
            db.execute('UPDATE forecasts SET status=?,finished_at=?,metrics=?,points=? WHERE id=?',('completed',now(),js(metrics),js(points),fid))
            audit(db,'FORECAST_COMPLETED',fid,{'metrics':metrics})
    except Exception as ex:
        with connection() as db:
            db.execute('UPDATE forecasts SET status=?,finished_at=?,error=? WHERE id=?',('failed',now(),str(ex),fid))
            audit(db,'FORECAST_FAILED',fid,{'error':str(ex)})
        raise
    return get_forecast(fid,include_points=False)

def get_forecast(fid,include_points=True):
    with connection() as db:
        r=db.execute('SELECT * FROM forecasts WHERE id=?',(fid,)).fetchone()
    if not r:raise KeyError('预报不存在')
    d=dict(r)
    for k in ['metrics','snapshot']:
        if d[k] is not None:d[k]=json.loads(d[k])
    if include_points:d['points']=json.loads(d['points']) if d['points'] else []
    else:d.pop('points',None)
    return d

def replay(fid):
    old=get_forecast(fid)
    snap=old['snapshot']
    metrics,points=compute(snap['event'],snap['rows'],snap['params'])
    tolerance=1e-8
    ok=old['status']=='completed' and len(old['points'])==len(points) and all(abs(a['q_simulated']-b['q_simulated'])<=tolerance for a,b in zip(old['points'],points))
    with connection() as db: audit(db,'FORECAST_REPLAYED',fid,{'matched':ok})
    return {'forecast_id':fid,'matched':ok,'compared_points':len(points),'metrics':metrics}

def list_forecasts():
    with connection() as db:
        rows=db.execute('SELECT id,dataset_id,version_id,status,created_at,finished_at,metrics FROM forecasts ORDER BY created_at DESC LIMIT 200').fetchall()
    return [dict(r)|{'metrics':json.loads(r['metrics']) if r['metrics'] else None} for r in rows]

def list_audit():
    with connection() as db: rows=db.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 300').fetchall()
    return [dict(r)|{'details':json.loads(r['details'])} for r in rows]

def bootstrap_demo():
    with connection() as db: exists=db.execute('SELECT COUNT(*) FROM datasets').fetchone()[0]
    if exists:return {'imported':0}
    for i in range(1,5):
        text=(ROOT/'phase1/events'/f'event{i}.csv').read_text(encoding='utf-8-sig')
        import_dataset(f'一期教学数据-event{i}',f'event{i}',text)
    params=load_params(ROOT/'phase1/results/calibrated_params.csv')
    create_scheme('一期率定参数',params)
    return {'imported':4,'scheme':'一期率定参数'}
