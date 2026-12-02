# SSE 事件目录（13 条 `text/event-stream` 端点的唯一登记处）

> 归属：`docs/design/`。守卫：`backend/tests/test_sse_catalog_guard.py`（AST 双向比对下方机器可读清单）。
> 背景：fullstack-refactor-round2 复核发现 SSE 词表无单点（XL-09）——词表分散在各端点 yield 与各前端消费方，
> 只有迁移流在 `types/database.ts` 有判别联合。**本文件只登记事实，不改变任何运行代码。**

## 两条纪律

1. **新增/删除 SSE 端点必须同步本文件**：漏登记 → `test_sse_catalog_guard.py` 红；端点删了但目录留着 → 同样红（双向比对）。
2. **同一条流内禁止形状歧义**：形状只有两种——**裸行流** `{line, percent}`（可带终态 `{rc, status, ...}`）与**结构化** `{type, ...}`。前端 `useInstallStream` **以 `line` 优先嗅探**：结构化事件里若混入 `line` 字段，整条事件会被当普通日志行吞掉；反之裸行流被按 `type` 解析则恒不触发、界面停在「初始化中」。新增流先选形状，再按形状写两端。

## 机器可读清单（守卫比对这一段）

<!-- SSE-ENDPOINTS:BEGIN -->
POST /api/v1/clusters/{cluster_id}/edge-env/deploy
GET /api/v1/clusters/{cluster_id}/edge-env/read-stream
POST /api/v1/clusters/{cluster_id}/nodes/{node_id}/install-openresty
POST /api/v1/clusters/{cluster_id}/nodes/{node_id}/associate-new-openresty
POST /api/v1/clusters/{cluster_id}/nodes/{node_id}/edge-pack-add
POST /api/v1/clusters/{cluster_id}/nodes/{node_id}/edge-pack-rebase
POST /api/v1/clusters/{cluster_id}/nodes/{node_id}/install-edge
POST /api/v1/database/migrate-stream
POST /api/v1/nodes/{node_id}/autostart
GET /api/v1/node-tasks/{task_id}/stream
POST /api/v1/relay/gateways/{gateway_id}/init
POST /api/v1/relay/gateways/{gateway_id}/push-config
POST /api/v1/relay/gateways/{gateway_id}/sshd-setup
<!-- SSE-ENDPOINTS:END -->

## 逐流登记

### A. 裸行流 `{line, percent}`（ansible 执行类）

| 端点 | 事件 | 终态 | 前端消费方 | 备注 |
|---|---|---|---|---|
| `POST /clusters/{id}/nodes/{nid}/install-openresty` | `{"line","percent"}` | `{"rc","status",...}` | `views/NodeList.vue`（`useInstallStream`） | 两阶段（Ansible 传包 + SSH 安装），见 `utils/nodeInstallCommand.ts` |
| `POST …/associate-new-openresty` | 同上 | 同上 | `views/NodeList.vue` | 关联已装 OpenResty |
| `POST …/edge-pack-add` | 同上 | 同上 | `views/NodeList.vue` + `components/EdgePackManagementDialog.vue`（经 `window` 事件 `edge-pack-add` 触发） | |
| `POST …/edge-pack-rebase` | 同上 | 同上 | `views/NodeList.vue` | |
| `POST …/install-edge` | 同上 | 同上 | `views/NodeList.vue` | 只走 Ansible，不走 SSH |
| `POST /nodes/{id}/autostart` | `{"line","percent"}` | `{"rc","status"}` | `api/edgeAutostart.ts` + `views/EdgeAutostart.vue` | 启用/禁用/查询三态同一流，动作靠请求体区分 |
| `POST /relay/gateways/{id}/init` | `{"line","percent"}` | `{"rc","status","hosts_pattern","listen_port"}` | `api/relay.ts`（`relayInitStreamUrl`）+ `views/RelayGateways.vue` | 见 `services/relay_init.py` 头注释 |
| `POST /relay/gateways/{id}/push-config` | 同上 | 同上 | `api/relay.ts`（`relayPushStreamUrl`） | nginx 白名单下发 |
| `POST /relay/gateways/{id}/sshd-setup` | 同上 | 同上 | `api/relay.ts`（`relaySshdSetupStreamUrl`） | root 通道写 sshd drop-in，失败自动回滚 |

### B. 结构化 `{type, ...}`（业务事件类）

| 端点 | 事件词表 | 终态 | 前端消费方 | 备注 |
|---|---|---|---|---|
| `POST /database/migrate-stream` | `backup_progress` / `backup_complete` / `table_progress` / `complete` / `error` | `complete` / `error` | `api/database.ts` + `components/DbMigrationCard.vue` | **唯一**有 TS 判别联合的流：`types/database.ts` |
| `GET /node-tasks/{id}/stream` | `task_update` / `node_update` / `log_line` / `done` / `error` | `done` / `error` | `composables/useNodeTaskStream.ts` → `views/NodeTaskDetail.vue`、`components/NodeTaskLogDrawer.vue` | |

### C. 混合形态（有意的，勿再复制）

| 端点 | 形状 | 前端消费方 | 备注 |
|---|---|---|---|
| `POST /clusters/{id}/edge-env/deploy` | 主体结构化 `node_start` / `node_done` / `complete`；另有裸 `{"line"}` **仅承载上传上限提示** | `views/EdgeEnv.vue`（fetch 流） | 多节点逐台推送；`route`/`relay_via` 字段随每条事件附带 |
| `GET /clusters/{id}/edge-env/read-stream` | 主体裸行 `{"line","percent"}`（ansible 输出）；终态为结构化 `{"type":"content"｜"error","percent":100,"limits",...}` | `api/edgeEnv.ts::readEdgeEnvStream` + `views/EdgeEnv.vue` | `content` 事件带 `limits` 诊断（zip 上限对齐） |

## 已删除的遗留端点

- **`GET /clusters/{id}/edge-env/deploy/logs` 已于 2026-12-02 删除**（变更 `remove-dead-edge-env-logs-endpoint`）：前端零调用方，且它是「会写数据的 GET」——以 `env_content=f"task_{task_id}"` 调 `edge_init_env` playbook，而 `ansible/roles/edge/tasks/edge_init_env.yml:14` 是 `copy: content: "{{ env_content }}"`，任何误调都会把字面量 `task_deploy` 写进目标节点 `edge.env`、覆盖真实配置。删除前已确认 `backend/tests`、`frontend/e2e`、`openspec/specs`、用户手册全部零引用。
