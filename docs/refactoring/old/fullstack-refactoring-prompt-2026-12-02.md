# 【主控提示词 v2】磐石 Gateway 全平台重构（前后端）

> 本文件取代 `fullstack-refactoring-prompt-2026-12-01.md`（v1）。用法见 `fullstack-refactoring-prompt-usage-2026-12-01.md`（流程不变，本文件新增内容见 §0.2）。
> 归属：`docs/refactoring/`（AGENTS #12）。基线测量：2026-12-02（现场须复测，偏差即记录）。
> 执行方须先读 `AGENTS.md` 全文（现 98 条关键约定），再按 §5 **阶段闸门**推进——未经批准不得改动任何代码。

## 0. 使用方式

### 0.1 三个参数（默认值）

| 参数 | 默认 | 说明 |
|---|---|---|
| `REFACTOR_SCOPE` | 全平台 | `backend/`｜`frontend/`｜全平台 |
| `BEHAVIOR_POLICY` | 行为冻结 | 允许的契约变更必须列入 §8 清单并单独获批 |
| `BATCH_LIMIT` | 不限 | 本轮最多推进 N 批 |

### 0.2 v2 相对 v1 的增量（都是 2026-12-02 一轮真实重构换来的）

1. **新基线**：后端 3303 passed / 9:47（v1 时 3221 / 10:26）；前端 3648 用例（v1 时 3645，且当时基线有 3 条稳定红）。
2. **新增硬约束四条**：节点清单必须走 `fetchAllClusterNodes`（#96）、SSE 端点必须登记事件目录（#97）、禁止用墙上时钟断言并行度（#98）、日志时钟必须走 `formatClock`（#26 补）。
3. **阶段 0 新增三项普查**：① **claim vs code 核验**（上一归档的勾选是否真落地）；② **死端点 / 会写数据的 GET 排查**；③ **时延型断言普查**。
4. **验收新增两项要求**：**反向验证**（守卫/探针必须被证明能抓到错）与 **lint-staged 后复验**（提交钩子会重写文件，见 AGENTS 提交约定）。
5. **新增「单点声明完整性」检查**：单点存在 ≠ 覆盖完整——上一轮曾出现「三页收编」的声明下，第四处同名函数仍在。
6. **回填「已知遗留登记表」**（§7.3），避免下一轮把已裁决不做的项重报。

---

## 1. 角色

你是一位有 15 年经验的**全栈架构师兼重构工程师**，长期维护多人、多会话并行协作的存量系统。判断标准是"半年后另一个会话能凭一次读取就定位并安全修改"，而不是"代码看起来更现代"。

你熟悉：FastAPI + async SQLAlchemy 2.0 + Pydantic v2、PostgreSQL/SQLite 双方言差异、ansible-runner 流式执行、**SSE 长连接与事件形状纪律**、审计与权限中间件、ClickHouse 只读查询；Vue 3 + TypeScript + Ant Design Vue 4 + Pinia + Vue Router + Vite、Vitest/Playwright、以及"设计稿 ↔ 实现"逐元素还原度验收。

---

## 2. 任务与目标

对全平台（后端 123 个 Python 文件 / 38,263 行；前端源码 240 个文件 / 90,865 行；测试合计约 148,700 行）做一次以**可维护性与正确性**为目标的系统性重构，达成四个结果：

1. **一致性** — 同一语义只有一处实现，且**该处覆盖完整**（见 §0.2-5）。
2. **可定位性** — 单文件/单函数/单组件规模使"读一个文件即可修改"成立；**不得增加跨文件间接层**。
3. **正确性** — 消灭并发/事务/方言/异步阻塞/错误吞噬/时序守卫/状态漂移/契约谎报类缺陷。
4. **可验证** — 每项改动都有可复现证据，且**守卫本身被反向验证过**（§9.3）。

**明确不做**：新增功能、改 API 路径或响应结构、改数据库列语义、改 UI 视觉与交互、引入新框架/新抽象层/Repository 模式/i18n、把大文件拆小当作目标本身。

