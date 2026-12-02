# Proposal

## Why

阶段 0 全平台盘点（`docs/refactoring/fullstack-audit-2026-12-02.md`）确认基线总体健康（后端 3221 用例全绿、PG 方言冒烟 12 绿、vue-tsc 0 error、构建绿），但存在 2 组 P1 正确性缺陷（cluster_install 5 端点审计永不落库且写锁横跨分钟级 ansible 流；AnsibleRunnerService 5 实例致全局并发上限 = 6×max_playbooks）、前端 vitest 基线一处稳定红（SslGenerateDialog 无守卫）、7 处 `as any` 回潮与 12 项死代码。按主控提示词（`REFACTOR_SCOPE=全平台`、`BEHAVIOR_POLICY=行为冻结`、`BATCH_LIMIT=2`）以 B1+B3 两批消除正确性缺陷与零风险机械债。

## What Changes

- **B3 后端正确性**（TDD，每项先有最小复现用例）：
  - cluster_install 4 条 SSE 流 + cancel_install 在外部 IO 前补 `await db.commit()`（对齐同文件 install-openresty:354 的 #29 先例）；
  - AnsibleRunnerService 收敛为进程级单例（信号量恢复真实进程级语义）；
  - openssl（证书算法探测）、openpyxl（集群导出）、审计导出/归档三处同步调用移入 `asyncio.to_thread`；
  - 5 端点 page_size 补 `MAX_PAGE_SIZE` 钳制（对齐 AGENTS #54 既定「501→422」标准，前端实测无越界消费方）；
  - 集群备份 `created_at` 与上传脚本 `uploaded_at` 修正为 naive UTC（消除导出/展示 8 小时偏移，对齐 #26 单一口径）。
- **B1 机械一致性**（双端低风险）：
  - ROUTE_MAP 清理：删除重复键（dns-proxies publish）与被 SKIP_PATHS 遮蔽的 migrate-stream 死条目；
  - lifespan 4 处 `except Exception: pass` 改 `logger.warning`（不阻断启动）；
  - 删除 1 条零价值用例（`assert callable`）；
  - SslGenerateDialog `headerChips` 补守卫 + 测试补挂载 prop（vitest 基线回绿）；
  - 前端死代码 12 项删除/降级导出（knip 候选经逐项零引用核验）；
  - AGENTS.md #45（SSE 规格已收敛）、#91（设计稿 16→31 张）文档漂移修正。
- **显式不改**：API 路径/请求响应结构/状态码（page_size 422 为对齐 #54 既有标准）、审计记录字段、发布日志文案、UI 视觉与交互；巨文件拆分（B4：两条审计 lane 均判不满足拆分判据，本批为空，论证见审计文档 §5.1 维度 7 与 §5.2 维度 3）；types 层收敛（B2）与测试治理（B5）按 BATCH_LIMIT=2 排下一轮。
- **契约变更候选（不在本两批，逐项等批）**：`central_management` 权限键补后端闸、28 处 `detail=str(e)` 中文转译、ssl preview 审计跳过（SKIP_PATHS 增补）、ClickHouseConfig `.link-btn` 回落全站基准、EdgeAutostart inventory 兜底语义。

## Capabilities

### New Capabilities

（无——行为冻结，纯重构，无 spec 级需求变化；`.openspec.yaml` 已设 `skip_specs: true`）

### Modified Capabilities

（无）

## Impact

- **后端**：`api/v1/cluster_install.py`、`services/ansible_service.py` + 5 个消费模块（cluster_install/cluster_edge_env/cluster_nodes/edge_autostart/cluster_stream_proxies）与 node_task_service、`schemas/ssl.py` + `services/edge_import_service.py` + `services/cert_generator.py` 调用面、`api/v1/cluster_export.py`、`api/v1/system.py`、`api/v1/clusters.py`、`api/v1/cluster_nodes.py`、`api/v1/cluster_upstreams.py`、`api/v1/upstreams.py`、`services/cluster_backup.py`、`api/v1/node_tasks.py`、`core/audit_hook.py`、`main.py`
- **前端**：`components/SslGenerateDialog.vue` 及其测试、`utils/export.ts`（删）、`api/ssl.ts`、`api/streamProxy.ts`、`composables/useCardClusterGrouping.ts`、`composables/useTopologyPopover.ts`、`types/index.ts`、`e2e/helpers/destructiveFlow.ts`、knip「仅内部使用」导出组 4-5 文件
- **测试**：B3 每项配最小复现/回归用例（ansible 流测试一律 patch `_run_ansible_stream`，#248）；收口跑全量 pytest + PG 方言冒烟 + vue-tsc + vitest 全量 + build
- **运维面**：无（不改配置、不改部署、不触真实活动库）
