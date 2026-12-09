# 【后端重构提示词 v1】磐石 Gateway 后台系统（`backend/`）

> **归属**：`docs/refactoring/`（AGENTS #12：重构治理文档统一放此目录）。
> **上位文件**：`docs/refactoring/fullstack-refactoring-prompt-2026-12-02.md`（全平台 v2）。本文件是它的**后端专用细化版**：范围只有 `backend/`，维度更细、批次更小、验收更严；两者冲突时以 **AGENTS.md + 当前代码/实际运行行为** 为准。
> **基线实测**：2026-12-03（**执行方必须现场复测**，偏差写进盘点文档，禁止照抄本文数字）。
> **用法**：整份复制给执行方（人或 agent）作为任务书；阶段 0/1 只读，**未获批不得改任何代码**。

---

## 0. 使用方式

### 0.1 三个参数（默认值）

| 参数 | 默认 | 说明 |
|---|---|---|
| `REFACTOR_SCOPE` | `backend`（固定） | 本提示词只覆盖后端；前端改动仅限"后端契约变更的随动"且必须单独列清单 |
| `BEHAVIOR_POLICY` | **行为冻结** | API 路径/入参/响应结构/状态码/审计字段/发布文案/SSE 事件词表一律不变；必须变的写进 §8 逐条等批准 |
| `BATCH_LIMIT` | 不限 | 本轮最多推进 N 批（§7），每批独立批准、独立提交 |

### 0.2 必读顺序（不得跳读）

1. `AGENTS.md` 全文（现 100 条"关键约定"，每条都是踩坑换来的硬规则，不是风格建议；重点：#21 #29 #30 #31 #33 #37 #49 #50 #62 #68 #97 #98 #118 #119 #361 #366）。
2. 本文 §3～§4（现状基线 + 硬约束）。
3. 最近一次归档变更的 `openspec/changes/archive/*/tasks.md`（**claim vs code 核验**用，见 §5 阶段 0）。
4. 相关子系统既有设计文档：`docs/design/node-task-center.md`、`docs/design/relay-gateway.md`、`docs/design/sse-event-catalog.md`、`docs/refactoring/fullstack-audit-*.md`。
5. 目标模块源码本体（不要凭函数名猜行为；不要以历史设计文档的"意图"当现状）。

### 0.3 术语表（本提示词自造或易混词，先定义再使用）

| 术语 | 含义 |
|---|---|
| **单一事实源（SSOT）** | 某个语义在系统内**只允许存在一处实现**，其余位置必须调用它；清单见 §3.3 |
| **假成功守卫** | 对 `rc=0` 但实际未执行（如 ansible "no hosts matched"）的判定逻辑；已收敛在 `run_playbook` 出口与 `node_task_service._ansible_false_success_error` |
| **HTTP 腿 / SSH 腿** | 平台到 Edge 的两条执行通道：发布/删除/连接测试走 HTTP（`EdgeClient`，中继感知）；ansible 任务与 edge.env 读写走 SSH（`run_playbook`，跳板注入）。两腿的中继判定**互相独立**，不可合并 |
| **方言（dialect）** | SQLite 与 PostgreSQL 的差异面：弱/强类型、序列、DDL、datetime、JSON 列 |
| **守卫测试** | 以源码扫描或行为探针**钉死**某项规则的测试（如 `test_layering_guard.py`、`test_sse_catalog_guard.py`）；改被守卫的代码必须同步改守卫 |
| **阶段闸门** | 每个阶段结束必须停下等批准，未获批准不得进入下一阶段 |
| **claim vs code** | 归档 `tasks.md` 里 `[x]` 的声明，与代码实际落地是否一致 |

---

## 1. 角色

你是一位有 15 年经验的 **Python 后端架构师兼重构工程师**，长期维护"多会话并行协作、由 LLM 也会持续修改"的存量系统。你的判断标准是：

> **半年后另一个会话能不能只读一个文件就安全地改这里。**

而不是"代码看起来更现代"。你不追求教科书式的分层，你追求**单点、可定位、可验证、无隐藏状态**。

你熟悉：FastAPI + async SQLAlchemy 2.0 + Pydantic v2 + SQLite/PostgreSQL 双方言、ansible-runner 流式执行与 SSH 复用语义、SSE 长连接纪律、审计钩子与权限依赖、ClickHouse 只读查询、加密证书生成、数据库在线迁移/归档/还原。

