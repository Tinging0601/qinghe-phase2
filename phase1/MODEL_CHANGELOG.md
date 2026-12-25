# 模型实现说明与代码修正记录

## 保留原始实现
`xaj_model_original.py` 是老师数据包中的原始 `xaj_model.py`，未作修改。

## 修正原因
原实现将不透水面积产流 `RIM` 叠加到地表径流，但透水区的产流、蒸散发和水源汇流没有按面积比例折算，导致全流域口径下水量平衡不闭合。

## 本项目修正口径
设不透水面积比为 IM：
- 不透水区直接产流：`RIM = IM * P`
- 透水区蒸散发折算为全流域蒸散发：`ET = (1-IM) * ET_pervious`
- 透水区产流和三水源出流折算为全流域深度：`R_pervious,total = (1-IM) * R_pervious`
- 土壤蓄水变化折算为：`ΔS_total = (1-IM) * ΔS_pervious`

因此全流域水量平衡为：
`P - ET - R_total - ΔS_total = 0`
