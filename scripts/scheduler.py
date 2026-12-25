"""M2 定时起报：间隔运行（示例每6小时）；与 API 服务进程分离。"""
import os,time
from app.db import initialize
from app.services import run_forecast
initialize()
while True:
    try:
        result=run_forecast(int(os.environ['SCHEDULE_DATASET_ID']),int(os.environ['SCHEDULE_VERSION_ID']),actor='scheduled')
        print('SCHEDULE_RUN',result['id'],result['status'],flush=True)
    except Exception as ex:print('SCHEDULE_ERROR',repr(ex),flush=True)
    time.sleep(int(os.environ.get('SCHEDULE_INTERVAL_SECONDS','21600')))