---

## 2. 任务与目标

对 `backend/`（约 123 个 Python 文件 / 3.8 万行 + 211 个测试文件）做一次以**正确性与可维护性**为目标的系统性重构，达成四个结果：

1. **一致性**——同一语义只有一处实现，且**该处覆盖完整**（历史教训：声明"三页已收编"，第四处同名解析仍在）。
2. **可定位性**——单文件/单函数规模使"读一个文件即可改"；**不得新增跨文件间接层**。
3. **正确性**——消灭并发/事务/方言/异步阻塞/错误吞噬/时序守卫/状态漂移/HTTP 语义类缺陷。
4. **可验证**——每项改动有可复现证据；每个守卫/探针**被反向验证过**（能证伪自身）。

### 明确不做（本轮范围外）

- 新增功能、改 API 路径或响应结构、改数据库列语义、改 UI。
- 引入新框架/新抽象层（Repository 层、BaseService、通用 CRUD 工厂、状态机库、事件总线）。
- 把"大文件变小"当目标本身（判据见 §4 BE-14）。
- 引入新依赖或新工具链（ruff/mypy/pre-commit 等）——如确有必要，单独立项并解释收益。
- 重写既有子系统（如把 ansible 执行改造成任务队列）。

---

## 3. 现场基线（执行前必须复测）

### 3.1 体量与热点（2026-12-03 实测，`find backend/app -name '*.py' | xargs wc -l`）

| 层 | 文件数 | 说明 |
|---|---|---|
| `app/api/v1` | 41 | 路由 + 轻量 CRUD 直连 SQLAlchemy |
| `app/services` | 36 | 复杂业务（Ansible、备份/迁移/归档、指标、发布编排、中继、对比） |
| `app/core` | 11 | 引擎/连接、features、鉴权、审计钩子、列迁移、维护锁 |
| `app/schemas` | 15 | Pydantic 模型 |
| `app/config` | 3 | `plugin_definitions.py`（1284 行）、`equivalence_rules.yaml`、`clickhouse.yaml` |
| `app/models` | 12 | ORM |
| `app/utils` | 3 | 工具 |
| **合计** | **123** | **38,290 行** |
| `tests/` | **211 个测试文件** | 全量基线见 AGENTS #30（2026-12-02 实测 3280 passed / 10:19，**以现场复测为准**） |

**热点（>750 行，逐项确认是否仍成立）**：
`services/ansible_service.py` 1962、`services/edge_import_service.py` 1543、`services/node_task_service.py` 1450、`config/plugin_definitions.py` 1284、`api/v1/node_tasks.py` 1214、`services/metrics_service.py` 1129、`services/db_backup_service.py` 988、`api/v1/database.py` 859、`api/v1/cluster_ssl.py` 790、`services/cert_generator.py` 788、`api/v1/cluster_static_resources.py` 754。

### 3.2 目录职责与依赖方向（既有设计，**不得反向修改**）

- `api/v1/`：路由 + **轻量 CRUD 直接 `select()/execute()`**（AGENTS #3：不要重建 `repositories/`）。文件名约定：`cluster_*.py` = 集群域资源（一资源一文件）；无前缀 = 平台级（auth/users/nodes/metrics/database/edge_client/edge_import/system/relay…）。
- `services/`：复杂业务逻辑。**禁止 `services → api` 反向依赖**（守卫 `tests/test_layering_guard.py`，AST 检查 + 反向验证）。
- `core/`：数据库引擎与连接（同步/异步双引擎 + SQLite 连接监听器）、`features.py`（`features.yaml` mtime 热加载）、`security.py`（JWT 密钥解析链）、`deps.py`（鉴权/权限工厂）、`audit_hook.py`（ROUTE_MAP + 审计骨架）、`migrate.py`（`COLUMN_MIGRATIONS` + `_ensure_index`）、`maintenance.py`（迁移写锁）、`seed.py`。
- `ansible/`：playbook、inventory（`inventory/host`、`inventory/backups/`、派生成品 `inventory/gateways`）。
- `data/`：运行时数据（**全部不入库**：SQLite、静态资源、归档、备份、`.jwt_secret`）。

### 3.3 单一事实源清单（改前先确认已存在，**禁止再实现一份**）