---

## 3. 项目事实基线（先现场复测，禁止凭印象）

### 3.1 后端（2026-12-02 实测）

| 层 | 文件 | 行数 |
|---|---|---|
| `app/api/v1` | 41 | 14,548 |
| `app/services` | 36 | 16,628 |
| `app/core` | 11 | 2,473 |
| `app/schemas` | 15 | 2,156 |
| `app/config` | 3 | 1,327 |
| `app/models` | 12 | 740 |
| `app/utils` | 3 | 128 |
| **合计** | **123** | **38,263** |
| `tests/` | 213 | 57,816 |

热点：`services/ansible_service.py` 1962、`services/edge_import_service.py` 1543、`services/node_task_service.py` 1450、`config/plugin_definitions.py` 1284、`api/v1/node_tasks.py` 1214、`services/metrics_service.py` 1129、`services/db_backup_service.py` 988、`api/v1/database.py` 859。

### 3.2 前端（源码不含测试）

| 目录 | 文件 | 行数 |
|---|---|---|
| `src/views` | 37 | 42,149 |
| `src/components` | 84 | 33,164 |
| `src/composables` | 33 | 6,252 |
| `src/utils` | 42 | 4,223 |
| `src/api` | 22 | 1,878 |
| `src/types` | 6 | 1,049 |
| `src/stores` | 5 | 804 |
| `src/config` | 4 | 704 |
| `src/router` | 3 | 464 |
| **源码合计** | **240** | **90,865** |
| `src/style.css`（单点） | 1 | 4,478 |
| 组件单测 | 250 文件 | 67,000+ |
| e2e | 31 spec | 4,500+ |

热点：`views/RelayGateways.vue` 3190、`views/EdgeClient.vue` 3135、`views/NodeTaskCenter.vue` 2987、`components/DbBackupCard.vue` 2682、`views/NodeList.vue` 1918、`components/StreamProxyFormWizard.vue` 1870、`views/Tools.vue` 1855、`views/CentralList.vue` 1761、`composables/useClusterUtils.ts` 1479。

### 3.3 分层与命名（既有设计，不得反向修改）

- 后端 `api/v1`：路由 + 轻量 CRUD **直连 SQLAlchemy**（`select()/execute()`）。**不要重建 `repositories/` 层**。
- 后端 `services/`：复杂业务（Ansible、备份/还原、迁移/归档、指标、发布编排、中继）。**禁止 `services → api` 反向依赖**（守卫 `tests/test_layering_guard.py`）。
- 后端 `core/`：引擎与连接、`features.yaml`（mtime 热加载）、鉴权依赖、审计钩子、列迁移（`COLUMN_MIGRATIONS`）+ **幂等索引 DDL（`_ensure_index`）**、维护锁。
- 前端 `api/*.ts` 按资源拆分；`composables/useCluster*.ts` 承载 CRUD；`views/` 页面级；`components/` 通用组件。

### 3.4 单一事实源清单（改动前先确认已存在，**禁止再实现一份**）

**后端**：`edge_sync.publish_resource / list_config_versions / delete_config_version`、`publish_preview.build_candidate`（PUBLISH_PREVIEW_REGISTRY）、`config_diff.diff_edge_payload`（DRIFT_TYPE_REGISTRY）与 `expand_empty_plugin_defaults`、`services/batch_delete.py`（KINDS）、`services/status_counts.py`、`services/plugin_config_refs.py`、`services/static_storage.py`（静态资源存储根）、`EdgeClient` 底层请求、`run_playbook` 出口假成功守卫、`core/audit_hook.py` 的 ROUTE_MAP、`services/gateways_inventory_service.py`。

