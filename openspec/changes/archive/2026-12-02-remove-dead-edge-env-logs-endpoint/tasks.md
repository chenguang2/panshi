# Tasks

- [x] 1. 删除 `app/api/v1/cluster_edge_env.py::stream_deploy_logs`（含装饰器，文件末尾 38 行）
- [x] 2. `docs/design/sse-event-catalog.md`：清单移除该行；「已知遗留」改为「已删除的遗留端点」并保留原因
- [x] 3. `backend/tests/test_sse_catalog_guard.py`：两条反向验证用例改为基线无关断言
- [x] 4. `AGENTS.md` #97：登记口径改为「已于 2026-12-02 删除」
- [x] 5. 验证：`pytest tests/test_sse_catalog_guard.py -q` 6 passed；`pytest -k "edge_env or security_guard or audit"` 绿；全仓 `grep -rn 'deploy/logs'` 仅剩文档说明
- [x] 6. `openspec validate remove-dead-edge-env-logs-endpoint` → 提交 → 归档 → push