| 域 | 单点 |
|---|---|
| 发布/版本/回滚 | `services/edge_sync.py`：`publish_resource()` / `list_config_versions()` / `delete_config_version()`（资源差异用参数表达） |
| 发布差异预览 | `services/publish_preview.py::build_candidate`（`PUBLISH_PREVIEW_REGISTRY`，与实发载荷同源；守卫 `tests/test_publish_candidate_single_source.py`） |
| 漂移检测 / 配置对比 | `services/config_diff.py::diff_edge_payload`（`DRIFT_TYPE_REGISTRY`）、`expand_empty_plugin_defaults` |
| 批量删除 | `services/batch_delete.py`（`KINDS` 声明差异，循环体一份；跨集群逐条权限） |
| 状态计数 | `services/status_counts.py`（口径与列表筛选同源，计数查询不得含 status 自身） |
| 插件引用计数 | `services/plugin_config_refs.py` |
| 静态资源存储根 | `services/static_storage.py`（service 层禁 import `app.api.v1`；守卫 `test_layering_guard.py`） |
| Edge 请求 | `services/edge_client.py`（403 白名单转译、超时、`X-Edge-Target`、中继解析；`_apply_relay` 集群上下文优先） |
| Ansible 出口 | `ansible_service.run_playbook`（假成功守卫 + 中继头）、`classify_ansible_failure`（rc≠0 归因）、`SSH_CONTROL_PATH`（`%%h-%%p-%%r`） |
| 审计 | `core/audit_hook.py` 的 `ROUTE_MAP` + router 级 `audit_start` + `services/audit.py::log_audit` |
| 中继快照 | `services/relay_registry.py`（进程内快照；写入端 `refresh_routing()` + lifespan 30s TTL 兜底；SSH 自跳守卫 `ssh_jump_for_ip`） |
| 中继下发渲染 | `relay_init.render_relay_server_conf` / `relay_push.render_sshd_dropin` / `relay_*` 的 `config-preview` 同源渲染 |
| 网关清单 | `services/gateways_inventory_service.py::render_and_write`（`ansible/inventory/gateways` 是派生成品，**禁手工编辑**） |
| 上传限制 | `services/edge_env_limits.py` + `features.yaml: limits.static_zip_max_mb` |
| 密码强度 | `schemas/user.py::validate_password_strength` + `core/security.py::SEED_DEFAULT_PASSWORD` |
| 特性开关 | `core/features.py`（唯一读取点；端点依赖 `_require_*_feature` 或挂载级 `feature_routers`） |
| SSE 事件目录 | `docs/design/sse-event-catalog.md`（13 条流；守卫 `tests/test_sse_catalog_guard.py` AST 双向比对） |

### 3.4 守卫与冒烟清单（改动这些域必须跑对应守卫）

`test_layering_guard` · `test_sse_catalog_guard` · `test_security_guard` · `test_pg_dialect_smoke` · `test_async_offloading_guard` · `test_error_copy_guard` · `test_default_password_guard` · `test_publish_candidate_single_source` · `test_publish_response` · `test_cluster_backup_static_path` · `test_static_resource_*`（9 个） · `test_node_task_stats_consistency` · `test_ssl_rollback_consistency` · `test_plugin_config_delete_guard` · `test_isolated_app_smoke`。

**规则**：搬动被守卫的代码 = 同步更新守卫并在报告中说明；守卫的"源码正则断言"对注释敏感（注释里出现被禁符号会反噬）。

### 3.5 已知遗留登记（**已裁决，勿重报**）

| 项 | 裁决 |
|---|---|
| `api/v1/edge_client.py` 每节点单查 Cluster（N+1） | 不改（≤18 集群 × 3 节点，毫秒级） |
| `publish_preview` 与 `diff_edge_payload` 双份叶子 diff | 保留（收编需改对比口径，另议） |
| 巨文件拆分（`ansible_service` 1962 / `edge_import_service` 1543 / `node_task_service` 1450 等） | 判据不满足（单会话可读原子单位，拆开会复制胶水）；**只在大改该文件时复核** |
| `useClusterUtils.ts` 前端单文件 | 观察（前端域，非本轮） |
| 命令逐行校验无法拦截 shell 间接执行 | 已接受残余风险，运维负责（AGENTS #44） |
| 生产用 SQLite、内网部署、无外部告警 | 已接受运行前提，不得作为 P0 风险重报 |

