from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI,HTTPException,UploadFile,File,Form
from fastapi.responses import HTMLResponse
from pydantic import BaseModel,Field
from .db import initialize
from . import services as svc
@asynccontextmanager
async def lifespan(app):
    initialize();yield
app=FastAPI(title='青河流域洪水预报系统',version='2.0.0',description='二期 UC1-UC5：数据入库质控、洪水预报、结果、方案版本、审计回放',lifespan=lifespan)
class SchemeCreate(BaseModel):
    name:str=Field(min_length=1,max_length=100)
    params:dict[str,float]
class ForecastCreate(BaseModel):
    dataset_id:int
    version_id:int
    actor:str='manual'
class ScheduleRequest(BaseModel):
    dataset_id:int
    version_id:int

def invoke(fn,*a,**kw):
    try:return fn(*a,**kw)
    except KeyError as ex:raise HTTPException(404,str(ex))
    except ValueError as ex:raise HTTPException(422,str(ex))
    except Exception as ex:
        if 'UNIQUE constraint failed' in str(ex):raise HTTPException(409,'名称已存在')
        raise
@app.get('/health')
def health():return {'status':'ok','version':'2.0.0'}
@app.post('/api/bootstrap',tags=['M1 数据'])
def bootstrap():return invoke(svc.bootstrap_demo)
@app.post('/api/datasets/import',tags=['M1 数据'])
async def import_file(name:str=Form(...),event:str=Form(...),file:UploadFile=File(...)):
    raw=await file.read()
    if len(raw)>2_000_000:raise HTTPException(413,'文件超过2MB上限')
    try:content=raw.decode('utf-8-sig')
    except UnicodeDecodeError:raise HTTPException(422,'请使用 UTF-8 编码的CSV')
    return invoke(svc.import_dataset,name,event,content)
@app.get('/api/datasets',tags=['M1 数据'])
def datasets():
    from .db import connection
    with connection() as db: return [dict(r) for r in db.execute('SELECT * FROM datasets ORDER BY id DESC').fetchall()]
@app.get('/api/datasets/{did}',tags=['M1 数据'])
def dataset(did:int):return invoke(svc.get_dataset,did)
@app.post('/api/schemes',tags=['M4 方案'])
def create_scheme(payload:SchemeCreate):return invoke(svc.create_scheme,payload.name,payload.params)
@app.get('/api/schemes',tags=['M4 方案'])
def schemes():return svc.list_schemes()
@app.get('/api/schemes/versions/{vid}',tags=['M4 方案'])
def version(vid:int):return invoke(svc.get_version,vid)
@app.post('/api/schemes/{sid}/select/{vid}',tags=['M4 方案'])
def select(sid:int,vid:int):return invoke(svc.select_version,sid,vid)
@app.post('/api/forecasts',tags=['M2 预报'])
def forecast(request:ForecastCreate):return invoke(svc.run_forecast,request.dataset_id,request.version_id,request.actor)
@app.get('/api/forecasts',tags=['M3 结果'])
def forecasts():return svc.list_forecasts()
@app.get('/api/forecasts/{fid}',tags=['M3 结果'])
def get_forecast(fid:str):return invoke(svc.get_forecast,fid)
@app.post('/api/forecasts/{fid}/replay',tags=['M5 留痕'])
def replay(fid:str):return invoke(svc.replay,fid)
@app.get('/api/audit',tags=['M5 留痕'])
def audit():return svc.list_audit()
@app.get('/',response_class=HTMLResponse,include_in_schema=False)
def index():return (Path(__file__).parent/'static.html').read_text(encoding='utf-8')
