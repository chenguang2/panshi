# Proposal

## Why

`GET /clusters/{cluster_id}/edge-env/deploy/logs`（`cluster_edge_env.stream_deploy_logs`）是「会写数据的 GET」：

- 它以 `tag="edge_init_env"`、`extravars={"env_content": f"task_{task_id}", "destpath": node.edge_path}` 执行 ansible playbook；
- `ansible/roles/edge/tasks/edge_init_env.yml:14` 是 `copy: content: "{{ env_content }}"`；

即**任何一次误调都会把字面量 `task_deploy`（或 `task_<id>`）写进目标节点的 `edge.env`**，覆盖真实配置。

同时它是死端点：前端零调用方；`backend/tests`、`frontend/e2e`、`openspec/specs`、`docs/user-manual` 全部零引用（XL-09 登记时逐项 grep 核实）。2026-10 的代码评审已列为「遗留危险死端点，建议删除」，当时未执行。

## What Changes

- 删除 `app/api/v1/cluster_edge_env.py` 中的 `stream_deploy_logs`（38 行，文件末尾端点）；
- `docs/design/sse-event-catalog.md`：SSE 端点由 14 条减为 13 条，机器可读清单同步删除该行，「已知遗留」段改写为「已删除的遗留端点」并保留原因（防未来有人按旧文档重建）；
- `AGENTS.md` #97 的登记口径同步（由「已登记待裁决」改为「已于 2026-12-02 删除」）。

## Capabilities

### New Capabilities

（无——`skip_specs: true`）

### Modified Capabilities

（无。删除的是零消费方且语义错误的端点，无 spec 级需求变化；SSE 目录是治理文档，不是能力规格）

## Impact

- **后端**：`api/v1/cluster_edge_env.py`（删除 38 行）；`Query` import 仍被其它端点使用，无需改动
- **前端**：无（零调用方）
- **测试**：`tests/test_sse_catalog_guard.py` 反向验证用例改为不依赖目录洁净度（删除端点后目录若残留也必须能抓到）
- **契约**：移除一个公开路由。已确认无仓库内消费方；如需临时读部署日志，后续单独设计「只读」端点