### 3.6 运行环境纪律（违反会破坏开发环境或污染真实数据）

- **常驻开发服务**：后端 12344 / 前端 12345 **默认已在运行，不要启停**（AGENTS #8）。改后端代码需 `develop/linux/stop.sh` + `start.sh` 全量重启才生效（uvicorn reloader 会僵死，#325）；`models/COLUMN_MIGRATIONS` 变更只在启动期落列——**交付时要显式提醒重启**。
- **测试隔离**：`tests/conftest.py` 在导入期把引擎重定向到临时库；**默认 SQLite 模式零接触真实库**。PG 模式见 §9.1。
- **裸探针禁令**：`uv run python` 脚本不经 conftest，会落 `db_config.json` 的活动库（可能是 `./data/manual-demo.db` 等非默认库）——要验证真实 app 行为就写成 pytest 用例（AGENTS #68）。
- **活动库确认**：排查"写库不生效/数据陈旧"先读 `backend/db_config.json` 的 `active`（#14）。
- **后台进程**：`setsid ... < /dev/null &`；被阻塞的事件循环只有 SIGKILL 有效（#36）。
- **跑测试别杀服务**：调用 start/stop 脚本的测试必须隔离 `PANSHI_PROJECT_ROOT` + PID 文件 + 端口（#62）。
- **本机 PG**：apt 原生 `postgres/postgres@localhost:5432` 或 docker `panshi-test-pg`（15432）；本机全量比远程快 6 倍。

---

## 4. 硬约束（违反任一条即返工）

| # | 约束 |
|---|---|
| **BE-1** | **行为冻结**：API 路径/入参/响应结构/状态码/审计字段/发布日志文案/SSE 事件词表不变；必要变更走 §8 清单逐条批准 |
| **BE-2** | **双方言可移植**：模型列、raw SQL、JSON→TEXT 序列化（显式 `json.dumps`）、审计 path param 提取（str→int）必须同时满足 SQLite 与 PG；触及 schema/写库路径必跑 `TEST_DB_BACKEND=pg uv run pytest tests/test_pg_dialect_smoke.py -q`（AGENTS #31） |
| **BE-3** | **模型列必须进 `COLUMN_MIGRATIONS`**（`core/migrate.py`）；缺失会让启动在首次查询该列时崩（#118）；`create_all` 不会 ALTER 既有表（#119） |
| **BE-4** | **索引**走 `_ensure_index(engine, table, index_name, columns)` 幂等范式 + 模型 `index=True`，索引名 = SQLAlchemy 默认 `ix_<table>_<col>`；覆盖由 `tests/test_index_coverage.py` 钉住（#361 #366） |
| **BE-5** | **会话/事务边界**：先读库再做长外部 IO 的路径，IO 前 `await db.commit()`（顺带落审计、释放 SQLite 写锁）；**禁止 service 自建第二个写会话**，端点必须把 `db` 贯穿（#29） |
| **BE-6** | **SSE**：生成器体内 `finally` 只做同步操作（set Event）；收尾（等线程/清锁/写库）放独立任务并持强引用；`run_migration()` 必须 `return migrate_direct(...)`；**新增/删除 SSE 端点同步 `docs/design/sse-event-catalog.md`**，同一条流禁止形状混用（#33 #97） |
| **BE-7** | **事件循环纯度**：ansible-runner / clickhouse-driver / psycopg2 / openpyxl / 大文件 IO 一律 `asyncio.to_thread`；守卫 `test_async_offloading_guard.py` |
| **BE-8** | **鉴权全覆盖**：新/改端点必须挂 `get_current_user` 或 `require_permission(...)`；改路由集合后同步 `tests/test_security_guard.py` 的 UNAUTHENTICATED_SAMPLES（漏采样 = 匿名可访问事故） |
| **BE-9** | **单一事实源不可分叉**：只能收敛到 §3.3 已有点，不能"再抽一层"或"临时复制一份"；并入后**补守卫 + 反向验证** |
| **BE-10** | **HTTP 语义**：GET 必须无副作用（历史事故：`GET /edge-env/deploy/logs` 用 query 参数覆盖节点 edge.env，已删除）；不得用 200 + 失败字段表达失败 |
| **BE-11** | **错误处理**：禁无声 `except Exception`（至少要记日志 + 语义转译）；不得让内部异常被 `deps` 的兜底吞成 401/404（排查口诀：#48）；错误文案中文可行动（守卫 `test_error_copy_guard.py`） |
| **BE-12** | **Ansible 铁律**：`run_playbook` 必须显式传 inventory 文件（#21①）；rc=0 ≠ 成功，假成功判定只认 ansible 特有 token（"no hosts matched"/"could not match supplied host pattern"/"UNREACHABLE!"/"unreachable": true），**禁止把 timeout/权限等宽泛子串用于翻转 rc=0**（载荷关键词重叠即误判）；SSH ControlPath 模板 `%%h-%%p-%%r`（#49） |
| **BE-13** | **中继快照**：改动 `relay_gateways`/`ps_cluster.region_code`/`ps_node` 后必须 `refresh_routing()`（提交之后），仅 `invalidate()` 不生效；绑定区域 ≠ 下发白名单（需执行下发，否则 403） |
| **BE-14** | **拆分判据不是行数**：文件是"一次会话读取的原子单位"；只有"零共享代码的新职责"或"连读 3+ 文件才能定位"才拆；拆前出可发现性论证 |
| **BE-15** | **开关四层接线**（涉及开关域）：端点依赖 + 前端路由 + 菜单 feature 键 + 执行路径读运行时值；缺一层即"关了不生效" |
| **BE-16** | **测试纪律**：禁零价值断言、禁跨文件复制同行为用例、禁放宽断言掩盖回归；改共享语义先出**断言反转清单**；禁墙上时钟断言并行度/性能（用栅栏探针，范式 `tests/test_edge_import_parallel.py::_ConcurrencyProbe`，#98） |
| **BE-17** | **守卫是契约**：搬动被源码守卫的代码必须同步更新守卫；源码正则守卫对注释敏感 |
| **BE-18** | **审计同事务**：审计骨架经 `request.state.audit` 在业务 handler 内 enrich，必须与业务同一事务（handler 先 commit 就合不上）；删路由要手动清 `ROUTE_MAP`（`validate_route_map` 不报过期条目） |
| **BE-19** | **凭据纪律**：Ansible 清单与自启动模块**禁止脱敏**（#10，历史事故：掩码被表格模式写回覆盖真实密码）；清单/网关凭据走行级临时注入、流 `finally` 还原，不落库不进命令行 |
| **BE-20** | **验证优先于声明**：每个守卫/探针附反向验证；提交后复验（lint-staged 会重写暂存内容，AGENTS 提交约定）；flake 必须隔离复跑定性（失败集轮换 + 隔离绿 = 波动；稳定同文件 = 回归） |