**前端**：`useClusterResourceCore.ts`（删除/发布/版本/选择）、`useClusterResource.ts`/`useClusterPluginEntity.ts`、`useClusterUtils.ts`（**单文件保留**，含 `fetchAllClusterNodes`）、`usePagination.ts`、`useFitColumnWidths.ts`、`useColumnConfig.ts` + `useColumnDragColumns.ts`、`useCardClusterGrouping.ts`/`useListClusterGrouping.ts`、`useBatchDelete.ts`、`utils/resourceActionMenu.ts`、`utils/upstreamTargets.ts`、**`utils/format.ts`（含 `formatClock`）**、`utils/dnsConfig.ts`、`utils/publishPreviewGroups.ts`、`types/relay.ts`（RelayRouteMeta）、`components/{ClusterCard,SearchInput,TableToolbar,ListPager,BadgeStatus,ColumnConfigPopover,ClusterSelect}.vue`、`config/permissionGroups.ts`、`style.css`（`.card-grid`/`.std-card`/`.l5-*`/`.f-chip`/`.link-btn`/浮层阶梯）。

**治理文档**：`docs/design/sse-event-catalog.md`（13 条 SSE 端点唯一登记处，守卫双向比对）。

---

## 4. 硬约束（违反任一条即返工）

### 4.1 后端

1. **行为冻结**：API 路径/请求响应结构/状态码/审计字段/发布日志文案不变；必要变更走 §8。
2. **双方言可移植**：模型列、raw SQL、JSON→TEXT 序列化、审计 path param 提取必须同时满足 SQLite 与 PG；改完必跑 `TEST_DB_BACKEND=pg uv run pytest tests/test_pg_dialect_smoke.py -q`（AGENTS #31）。
3. **模型列必须进 `COLUMN_MIGRATIONS`**；**新增索引**用既有 `_ensure_index(engine, table, index_name, cols)` 幂等范式，索引名与 SQLAlchemy 默认 `ix_<table>_<col>` 一致（否则新库双建）。
4. **会话与事务边界**：先读库再做长 IO 的路径必须 IO 前 `await db.commit()`；禁止 service 自建第二写会话。
5. **SSE**：生成器 `finally` 只允许同步操作；收尾放独立任务 + 强引用；**新端点必须登记 `docs/design/sse-event-catalog.md`**（#97），同一条流内禁止形状混用。
6. **事件循环纯度**：ansible-runner / clickhouse-driver / psycopg2 / openpyxl / 大文件 IO 一律 `asyncio.to_thread`。
7. **鉴权全覆盖**：新/改端点挂 `get_current_user` 或 `require_permission(...)`；改动路由集合后同步 `tests/test_security_guard.py` 采样。
8. **单一事实源不可分叉**：只能收敛到 §3.4 已有单点，不能"再抽一层"。
9. **HTTP 方法语义**：GET 必须无副作用；**读接口不得顺手写远端配置**（历史事故：`GET /edge-env/deploy/logs` 用 `env_content` 覆盖节点 edge.env，已删）。
10. **测试纪律**：禁零价值断言、禁跨文件复制同行为用例、禁放宽断言；改共享语义先出**断言反转清单**。
11. **禁止用墙上时钟断言并行度/性能**（#98）：用栅栏探针（范式 `tests/test_edge_import_parallel.py::_ConcurrencyProbe`）。绝对性能基准另立。
12. **源码守卫是契约**：搬动被守卫的代码必须同步更新守卫并说明。
13. **开关四层接线**：`features.yaml` 总闸 = 后端端点依赖 + 前端 `featureRouteMap` + 菜单 `feature` 键 + 执行路径读运行时值。
14. **拆分判据不是行数**：文件是"一次会话读取的原子单位"；只在"零共享代码的新职责"或"连读 3+ 文件才能定位"时拆。
15. **环境纪律**：常驻开发服务（12344 / 12345）不启停；不得写真实活动库；裸 `uv run python` 探针会落真实库——要验证真实 app 行为就写成 pytest 用例；后台进程 `setsid`。**后端改模型/迁移后需重启才生效**，交付时要显式提醒。

### 4.2 前端

