from pathlib import Path
import sys
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'phase1'))
from xaj_model import PARAM_NAMES, load_params, simulate, dc_coefficient, rmse  # noqa
WEIGHTS=np.array([.22,.18,.15,.17,.13,.15])
RAIN_COLS=['P_青岭(mm)','P_石林(mm)','P_溪口(mm)','P_龙潭(mm)','P_白沙(mm)','P_梅溪(mm)']
INDEX=pd.read_csv(ROOT/'phase1/events_index.csv').set_index('场次编号')

def default_state(event):
    if event not in INDEX.index: raise ValueError(f'未知事件 {event}')
    r=INDEX.loc[event]
    return {k:float(r[v]) for k,v in [('WU','初始WU(mm)'),('WL','初始WL(mm)'),('WD','初始WD(mm)'),('S','初始S(mm)'),('QS','初始QS(m³/s)'),('QI','初始QI(m³/s)'),('QG','初始QG(m³/s)')]}

def compute(event, records, parameters, state_override=None):
    df=pd.DataFrame(records)
    if len(df)<2: raise ValueError('至少需要两个时段')
    p=df[RAIN_COLS].to_numpy(dtype=float)@WEIGHTS
    em=df['蒸发皿EM(mm)'].to_numpy(dtype=float)
    state=state_override or default_state(event)
    result=simulate(p,em,parameters,state)
    obs=pd.to_numeric(df['实测流量Q(m3/s)'],errors='coerce').to_numpy(dtype=float)
    has_obs=bool(np.isfinite(obs).all() and np.var(obs)>0)
    metrics={'dc':float(dc_coefficient(obs,result['Q'])),'rmse':float(rmse(obs,result['Q']))} if has_obs else {'dc':None,'rmse':None}
    metrics.update({'observed_peak':float(max(obs)) if has_obs else None,'simulated_peak':float(max(result['Q'])),'peak_step':int(np.argmax(result['Q'])+1)})
    points=[{'time':str(df.iloc[j]['时间']),'p_mm':float(p[j]),'q_observed':float(obs[j]) if np.isfinite(obs[j]) else None,'q_simulated':float(result['Q'][j]),'runoff_mm':float(result['R'][j])} for j in range(len(df))]
    return metrics,points
