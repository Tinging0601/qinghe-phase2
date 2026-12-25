"""单因素局部敏感性分析：参数分别扰动±10%，只评价event1-event3。"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from xaj_model import PARAM_NAMES, load_params, simulate, dc_coefficient, rmse

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
WEIGHTS = np.array([0.22,0.18,0.15,0.17,0.13,0.15])
RAIN_COLS = ["P_青岭(mm)","P_石林(mm)","P_溪口(mm)","P_龙潭(mm)","P_白沙(mm)","P_梅溪(mm)"]
BOUNDS = [
    (0.7,1.1),(10,25),(50,90),(10,40),(0.1,0.2),(0.1,0.5),(0,0.05),
    (15,40),(0.5,2.0),(0.1,0.4),(0.05,0.25),(0.4,0.8),(0.5,0.9),
    (0.9,0.99),(6,18),(0,0.4)
]
def main():
    prm = load_params(RESULTS / "calibrated_params.csv")
    idx = pd.read_csv(ROOT / "events_index.csv")
    events = {}
    states = {}
    for i in (1,2,3):
        d = pd.read_csv(ROOT / "events" / f"event{i}.csv")
        d["P_weighted"] = d[RAIN_COLS].to_numpy() @ WEIGHTS
        events[i] = d
        r = idx.iloc[i-1]
        states[i] = {"WU":float(r["初始WU(mm)"]), "WL":float(r["初始WL(mm)"]),
                     "WD":float(r["初始WD(mm)"]), "S":float(r["初始S(mm)"]),
                     "QS":float(r["初始QS(m³/s)"]), "QI":float(r["初始QI(m³/s)"]),
                     "QG":float(r["初始QG(m³/s)"])}
    def score(p):
        dc, nr = [], []
        for i,d in events.items():
            out = simulate(d["P_weighted"], d["蒸发皿EM(mm)"], p, states[i])
            obs = d["实测流量Q(m3/s)"].to_numpy()
            dc.append(dc_coefficient(obs,out["Q"]))
            nr.append(rmse(obs,out["Q"])/np.std(obs))
        return float(np.mean(dc)), float(np.mean(nr))
    base_dc, base_nr = score(prm)
    rows=[]
    for j,name in enumerate(PARAM_NAMES):
        lo,hi=BOUNDS[j]; value=prm[name]; delta=.10*value
        dcs=[]; nrs=[]
        for sign in (-1,1):
            p=prm.copy(); p[name]=min(max(value+sign*delta,lo),hi)
            dc,nr=score(p); dcs.append(dc); nrs.append(nr)
        rows.append({"参数":name,"率定值":value,"DC(-10%)":dcs[0],"DC(+10%)":dcs[1],
                     "平均归一化RMSE增量":np.mean(nrs)-base_nr,
                     "最大归一化RMSE增量":max(nrs)-base_nr,
                     "平均DC下降":base_dc-np.mean(dcs)})
    df=pd.DataFrame(rows).sort_values("最大归一化RMSE增量",ascending=False)
    df.to_csv(RESULTS/"sensitivity.csv",index=False,encoding="utf-8-sig")
    top=df.head(10).sort_values("最大归一化RMSE增量")
    plt.rcParams["font.family"]=["Noto Sans","Noto Sans CJK JP"]
    fig,ax=plt.subplots(figsize=(9,5.5),constrained_layout=True)
    ax.barh(top["参数"],top["最大归一化RMSE增量"]*100)
    ax.set_xlabel("Maximum increase in mean normalized RMSE (%)")
    ax.set_ylabel("Parameter")
    ax.set_title("One-at-a-time sensitivity: +/-10% parameter perturbation")
    ax.grid(axis="x",alpha=.3)
    fig.savefig(RESULTS/"sensitivity_analysis.png",dpi=180)
    print(df.to_string(index=False))
if __name__=="__main__":
    main()