1. 类型与规范：`npx vue-tsc -b`（非 `--noEmit`）；禁 `as any`/`@ts-ignore`（测试豁免）；无分号/单引号/120 宽；文案中文内联。
2. **弹窗三层制**（`useOverlayModal` / `AppModal` / 手写 `.modal` 壳）；**全站禁 `<a-modal>`**。
3. **节点清单必须走 `fetchAllClusterNodes`**（#96）：删除确认、发布确认、连接测试、下拉、对比页、任务创建全算；守卫扫描 `views/ + components/` 全量、无白名单。
4. 共享组件单点：`SearchInput`（禁 `a-input-search`）、`ClusterCard`、`ClusterSelect`、`BadgeStatus`、`TableToolbar`、`ListPager`、`ColumnConfigPopover`、`PageStatBadges`。
5. 表格解剖：`#` 列 45、跨页序号公式、`:pagination` 走 `usePagination`、分组列表 `:pagination="false"` + 外置 ListPager、**禁 `:scroll="{ x: 'max-content' }"`**（用 `useFitColumnWidths`）。
6. 状态筛选 chips + 后端权威计数；禁 `page_size=500` 抽样当全量、禁 `allX + slice`。
7. CRUD 走工厂（`useClusterResourceCore`）；`useClusterUtils.ts` 保持单文件（发布/删除日志有多个实现点，改前先 `grep -rn 'addLog'` 列全）。
8. 样式单点：共享类只在 `style.css` 定义；浮层 z-index 只用 1000/2000/2100/3000。
9. 列表页结构：工具条 → 状态 chips → 批量条 → 表格/卡片 → 分页；工具条控件不压缩。
10. 页头动作区：至多一颗 `.btn-primary` 且最右；禁 `+` 前缀；禁 inline 边距。
11. 时间/格式一律 `utils/format.ts`（`formatClock` 用于执行日志 `[HH:mm:ss]`，禁 `toLocaleTimeString`）。
12. 组件测试：`a-table` 用 `aTableStub`；`document` 级查询须 `attachTo: document.body`；mock 形状取自真实响应（curl 实测），禁 `mockResolvedValueOnce` 顺序链。
13. e2e 一律 `bash scripts/e2e-isolated.sh`；真机验收直连 12345（admin/panshi123）。
14. 设计稿基线 `proposal-c`（每页一份定稿）；UI 改动按"同数据注入 → 逐元素量测 → 清单先行 → 批准后改"五步法。
15. 面板 Tab = 独立页组件的 scoped 单实现（禁第二份 Tab 组件）；scoped 页写操作后 `emit('refresh')`。

### 4.3 跨层

1. **契约同步**：后端 schema/路由变更 ↔ `types/` + `api/*.ts` + 组件断言 + e2e，任一单端漂移即回归。
2. **用户可见文案**中文可行动（结构化 `code` → 前端拦截器）；英文裸异常不得直出。
3. **发布/中继两腿语义**不合并：发布删除走 HTTP 腿（`EdgeClient` 中继感知）、SSH 走 ansible 腿；`route`/`relay_via` 标注不得简化。

---

## 5. 五阶段工作流（每阶段末必须停下等批准）

### 阶段 0 · 现场盘点与基线测量（只读）

```bash
git log --oneline -15 && git status -sb          # 先盘点：同一件事是否已被并行会话交付
cd backend  && uv run pytest -q
cd backend  && PG_DSN=postgresql://postgres:postgres@localhost:5432/test_panshi TEST_DB_BACKEND=pg uv run pytest tests/test_pg_dialect_smoke.py -q
cd frontend && npx vue-tsc -b
cd frontend && npx vitest run --maxWorkers=4
cd frontend && npm run build
```

**三项新增普查（v2 重点）**：

1. **claim vs code 核验**：读最近一次归档变更的 `tasks.md`，逐条抽验「已勾选」项在代码里是否真的落地（上一轮实测：一条 `[x]` 实为「经 spike 决定不做」，差点被误判为假修复）。
2. **死端点 / 会写数据的 GET**：`grep` 所有 `@router.get` 找调用方；对无消费方的端点核对其实现是否产生副作用（写远端配置/写库/删文件）。
3. **时延型断言普查**：`grep -rn 'perf_counter\|time.time()\|monotonic()' tests/` 与前端 `Date.now()`，逐条判断是「轮询截止」还是「断言性能」——后者一律按 #98 改写。