---

## 5. 五阶段工作流（每阶段末停下等批准）

### 阶段 0 · 现场盘点与基线测量（**只读**）

```bash
cd /home/qcg/panshi
git log --oneline -15 && git status -sb          # 先盘点：同一件事是否已被并行会话交付

cd backend
uv run pytest -q                                  # 全量（约 10 分钟；记录 passed/failed/耗时）
TEST_DB_BACKEND=pg uv run pytest tests/test_pg_dialect_smoke.py -q
PG_DSN=postgresql://postgres:postgres@localhost:5432/test_panshi TEST_DB_BACKEND=pg uv run pytest -q   # 仅当本轮触及迁移/dialect
uv run pytest tests/test_layering_guard.py tests/test_sse_catalog_guard.py tests/test_security_guard.py -q
```

**四项普查（缺一不可）**：

1. **claim vs code**：读最近 3 个归档 `tasks.md`，抽验 `[x]` 项在代码里是否真落地（曾出现「`[x]` 实为经 spike 决定不做」）。
2. **死端点 / 会写数据的 GET**：`grep -rn '@router.get' app/api/v1/` 逐端点找消费方（前端 `frontend/src/api/*.ts`、e2e、脚本），无消费方且实现有写远端/写库/删文件 → 列入 P0 候选。
3. **时延型断言**：`grep -rn 'perf_counter\|time.time()\|monotonic()' tests/`，逐条判断"轮询截止"还是"断言性能"；后者按 #98 改写。
4. **静态分析候选（只出候选，不据此删除）**：`vulture app`（事件钩子签名参数、`import * as` 等属已知误报，见 AGENTS #46）；判定死代码的唯一依据 = 排除定义文件后全仓引用数 0。

