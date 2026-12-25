```mermaid
flowchart LR
  A[CSV/一期四场洪水] --> B[M1 数据质检与入库]
  B --> C[(SQLite 持久化)]
  C --> D[M2 预报任务]
  E[M4 参数方案版本] --> D
  D --> F[一期 XAJ 模型]
  F --> G[M3 过程线和指标]
  D --> H[M5 快照及操作审计]
  H --> I[重算回放与逐点对比]
  G --> J[Web工作台与REST API]
```

