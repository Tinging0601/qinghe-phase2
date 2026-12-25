# 青河流域洪水预报系统

一期的新安江模型、四场教学洪水和率定参数保留在 `phase1/`。二期实现了 M1–M5 五个模块，另带浏览器工作台。

> 数据均为虚构教学数据，预报结果不能用于实际防汛决策。

## 启动

```bash
docker compose up --build -d
```

打开 `http://localhost:8000`，点“载入第一期四场洪水与率定参数”。接口文档在 `/docs`。
本地运行：
```bash
pip install -r requirements.txt
export QINGHE_DB=./data/qinghe.db
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
## 核心流程

1. `POST /api/bootstrap` 导入四场演示数据和率定方案（或用 `POST /api/datasets/import` 上传自定义 CSV，返回数据质量标记）。
2. `POST /api/forecasts`，传 `{"dataset_id":4,"version_id":1}` 起报（定时起报：`docker compose --profile scheduled up -d`）。
3. `GET /api/forecasts` 查列表，`GET /api/forecasts/{id}` 取单个预报的 40 个时段过程和实测对照。
4. `POST /api/schemes` 建方案新版本，`POST /api/schemes/{sid}/select/{vid}` 切换当前版本。
5. `POST /api/forecasts/{id}/replay` 用保存的快照重算并逐点对比；`GET /api/audit` 看操作日志。

## 验证

```bash
pytest -q
```