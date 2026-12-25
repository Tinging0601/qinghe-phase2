## 1. 部署准备
Docker Engine + Compose v2，内网运行；建议主机有 1GB 以上可用 RAM。`docker compose up --build -d`；`docker compose ps` 检查状态；浏览器访问 `http://localhost:8000`；`curl http://localhost:8000/health` 检查 200 和 status=ok。

## 2. 初始化与起报
首次打开主页点击“载入第一期四场洪水与率定参数”，或者执行：`curl -X POST http://localhost:8000/api/bootstrap`。在主页选 event4 和“一期率定参数”点击“运行洪水预报”。结果支持 DC/RMSE、过程图、回放和日志。接口详见 `/docs`。

## 3. 定时运行
基础 API 服务成功导入样例数据并查明 dataset_id、version_id 后设置 `SCHEDULE_DATASET_ID=4` 和 `SCHEDULE_VERSION_ID=1` （以实际查询返回为准），运行 `docker compose --profile scheduled up -d`。定时进程每21600秒发起一次同一数据集的预报并记录日志。若须新数据，应先通过 API 导入，再切换环境变量/重启 scheduler。演示版不提供外部实时采集。

## 4. 观测与排错
`docker compose logs --tail=100 api` 与 `docker compose logs --tail=100 scheduler` 查看日志。`docker compose ps` 查询容器；`curl http://localhost:8000/health` 排查可用性。上传CSV必须为UTF-8、完整列且6小时间隔。质量标记非零时任务返回422；先修正原数据并重新导入。

## 5. 备份和恢复
SQLite 在 Compose 命名卷 `qinghe_data` 内。可用 `docker compose exec api python -c "import sqlite3; s=sqlite3.connect('/app/data/qinghe.db'); d=sqlite3.connect('/app/data/qinghe_backup.db'); s.backup(d); d.close(); s.close()"` 在同卷生成备份，并随后用 `docker cp` 提取。恢复前停止服务，备份现有数据卷并替换数据库文件；运行时不要直接拷贝正在写入的 .db 文件。

## 6. 停止和安全
`docker compose down` 停止容器而保留数据库卷；不要使用 `down -v`，否则将删除数据卷。当前系统没有用户权限与身份验证，部署仅限本机或可控实验室内网；不得公网开放。