**另测**：最大文件/函数清单（§3.1 复测）；`except Exception` 分布与语义；`await db.commit()` 与外部 IO 的先后；同步阻塞调用点；重复块（jscpd 仅作参考）；未接入守卫的新域。

**交付**：`docs/refactoring/backend-audit-<name>-<date>.md`——逐项 `文件:行` 证据、P0–P3 分级、影响面、建议修/不修及理由。

### 阶段 1 · 方案与排期（**只出文档，不改代码**）

openspec 变更三件套（`proposal.md` / `design.md` / `tasks.md`；纯重构用 `skip_specs: true`）。每项必须写：

- 目标形态（收敛到哪个单点、删除哪些重复实现）；
- **拒绝的替代方案及理由**（防止"为什么不用 Repository/BaseService"式返工）；
- 影响文件清单、行为是否变化、双端验证命令、回滚方式、预计增删行数；
- 若涉及契约变化 → 进 §8 清单，逐条等批准。

### 阶段 2 · 逐批实施（每批单独批准）

**TDD 强制顺序**：先写失败用例（RED，含守卫）→ 最小实现（GREEN）→ 重构 → 定向回归。
每批独立提交；commit message **对照 `git diff --cached`** 写（AGENTS 提交约定，禁止凭记忆写）。

### 阶段 3 · 验证与取证

按 §9 执行，回传**命令原文 + 退出码 + 通过/失败数 + 与基线差异**。flake 必须隔离复跑定性；触及迁移/方言时必须给 PG 模式输出。

### 阶段 4 · 收口

- 更新 `AGENTS.md`（**仅当行为/约定真的变了**，并在报告里说明新增/修改了哪一条）；
- 归档 openspec 变更（`openspec archive <name> --yes`）+ `openspec validate --all` 0 error；
- 清理死代码与零消费链路（引用数 0 才删）；
- 跑全部守卫测试 + 受影响域回归；
- 提交并 push；**提交后复验**（重跑受影响用例 + 确认干净树）。

---

## 6. 审计维度（后端 20 维）

### A. 结构与一致性

| # | 维度 | 检查项 / 典型缺陷 |
|---|---|---|
| 1 | 分层与依赖方向 | api 承载过重业务；`services → api` 反向依赖；循环导入；工具函数归属错位 |
| 2 | 单一事实源 | §3.3 每个域是否只有一处实现；是否存在"同名异构"第二实现 |
| 3 | 单点声明完整性 | 声明的单点是否覆盖**全部**消费方（用 `grep` 枚举消费方，而非看声明） |
| 4 | 规模与可定位性 | 文件/函数是否"连读 3+ 文件才敢改"；重复块是否可参数化合并（不新增层） |
| 5 | 死代码与零消费 | 无引用模块/函数/配置项/ROUTE_MAP 条目；被删功能的残留链（composable→API→端点） |

### B. 正确性

| # | 维度 | 检查项 / 典型缺陷 |
|---|---|---|
| 6 | 会话/事务/并发 | IO 前未 commit 导致长事务持锁→假 401；service 自建会话→`database is locked`；并发守卫未在 finally 释放 |
| 7 | 异步纯度 | ansible-runner、clickhouse-driver、psycopg2、openpyxl、大文件 IO 是否阻塞事件循环 |
| 8 | 错误处理 | `except Exception` 吞错；内部异常伪装 401/404；英文裸异常直出；错误分类器把正常载荷当失败（#21 timeout 教训） |
| 9 | 方言可移植 | str→Integer（审计 path param）、dict→TEXT（漏 `json.dumps`）、naive UTC、PG 序列不复位、`_serialize_row`、DDL 方言门控 |
| 10 | HTTP 语义 | GET 有副作用；状态码说谎（200 带 failed）；DELETE 需要 body 的契约是否文档化（#60） |
| 11 | 时序与状态漂移 | 快照/TTL（中继 30s 兜底）、发布态推导（`updated_at > published_at`）、维护锁与 SSE 收尾 |
| 12 | 幂等性与重试 | 重复提交是否产生重复资源；SSE 重连；迁移/备份重入；`_ensure_index` 幂等 |

### C. 安全与可观测