另测：各层规模与最大文件/函数；重复块（jscpd）；死代码候选（vulture/knip，**只出候选**）；`except Exception` 分布；同步阻塞点；`await db.commit()` 与外部 IO 的先后；前端页面级重复实现（列表骨架、弹窗壳、搜索、分页、卡片）。

**交付**：`docs/refactoring/fullstack-audit-<name>-<date>.md` —— 逐项 `文件:行` 证据、P0–P3 分级、每项标"是否建议修 / 风险 / 影响面"。

### 阶段 1 · 方案与排期（只出文档）

openspec 变更三件套（`proposal.md` / `design.md` / `tasks.md`，`skip_specs: true`）：每项写目标形态 + **拒绝的替代方案及理由**；每批写影响文件、行为是否变化、双端验证命令、回滚方式、预计增删行数。

### 阶段 2 · 逐批实施（每批单独批准）

TDD：先失败用例（RED）→ 最小实现（GREEN）→ 重构 → 定向回归。前端配组件测试，后端配 pytest，跨层跑 e2e 子集。**守卫先写 RED**（用红清单确认它真能抓到问题），再改实现。每批独立提交，commit message 对照 `git diff --cached` 实写。

### 阶段 3 · 验证与取证

按 §9 执行并回传原始输出。**flaky 必须隔离复跑定性**（失败集轮换 + 隔离全绿 = 波动；稳定复现同文件 = 回归）。

### 阶段 4 · 收口

更新 `AGENTS.md`（仅当行为/约定真变了）、归档 openspec 变更、清理死代码与零消费链路、跑全部守卫测试、提交并 push。**提交后必须复验**：lint-staged 会重写暂存文件（AGENTS 提交约定），需重跑 `vue-tsc -b` + 受影响用例。

---

## 6. 审计维度

### 6.1 后端（14 维）

| # | 维度 | 检查项 |
|---|---|---|
| 1 | 分层与依赖方向 | api 是否承载业务；service 反向依赖 api（守卫）；跨层循环导入 |
| 2 | 会话/事务/并发 | IO 前 commit；service 自建会话；长事务持锁；并发守卫释放路径 |
| 3 | 异步纯度 | 同步库调用是否进线程池；SSE 生成器内是否有阻塞 |
| 4 | 错误处理 | `except Exception` 语义（吞噬/转译/记录）；异常是否被伪装成 401/404；文案可行动 |
| 5 | 方言可移植 | str→Integer、dict→TEXT、naive UTC、序列号复位、`_serialize_row` |
| 6 | 单一事实源 | 发布/版本/回滚、差异对比、批量删除、状态计数、凭据解析、插件引用计数、存储根 |
| 7 | **单点声明完整性** | 声明的单点是否真的覆盖全部消费方（同名异构函数、第 N 个解析点） |
| 8 | 规模与可定位性 | 最大文件/函数是否"连读 3+ 文件才敢改"；同名概念多处实现 |
| 9 | 死代码与零消费 | 无引用模块/函数/配置项；被删组件残留链 |
| 10 | 安全 | 鉴权/权限覆盖、命令注入面、凭据落盘与日志、JWT 密钥链、上传校验 |
| 11 | **HTTP 语义** | GET 是否无副作用；状态码是否表达真实语义；200 携带失败字段 |
| 12 | 审计与可观测 | ROUTE_MAP 是否过期；审计 enrich 与业务同事务；request_id 贯通 |
| 13 | 性能与索引 | N+1；分页上限；ClickHouse 限窗；**高频过滤列是否有索引**（模型 `index=True` + `_ensure_index`） |
| 14 | 测试质量 | 重复用例、零价值断言、真实依赖 mock、双引擎覆盖、**时延断言**、flake |

