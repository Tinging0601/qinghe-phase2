# 青河流域洪水预报系统

## 1. 项目内容
- 新安江模型：三层蒸散发、蓄满产流、自由水分水源、三水源线性水库汇流、马斯京根河道演算。
- 数据处理：六个雨量站按泰森权重计算流域面雨量。
- 参数率定：差分进化算法，目标函数为 event1-event3 的平均 (1-DC)。
- 独立检验：event4 只用于率定后的检验，不进入优化目标。
- 结果输出：洪水过程图、DC/RMSE、峰值误差、水量平衡表和逐时段模拟 CSV。

## 2. 环境安装
建议 Python 3.10 或更高版本。

```bash
pip install -r requirements.txt
```

## 3. 直接运行已率定参数
项目已附带本次率定得到的 `results/calibrated_params.csv`。

```bash
python run_project.py
```

运行后查看 `results/`：
- `metrics.csv`：四场洪水的 DC、RMSE、峰值等指标
- `water_balance.csv`：水量平衡核算
- `hydrographs_all_events.png`：四场洪水实测/模拟过程对比图
- `event1_simulation.csv` ... `event4_simulation.csv`：逐时段结果

## 4. 重新率定
如需重新搜索参数：

```bash
python calibrate.py
python run_project.py
```

`calibrate.py` 的目标函数只读取 event1、event2、event3。event4 不参与参数优化。

## 5. 数据校验
数据包自带 `data_validator.py` 和测试用例：

```bash
python data_validator.py events/event1.csv
pytest tests/ -q
```
## 6. 模型质量与修正说明
原始教师代码保存在 `xaj_model_original.py`。本项目的 `xaj_model.py` 对不透水面积 IM 的面积口径作了显式修正，以保证全流域水量平衡：
- 不透水区降雨直接产流：`RIM = IM * P`
- 透水区蒸散发、产流和三水源出流按 `(1-IM)` 折算到全流域
- 全流域水量平衡按 `P - ET - R - ΔS = 0` 核算，其中土壤蓄水变化也按透水面积比例折算

该修正与原始代码的 IM 处理不同，报告中应明确说明。若课程要求必须完全保持教师原始实现，请使用 `xaj_model_original.py` 对照运行，并在报告中讨论其水量平衡口径。

## 7. 数据说明
数据包 README 明确说明：青河流域为虚构教学流域，所有数据均为虚拟生成，不代表真实流域。

## 8. 参数敏感性分析
```bash
python sensitivity.py
```
结果保存在 `results/sensitivity.csv` 和 `results/sensitivity_analysis.png`，仅使用 event1-event3。