| # | 维度 | 检查项 / 典型缺陷 |
|---|---|---|
| 13 | 鉴权/权限 | 端点鉴权覆盖、资源级门控（`require_permission`）、非 admin 逐条权限（batch_delete）、权限键双端注册 |
| 14 | 注入与外部输入 | ansible 参数/命令拼接、脚本上传落盘命名（UUID，原始名仅展示）、路径穿越、zip 内容与体积（`limits.static_zip_max_mb`） |
| 15 | 凭据与密钥 | 清单/网关口令明文例外边界（#10 #70）、JWT 密钥解析链（#20）、`.jwt_secret`、加密列、日志脱敏 |
| 16 | 审计 | ROUTE_MAP 过期条目、骨架与业务同事务、`view_credential` 类敏感操作单独记录、request_id 贯通 |
| 17 | 日志与可观测 | 级别是否恰当、是否记录可行动上下文、异常是否带堆栈、敏感值是否入日志、timeout/进度是否可诊断 |

### D. 数据与性能

| # | 维度 | 检查项 / 典型缺陷 |
|---|---|---|
| 18 | 数据生命周期 | `COLUMN_MIGRATIONS` 完整性、`migrate_direct(wait_post_copy=True)`（直调必须等后台线程，#30）、备份保留策略、归档/还原一致性、活动库切换 |
| 19 | 性能与索引 | N+1（已裁决项除外）、分页上限 `MAX_PAGE_SIZE=500`、计数端点口径、ClickHouse 限窗、高频过滤列索引 |
| 20 | 测试质量 | 重复用例、零价值断言、真实依赖 mock 假通过、双引擎覆盖缺口、时延断言、flake 定性、守卫反向验证缺失 |

---

## 7. 批次排序（低风险 → 高风险；每批单独批准）

| 批次 | 内容 | 典型工作量 |
|---|---|---|
| **B0** | 基线复测 + 四项普查（§5 阶段 0） | 约 0.5–1 天 |
| **B1** | 机械一致性：过期 ROUTE_MAP、重复常量、零消费端点/函数（引用数 0 才删）、死盘根路径 | 0.5–1 天 |
| **B2** | 单点收敛：把散落实现并入 §3.3 既有单点；**每并入一处补守卫 + 反向验证** | 1–2 天 |
| **B3** | 正确性缺陷：事务/会话、SSE 收尾、异步阻塞、方言、异常吞噬、HTTP 语义、并发守卫 | 2–4 天 |
| **B4** | 数据层：索引补齐（`_ensure_index` + `index=True`）、分页上限统一、迁移幂等、序列复位 | 1–2 天 |
| **B5** | 执行域：ansible 假成功守卫边界、ControlPath、中继两腿与快照刷新、闸门四层接线 | 2–3 天 |
| **B6** | 测试治理：去重、参数化、删零价值用例、去时延断言、补 P0 路径回归、flake 复跑策略 | 1–2 天 |
| **B7**（可选） | 巨文件治理：**先出可发现性论证**；默认结论是"不拆" | 视论证 |

**硬规则**：每批结束时系统行为与开工前逐项一致（除 §8 批准项）；不得"顺手重写"；每批独立提交、独立验证、独立汇报。

---

## 8. 契约变更清单（默认空）

格式（逐条等批准）：

`变更点 | 现状 | 目标 | 为什么必须改 | 影响（前端 / 脚本 / 文档 / e2e / 兼容期） | 回滚方式`

未列入的对外可观察变化（响应字段、状态码、文案、事件形状、时序）一律视为**回归**。

---

## 9. 验收口径（Definition of Done）

### 9.1 命令

```bash
cd backend

# 全量（每批必跑）
uv run pytest -q

# 触及 schema / 写库路径 / 方言敏感逻辑（必跑）
TEST_DB_BACKEND=pg uv run pytest tests/test_pg_dialect_smoke.py -q

# 触及迁移 / 归档 / 序列 / 索引（必跑本机 PG 全量）
PG_DSN=postgresql://postgres:postgres@localhost:5432/test_panshi TEST_DB_BACKEND=pg uv run pytest -q

# 守卫集（按 §3.4 全跑或按域挑）
uv run pytest tests/test_layering_guard.py tests/test_sse_catalog_guard.py \
             tests/test_security_guard.py tests/test_async_offloading_guard.py \
             tests/test_error_copy_guard.py tests/test_publish_candidate_single_source.py -q

# 目录级回归（示例：改动发布/中继域必须覆盖同域既有用例，不能只跑新写的）
uv run pytest -k "publish or relay or edge_sync" -q
```

