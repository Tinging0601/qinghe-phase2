"""差分进化率定脚本。注意：目标函数只使用 event1-event3。"""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import differential_evolution
from xaj_model import PARAM_NAMES, simulate, dc_coefficient

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "events"
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)
WEIGHTS = np.array([0.22, 0.18, 0.15, 0.17, 0.13, 0.15])
RAIN_COLS = ["P_青岭(mm)", "P_石林(mm)", "P_溪口(mm)", "P_龙潭(mm)", "P_白沙(mm)", "P_梅溪(mm)"]
INDEX = pd.read_csv(ROOT / "events_index.csv")
BOUNDS = [
    (0.7,1.1),(10,25),(50,90),(10,40),(0.1,0.2),(0.1,0.5),(0,0.05),
    (15,40),(0.5,2.0),(0.1,0.4),(0.05,0.25),(0.4,0.8),(0.5,0.9),
    (0.9,0.99),(6,18),(0,0.4)
]

def state(i):
    r = INDEX.iloc[i-1]
    return {"WU":float(r["初始WU(mm)"]), "WL":float(r["初始WL(mm)"]),
            "WD":float(r["初始WD(mm)"]), "S":float(r["初始S(mm)"]),
            "QS":float(r["初始QS(m³/s)"]), "QI":float(r["初始QI(m³/s)"]),
            "QG":float(r["初始QG(m³/s)"])}

def load_events():
    result = {}
    for i in (1,2,3):
        d = pd.read_csv(DATA / f"event{i}.csv")
        d["P_weighted"] = d[RAIN_COLS].to_numpy() @ WEIGHTS
        result[i] = d
    return result

def objective(x, data):
    prm = dict(zip(PARAM_NAMES, x))
    # Muskingum 非负系数约束：C0 >= 0 等价于 KE*X <= Δt/2 = 3h
    if prm["KE"] * prm["X"] > 3.0:
        return 10.0 + (prm["KE"] * prm["X"] - 3.0) ** 2
    losses = []
    for i, d in data.items():
        out = simulate(d["P_weighted"], d["蒸发皿EM(mm)"], prm, state(i))
        dc = dc_coefficient(d["实测流量Q(m3/s)"], out["Q"])
        losses.append(1.0 - dc)
    return float(np.mean(losses))

def main():
    data = load_events()
    result = differential_evolution(
        objective, BOUNDS, args=(data,), seed=2026,
        popsize=8, maxiter=150, tol=1e-7, polish=True,
        updating="immediate", workers=1
    )
    prm = dict(zip(PARAM_NAMES, result.x))
    pd.DataFrame([{"参数":k, "参数值":prm[k]} for k in PARAM_NAMES]).to_csv(
        RESULTS / "calibrated_params.csv", index=False, encoding="utf-8-sig"
    )
    print("Optimization objective:", result.fun)
    print("Calibrated parameters saved. Now run: python run_project.py")
    print("Important: event4 was not used in the objective.")

if __name__ == "__main__":
    main()