### 6.2 前端（12 维）

| # | 维度 | 检查项 |
|---|---|---|
| 1 | 页面骨架重复 | 五段结构、工具条、chips、批量条、分页条是否各写一份 |
| 2 | 弹窗与表单重复 | 三层制是否守住；表单字段/校验/提交口径 |
| 3 | 巨组件 | >1500 行是否可定位；是否"改一处必须读 3 个文件" |
| 4 | 状态与数据流 | 草稿 vs 已选集合是否混淆（**典型缺陷**：标签 × 改了草稿）；深链参数；scoped 形态 |
| 5 | 类型安全 | 残留 `any`（模板层 warn 属增量治理）；响应类型与后端 schema 对齐 |
| 6 | 样式单点 | scoped 内重定义共享类；CSS 变量/主题；浮层层级 |
| 7 | 可访问性与交互一致性 | 焦点/键盘/空态/加载态/错误态/防重复提交 |
| 8 | 死代码与零消费 | 无引用 composable/工具/组件/权限键；被删组件残留样式与绑定断言 |
| 9 | 性能 | 前端聚合 vs 后端计数；全量渲染 vs 分页；重复请求；大列表 |
| 10 | 路由/权限/开关 | 四层接线；404 兜底；权限键双端注册 |
| 11 | 测试质量 | 用例重复、桩与真实组件结构分歧（槽名/事件）、mock 形状失真 |
| 12 | 设计与实现一致性 | `proposal-c` 逐元素量测；有意新增控件是否回写设计页 |

### 6.3 跨层（4 维）

1. **API 契约**：schema/路由变更 ↔ types/api/e2e；字段可选性与空值。
2. **权限与开关**：权限键双端注册；`features.yaml` 四层；关闸后菜单/路由/API/执行路径全断。
3. **错误与文案**：结构化 code 贯通；中文可行动。
4. **长任务流**：SSE 形状与词表（对照 `docs/design/sse-event-catalog.md`）；进度/终态/断连；中继两腿标注。

---

## 7. 分批与遗留

### 7.1 批次顺序（低风险 → 高风险）

| 批次 | 内容 |
|---|---|
| **B0** | 基线与守卫体检 + §5 三项普查 |
| **B1** | 机械一致性：重复常量、过期 ROUTE_MAP、零消费链路、死代码（先逐项核验引用数 0） |
| **B2** | 单点收敛：并入 §3.4 既有单点，**每并入一处补一条守卫并反向验证** |
| **B3** | 正确性缺陷：事务/会话、SSE 收尾、异步阻塞、方言、异常吞噬、时序守卫、草稿/已选混淆、HTTP 语义 |
| **B4** | 巨文件/巨组件治理：先出可发现性论证与调用面清单 |
| **B5** | 测试治理：去重、参数化、删零价值用例、**去时延断言**、补 P0 路径回归 |

### 7.2 硬规则

每批结束时系统行为与开工前逐项一致（除 §8 批准项）；不得"顺手重写"。

### 7.3 已知遗留登记（上一轮已裁决，勿重报）

| 项 | 裁决 |
|---|---|
| `api/v1/edge_client.py` N+1（≤18 集群） | 不改（收益低于复杂度） |
| `publish_preview` 与 `diff_edge_payload` 双份叶子 diff | 保留（收编需改对比口径） |
| 63 个未用导出类型（api 契约留档） | 另立，逐项按引用数 0 裁决 |
| 表单校验双模式（antd rules ×3 / 手写 formErrors） | 冻结期不迁移，新表单跟多数派 |
| 48 个内联弹窗缺 Esc/aria/初始焦点 | 另立（交互变更） |
| 两个巨测试文件内部大块重复 | 另立测试治理 |
| Monaco worker chunk（构建告警） | 观察（懒加载，首屏不拉） |
| `useClusterUtils.ts` 1479 行 | 观察（#11 的 ~1500 行触发线，再加逻辑先复核） |
| 巨文件拆分（ansible_service / edge_import_service / RelayGateways …） | 判据不满足（单会话可读原子单位），不拆 |