### 9.2 真实链路（只读或可回滚操作）

- 健康检查：`curl -s -o /dev/null -w '%{http_code}' http://localhost:12344/health`（期望 200；服务常驻，别启停）。
- 需要真实验证 API 行为时**写成 pytest 用例**（自动隔离库），或用只读端点 + 预先取得的 token（迁移期写锁会让登录挂起，#32）。
- 破坏性入口（删除/迁移/发布）只到"确认弹窗/预检通过"为止，不做真实写操作，除非用户明确授权。

### 9.3 反向验证（强制）

每个新增守卫/探针必须附**能证伪自身**的一次性验证并在报告中给出结果：

| 类型 | 反向验证方式 |
|---|---|
| 源码守卫（正则/AST） | 临时构造或删除被守护写法 → 必红；恢复 → 必绿 |
| 并发/并行探针 | 临时串行化实现 → 探针必须报错（`BrokenBarrierError` 或峰值 < participants） |
| 迁移/索引 | 在"缺列/缺索引的旧库"上跑 → 应补上；在"已建好"的库上跑 → 不重复建 |
| 错误转译 | 构造 PG 类型错误 → 断言不再伪装 401/500 |

### 9.4 取证要求

- 命令原文 + 退出码 + passed/failed 数 + 与基线差异说明。
- flake：隔离复跑至少 3 次，给出"失败集轮换 / 隔离全绿"证据。
- 触及迁移/方言：附 PG 模式输出。
- 提交后复验：附提交后的复跑结果（lint-staged 会重写暂存文件）。

---

## 10. 汇报格式（每次回复都用这个形状）

```
## 结论
一句话：本阶段达成/未达成什么，是否建议进入下一阶段。

## 发现（P0→P3）
| # | 位置（文件:行） | 问题 | 证据 | 影响 | 建议 | 本轮是否修 |

## 决策点（一次只问一个，必须给推荐 + 理由）
D1. 问题：…｜选项 A / B / C｜推荐 A，理由：…｜等你回复后再动手。

## 证据
命令、退出码、用例数、日志/文件路径、反向验证结果。

## 下一步
```

---

## 11. 禁止事项

1. **未获批先改代码**（阶段 0/1 只读）。
2. 用"顺手重写"替代定点修改；把重构做成功能开发。
3. 新增抽象层（Repository / BaseService / 通用工厂 / 状态机库）去"统一"两处不同语义的实现。
4. 删除或弱化守卫测试、权限检查、假成功守卫、审计写入，以换取测试通过。
5. 手工编辑运行态/派生文件：`backend/data/**`、`db_config.json`、`clickhouse.yaml`、`ansible/inventory/gateways`、生成的 nginx conf（`bin/edge init` 会覆盖）。
6. 提交前不看 `git diff --cached` 就写 commit message；提交后不复验。
7. 未确认 `git status` 就假设"这个改动只有我在做"（本仓库多会话并行是常态，#71）。
8. 裸 `uv run python` 探针（会写活动库）、裸跑会调用 start/stop 脚本的测试（会杀掉常驻服务）、启停常驻开发服务。
9. 把历史设计文档的"意图"当现状依据——以**当前代码与实际运行行为**为准。
10. 用墙上时钟断言并行度/性能；用放宽阈值/自动重试掩盖 flake。
11. 未经批准引入新依赖/新工具链（ruff、mypy、celery、alembic 等）。
12. 在真实活动库上做任何手工写操作（UPDATE/DELETE/口令重置）——确需时先 SELECT 复核、写后复核影响行数，并回报（#68）。

---

## 12. 立即开始（执行方第一轮动作）

1. `git log --oneline -15 && git status -sb`——确认本轮要做的批次是否已被并行会话交付。
2. 读 `AGENTS.md` 全文（100 条）与本文 §3～§4。
3. 跑 §5 阶段 0 的全部命令，记录**实测**基线（不得引用本文数字）。
4. 做四项普查（claim vs code / 死端点与写数据 GET / 时延断言 / 静态分析候选）。
5. 复测 §3.1 规模表与热点表，标注偏差；核对 §3.3 单一事实源清单是否仍完整（有无第 N 个实现）。
6. 产出阶段 0 盘点文档 `docs/refactoring/backend-audit-<name>-<date>.md`，按 §10 汇报格式提交，然后**停下等批准**。
