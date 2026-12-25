"""使用已率定参数运行青河流域四场洪水模拟。"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from xaj_model import load_params, simulate, dc_coefficient, rmse

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "events"
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)

WEIGHTS = np.array([0.22, 0.18, 0.15, 0.17, 0.13, 0.15])
RAIN_COLS = ["P_青岭(mm)", "P_石林(mm)", "P_溪口(mm)", "P_龙潭(mm)", "P_白沙(mm)", "P_梅溪(mm)"]
PARAM_FILE = RESULTS / "calibrated_params.csv"
INDEX = pd.read_csv(ROOT / "events_index.csv")

def initial_state(i):
    row = INDEX.iloc[i - 1]
    return {
        "WU": float(row["初始WU(mm)"]), "WL": float(row["初始WL(mm)"]),
        "WD": float(row["初始WD(mm)"]), "S": float(row["初始S(mm)"]),
        "QS": float(row["初始QS(m³/s)"]), "QI": float(row["初始QI(m³/s)"]),
        "QG": float(row["初始QG(m³/s)"])
    }

def main():
    prm = load_params(PARAM_FILE)
    summary, balances = [], []
    fig, axes = plt.subplots(2, 2, figsize=(13, 8), constrained_layout=True)
    axes = axes.ravel()
    for i in range(1, 5):
        df = pd.read_csv(DATA / f"event{i}.csv")
        df["P_weighted(mm)"] = df[RAIN_COLS].to_numpy() @ WEIGHTS
        out = simulate(df["P_weighted(mm)"], df["蒸发皿EM(mm)"], prm, initial_state(i))
        obs = df["实测流量Q(m3/s)"].to_numpy()
        sim = out["Q"]
        dc = dc_coefficient(obs, sim)
        error = rmse(obs, sim)
        summary.append({
            "场次": f"event{i}", "用途": "率定" if i <= 3 else "独立检验",
            "DC": dc, "RMSE(m3/s)": error, "实测洪峰(m3/s)": obs.max(),
            "模拟洪峰(m3/s)": sim.max(),
            "实测峰现时段": int(np.argmax(obs) + 1),
            "模拟峰现时段": int(np.argmax(sim) + 1)
        })
        # 全流域水量平衡：P - ET - R - ΔS = 0
        row = INDEX.iloc[i - 1]
        w0 = (min(float(row["初始WU(mm)"]), prm["WUM"])
              + min(float(row["初始WL(mm)"]), prm["WLM"])
              + min(float(row["初始WD(mm)"]), prm["WDM"]))
        delta_storage = (1 - prm["IM"]) * (out["W"][-1] - w0)
        p_total = float(df["P_weighted(mm)"].sum())
        et_total = float(out["E"].sum())
        runoff_total = float(out["R"].sum())
        balance_error = p_total - et_total - runoff_total - delta_storage
        balances.append({
            "场次": f"event{i}", "降雨(mm)": p_total, "蒸散发(mm)": et_total,
            "产流(mm)": runoff_total, "蓄水变化(mm)": delta_storage,
            "水量平衡误差(mm)": balance_error
        })
        # Save full time-step results
        pd.DataFrame({
            "时间": df["时间"], "面雨量P_weighted(mm)": df["P_weighted(mm)"],
            "蒸发皿EM(mm)": df["蒸发皿EM(mm)"], "实测流量Q(m3/s)": obs,
            "模拟流量Q(m3/s)": sim, "产流R(mm)": out["R"],
            "蒸散发E(mm)": out["E"], "土壤蓄水W(mm)": out["W"]
        }).to_csv(RESULTS / f"event{i}_simulation.csv", index=False, encoding="utf-8-sig")
        ax = axes[i - 1]
        ax.plot(np.arange(1, len(obs) + 1), obs, label="Observed")
        ax.plot(np.arange(1, len(sim) + 1), sim, label="Simulated")
        ax.set_title(f"event{i} | DC={dc:.4f}, RMSE={error:.2f}")
        ax.set_xlabel("6-hour time step")
        ax.set_ylabel("Discharge (m3/s)")
        ax.grid(True, alpha=0.3)
        ax.legend()
    pd.DataFrame(summary).to_csv(RESULTS / "metrics.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(balances).to_csv(RESULTS / "water_balance.csv", index=False, encoding="utf-8-sig")
    fig.suptitle("Qinghe Basin XAJ Flood Simulation: Observed vs Simulated")
    fig.savefig(RESULTS / "hydrographs_all_events.png", dpi=180)
    print(pd.DataFrame(summary).to_string(index=False))
    print("\nWater balance:")
    print(pd.DataFrame(balances).to_string(index=False))
    print(f"\nResults saved to: {RESULTS}")

if __name__ == "__main__":
    main()