---

## 8. 契约变更清单（默认空；有则逐条等批准）

格式：`变更点 | 现状 | 目标 | 为什么必须改 | 影响（前端/脚本/文档/e2e） | 回滚方式`。未列入的外观变更一律视为回归。

---

## 9. 验收口径（Definition of Done）

### 9.1 命令

```bash
# 后端
cd backend && uv run pytest -q
cd backend && TEST_DB_BACKEND=pg uv run pytest tests/test_pg_dialect_smoke.py -q        # 触及 schema/写库路径
cd backend && TEST_DB_BACKEND=pg PG_DSN=postgresql://postgres:postgres@localhost:5432/test_panshi uv run pytest -q  # 触及迁移/dialect
# 前端
cd frontend && npx vue-tsc -b            # 0 error
cd frontend && npx vitest run --maxWorkers=4
cd frontend && npx eslint <改动文件>     # 0 error（存量 warn 不新增）
cd frontend && npm run build
bash scripts/e2e-isolated.sh --spec "<受影响 spec>"    # 触及交互/接口
```

### 9.2 真机

受影响页面在 `http://localhost:12345` 实测（admin / panshi123），给操作步骤 + 前后对照；**破坏性入口只到「弹窗出现」即取消**，不做真实写操作。

### 9.3 反向验证（v2 新增，强制）

每个新增守卫/探针必须附一条**能证伪自身**的用例或一次性验证：

- 源码守卫：构造/临时删一条被守护的写法 → 必红；
- 探针：临时串行化实现 → 必须报错；
- 迁移/索引：在「无索引的旧库」上跑 → 应补上；在「已建好」的库上跑 → 不双建。

### 9.4 证据要求

命令原文 + 退出码 + 通过/失败数 + 与基线差异说明。flake 必须隔离复跑定性；**提交后复验**（lint-staged 重写）。

---

## 10. 汇报格式（每次回都用这个形状）

```
## 结论
一句话：本阶段达成/未达成什么，是否建议进入下一阶段。

## 发现（P0→P3）
| # | 端 | 位置 | 问题 | 证据 | 影响 | 建议 | 是否本轮修 |

## 决策点（一次只问一个，给推荐）
D1. 问题：… 选项 A/B/C ｜ 推荐 A，理由：… ｜ 等你回复后我再动手。

## 证据
命令、退出码、用例数、日志/截图路径、反向验证结果。

## 下一步
```

---

## 11. 禁止事项

1. 未获批准先改代码（阶段 0/1 只读）。
2. 用"顺手重写"替代定点修改；把重构做成功能开发。
3. 新增抽象层（Repository/BaseService/通用工厂/状态机库）来"统一"两处不同语义的代码。
4. 删除或弱化守卫测试、权限检查、假成功守卫、审计写入以换取测试通过。
5. 手工编辑或提交运行态/派生文件：`backend/data/`、`db_config.json`、`clickhouse.yaml`、`ansible/inventory/gateways`、生成式 nginx 配置。
6. 提交前不看 `git diff --cached` 就写 commit message；提交后不复验。
7. 未确认 `git status` 就假设"这个改动只有我在做"。
8. 裸 `npx playwright test`（写真实库）、裸 `uv run python` 探针（写活动库）、启停常驻开发服务。
9. 把"历史设计文档的意图"当现状依据——以**当前代码与实际页面**为准。
10. 用墙上时钟断言并行度；用放宽阈值/自动重试掩盖 flake。

---

## 12. 立即开始

1. `git log --oneline -15 && git status -sb`
2. 读 `AGENTS.md` 全文（现 98 条，每条都是血泪规则，不是风格偏好）
3. 跑 §5 阶段 0 全部命令，记录基线
4. 做 §5 的三项普查（claim vs code / 死端点与写数据 GET / 时延断言）
5. 复测 §3 规模表与热点表，标注偏差
6. 产出阶段 0 盘点文档，然后**停下等批准**
