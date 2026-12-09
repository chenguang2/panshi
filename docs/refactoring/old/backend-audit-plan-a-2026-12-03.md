# 后端重构阶段 0 · 现场盘点报告（2026-12-03）

> 依据：`docs/refactoring/backend-refactoring-prompt-2026-12-03.md` §12「立即开始」。
> 性质：**只读盘点**，未修改任何代码；本报告提交后**停下等批准**（阶段闸门）。
> 方法：现场命令复测 + 源码静态扫描（AST/正则）；结论均附 `文件:行` 证据。

---

## 1. 基线

### 1.1 仓库状态

- HEAD = `7e610154`（`chore(openspec): 归档 stream-wizard-lb-desc-row`），`main...origin/main` 已同步。
- 工作树仅两项既有未跟踪内容：`docs/other/prompt-2.txt`（会话前既有）、`docs/ui/tmp/`（按 AGENTS #100 不入库）。
- 近 8 提交均为**前端**变更（弹窗收口/标签收口/向导单行）；后端最近一次实质变更为 `2026-12-02` 的 fullstack-refactor-round2 / error-detail-zh 等——**本轮后端盘点不与他会话冲突**。

### 1.2 体量（实测）

| 指标 | 实测 |
|---|---|
| `backend/app` Python 文件 | **123** |
| `backend/app` 行数 | **38,290** |
| `backend/tests` 测试文件 | **211** |
| 全量测试基线 | 见 §1.3（现场复测） |

热点（>750 行，与提示词 §3.1 一致，无新增热点）：
`services/ansible_service.py` 1962 · `services/edge_import_service.py` 1543 · `services/node_task_service.py` 1450 · `config/plugin_definitions.py` 1284 · `api/v1/node_tasks.py` 1214 · `services/metrics_service.py` 1129 · `services/db_backup_service.py` 988 · `api/v1/database.py` 859 · `api/v1/cluster_ssl.py` 790 · `services/cert_generator.py` 788 · `api/v1/cluster_static_resources.py` 754。

### 1.3 测试基线

| 命令 | 结果 |
|---|---|
| `cd backend && uv run pytest -q` | **3315 passed, 11 skipped, 40 warnings in 675.05s (11:15)** |
| `PG_DSN=postgresql://postgres:postgres@localhost:5432/test_panshi TEST_DB_BACKEND=pg uv run pytest tests/test_pg_dialect_smoke.py -q` | **12 passed in 4.43s** |
| 六项守卫合跑（layering / sse_catalog / security / async_offloading / error_copy / publish_candidate_single_source） | **175 passed in 16.76s** |
| 对照 AGENTS #30（2026-12-02：3280 passed / 10:19） | +35 用例、耗时 +56s（同机负载差异；无用例变红） |

注：`TEST_DB_BACKEND=pg` 单独使用会**主动报错拒绝静默回退 SQLite**（conftest 设计，防"虚假 PG 通过"）——必须同时给 `PG_DSN`。本机 apt PG（5432）可用；docker `panshi-test-pg`（15432）当前未运行。

---

## 2. 四项普查

### 2.1 claim vs code（抽验最近归档的 `[x]` 项）

抽查 `2026-12-02-fullstack-refactor-fullplatform` 中 5 项后端声明，逐项在代码核验：

| 声明项 | 核验方式 | 结果 |
|---|---|---|
| BE-11 删 ROUTE_MAP 重复键 + `migrate-stream` 死条目 | AST/正则解析 `ROUTE_MAP` 区块 | ✅ 130 条目、**0 重复键**、无 `migrate-stream` 残留 |
| BE-17 lifespan `except Exception: pass` → `logger.warning(exc_info=True)` | 正则统计 `app/main.py` | ✅ `except…pass` 残留 **0**；`exc_info=True` **5** 处 |
| BE-02 ansible 服务模块级单例 | `grep get_ansible_runner_service` | ✅ 单例函数存在并被 5 个 api 模块绑定 |
| BE-01 流启动前 `await db.commit()` | `cluster_install.py` 中 `commit → return StreamingResponse` 相邻匹配 | ✅ **5/5** 流命中 |
| BE-08 `page_size` 上限 | 全 `Query(...)` 扫描 `le=` | ✅ **0** 处缺 `le=MAX_PAGE_SIZE` |

结论：抽验项全部真落地；本轮暂未发现「勾选却未实现」的谎报。

### 2.2 死端点 / 会写数据的 GET

- `GET` 端点总数：**142**（`@router.get` 126 处 + `global_router` 等）。
- **零消费启发式扫描**（后端路由路径 ↔ 前端 `api/*.ts`、`e2e/` 字面量匹配）：**0 条**疑似零消费 GET。
  - 局限：路径参数归一化后的模糊匹配，命中"某段出现在前端"即视为有消费；不等于逐端点确证调用方。
- **GET 写副作用**：仅 3 处 GET 会写库，且**均为审计行（设计内）**：

| 位置 | 写入 | 判定 |
|---|---|---|
| `api/v1/cluster_ssl.py` `GET /{cert_id}/key` | `log_audit(download_key)` + commit | 设计（高风险凭证查看必须留痕，docstring 明示） |
| `api/v1/relay.py` `GET /gateways/{id}/credential` | `log_audit(view_credential)` + commit | 设计（口令单查审计） |
| `api/v1/node_tasks.py` `GET /{cluster_id}/node-tasks` | 扫描命中系误报（同段后续代码含 `db.commit()`） | 无副作用 |

- 历史同类事故（`GET /edge-env/deploy/logs` 用 `env_content` 覆盖节点配置）**已删除**，无回流。

### 2.3 时延型断言

`perf_counter|time.time()|monotonic()` 共 **7 个文件**命中，逐条定性：

| 位置 | 用途 | 判定 |
|---|---|---|
| `tests/test_metrics_api.py:105,114` | `health_elapsed < 1.0` 断言事件循环未被同步 ClickHouse 查询阻塞 | ⚠ **墙钟断言**（#98 同类）——机器满载会假红；可改为确定性断言 |
| `tests/test_ansible_hard_kill.py:87,89` | `elapsed < 6` 硬杀不长时间阻塞 | ⚠ 墙钟上界（较宽松）；建议改为「进程在 timeout 内退出」的因果断言 |
| `tests/test_auth_hardening.py:57` | 登录失败窗口时间戳运算 | ✅ 非性能断言 |
| `tests/test_pg_dialect_smoke.py:42` | 生成唯一名称 | ✅ |
| `tests/test_code_review_p1.py:230` | 时间比较（待细看语义） | ✅（业务时间逻辑） |

### 2.4 静态分析（vulture 已安装并执行）

- **工具**：`vulture 2.16` 已加入 `backend/pyproject.toml` 的 `[dependency-groups] dev`（`uv add --group dev vulture`，走清华镜像；`uv.lock` 同步变更）。`uv run vulture app` 可直接执行。
- **原始输出**：`docs/refactoring/vulture-2026-12-03.txt`（**504 条**，默认 60% 置信度）。
- **误报分类**（按 AGENTS #46 判据，逐项核验：排除定义处后全仓（含 `tests/`、`frontend/src`、`frontend/e2e`）引用数 0 才算死代码）：

| 类别 | 条数 | 说明 |
|---|---|---|
| FastAPI 路由处理器（`@router.*` / `@global_router.*` / `@*_router.*`） | 142 | 装饰器注册，vulture 看不见 → 误报 |
| Pydantic `@field_validator` / `@model_validator` | 18 | 同上 |
| `@app.middleware` / `@app.exception_handler` / `@app.api_route` | 3 | 同上 |
| SQLAlchemy 事件钩子签名参数（`flush_context`、`connection_record`） | 2 | #46 已知误报 |
| 文档化运维工具（`get_db_url`，AGENTS #68 裸探针确认落点用法） | 1 | 按策略保留 |
| **真候选（无装饰器 + 全仓零引用）** | **17** | 见 §3 F10 |

- 同名函数跨文件扫描：68 组同名，逐组判定见 §3（多数为合理同名：Edge 客户端包装 / 按资源分文件的 CRUD）。

---

## 3. 发现清单

> 分级：P0 阻断/数据风险；P1 正确性缺陷（用户可感知或守卫失效）；P2 契约/一致性缺陷；P3 可维护性。

| # | 级别 | 位置 | 问题 | 证据 | 影响 | 建议 | 本轮修 |
|---|---|---|---|---|---|---|---|
| **F1** | **P1** | `api/v1/cluster_ssl.py:470-480` | `_apply_cert_chain()` 的 `try:` 同时包住 openssl 探测**与 CA 过期判定**，`except Exception: pass` 把其中 `raise HTTPException(400, "签发该证书的 CA 已过期，无法发布")` **一并吞掉** | `sed -n 470,480p` 可见 raise 位于 try 内、except 仅 pass | CA 过期守卫**从未生效**：过期 CA 仍可发布，且无任何日志；用户无从知晓 | try 只包 openssl 探测（`detect_openssl`/`get_cert_expiry` 失败→跳过检查并记 warning），`HTTPException` 必须穿透；补 RED 用例（构造过期 CA → 发布应 400） | 待批 |
| **F2** | P2 | `schemas/user.py:56` | `convert_datetime` **不追加 `Z`**；其余 10 处同名实现均追加 `'Z'` | 11 处实现对比（6 文件） | 时间序列化契约不一致：`/admin/users` 返回的 datetime 无 UTC 标记，其他资源有；当前前端靠 `parseBackendDate` 按 UTC 兼容，脚本/外部消费方会按本地时间误解析 | 统一为带 `Z`（需核对前端断言与既有 API 文案；列为契约变更 §8 项） | 待批 |
| **F3** | P2 | `schemas/{cluster,route,ssl,static_resource,stream_proxy,user}.py` | `convert_datetime` 共 **11 份**重复实现（`cluster.py` 内 6 份） | AST 扫描 | 同一语义 11 处实现 → 漏改/漂移高风险（F2 即漂移实例） | 收敛为 `app/schemas/_common.py` 单一 validator/带注解类型，11 处引用；补等价性守卫（对 6 个 schema 序列化输出做快照断言） | 待批 |
| **F4** | P2 | `api/v1/relay.py:280-283` | `gis.render_and_write(...)` 外层 `except Exception: pass` 静默吞掉**网关清单重写失败** | 代码块 | 清单写失败 → `ansible/inventory/gateways` 与库不一致 → 后续下发/跳板静默用旧清单（历史 403 类问题同源） | 至少 `logger.warning(..., exc_info=True)`；评估是否在响应里回传 `inventory_warning` 字段（契约变更） | 待批 |
| **F5** | P3 | 6 处 `except Exception: pass` | 除 F1/F4 外 4 处属 best-effort：`db_config.py:94`（密钥轮换探测）、`clickhouse_config.py:192`（disconnect）、`database.py:487`（迁移标志复位）、`cluster_install.py:203`（SSE 行 JSON 解析） | `grep -A1 except Exception` | 均可接受，但除 `db_config` 外均无日志，排障缺上下文 | 统一加 `logger.debug/warning`，不改变控制流 | 待批 |
| **F6** | P3 | `cluster_dns_proxies.py:265` / `cluster_stream_proxies.py:591` | 两个 `_restore` 前 10 行（name/load_balance/scheme/remote_addr/sni/status/targets/timeout/keepalive_pool）**逐字重复** | AST 提取对比 | 新增 StreamProxy 列时需同步改两处（AGENTS #18 已提醒"同模型双形态"） | 抽公共 `_restore_stream_proxy_common(target, cfg)`，DNS 版追加 `dns_config/checks`；**不得改变 D3 部分恢复语义**（守卫 `test_dns_proxy_rollback.py` 必须保持绿） | 待批 |
| **F7** | P3 | `tests/test_metrics_api.py:114` | `assert health_elapsed < 1.0` 墙钟断言事件循环纯度（#98 同类） | 代码 | 满载/慢机假红；掩盖真实回归 | 改确定性断言：在 `release` 尚未 set 时 `/health` 必须返回（阻塞实现会挂到 release 后） | 待批 |
| **F8** | P3 | `tests/test_ansible_hard_kill.py:89` | `elapsed < 6` 墙钟上界 | 代码 | 同上（风险较低） | 改「目标进程在 `timeout=5` 内退出」因果断言；删 elapsed 断言或放宽为仅诊断输出 | 待批 |
| **F9** | P3 | `api/v1/cluster_install.py:484` | 跨模块 import 私有函数 `from app.api.v1.cluster_edge_env import _node_route_fields` | 代码 | api 互相依赖私有实现（分层气味）；改签名牵连两文件 | 迁入 `services/relay_registry.py`（它才是路由元数据来源）或 `services/edge_sync.py` 公共函数 | 待批 |
| **F10** | P3 | 见右列（17 项） | **死代码批次**（vulture + 全仓零引用双证）：① `_register_proc`/`_unregister_proc`（`cluster_install.py:138/145`，registry 被直接操作，包装函数已死）② `NginxAction`（`cluster_nodes.py:45`）③ `client_logs` 未用赋值（`cluster_ssl.py:732`，openssl stderr 被丢弃）④ `get_task_script_path`（`config/script_upload.py:34`）⑤ `MASKED_PASSWORD`（`core/db_config.py:46`）⑥ `EXCLUDED_TABLES`（`core/db_migration.py:40`，排除表行为由显式表清单实现，常量已失效）⑦ `DbBackupTargetResponse`/`RestoreListResponse`（`schemas/db_backup.py:99/239`）⑧ `NGINX_CMD_LABEL`（`ansible_service.py:1152`）⑨ `close_client`（`clickhouse_client.py:143`）⑩ `sqlite_applicable`（`db_backup_service.py:714`）⑪ `_strip_comment`（`edge_env_limits.py:30`）⑫ `_current_inventory_text`（`inventory_service.py:323`）⑬ `candidate_config` 未用解包（`publish_preview.py:361`）⑭ `pending_expr`/`unpublished_expr`（`status_counts.py:56/60`，ORM 版在 subquery 重构后残留）⑮ 死 import `_edge_protocol`（`cluster_dns_proxies.py:31`、`cluster_stream_proxies.py:540`） | `uv run vulture app` + 逐项全仓引用数 0 | 死代码误导后续会话（以为有排除表/关闭连接等能力）；`status_counts` 双份表达式让人误读口径 | B1 一次性清理，逐项附「引用数 0」证据；`status_counts` 删除前先跑 `test_status_counts.py` 证明口径不变 | 待批 |

### 3.1 复核为「非问题」的项（避免后续重复排查）

| 项 | 结论 |
|---|---|
| `ansible_runner.run` 直调（`relay_init:95` / `relay_push:180` / `relay_sshd:188`） | **非阻塞缺陷**：三处均由同步包装函数持有，调用点经 `asyncio.to_thread`（relay_init:125 / relay_push:254 / relay_sshd:216） |
| `_call` 同名 4 处（ansible_service / relay_init / relay_push / relay_sshd） | 各为**局部闭包**，绑定不同 playbook/inventory，非复制 |
| `_restore` 同名 9 处 | 各资源字段映射不同，属按资源实现（仅 F6 的 DNS/四层前缀重复可抽） |
| `edge_client.py`（api）与 `services/edge_client.py` 同名方法 | API 层包装 vs 服务实现，分层职责不同 |
| `test_connection` 3 处 | 集群连通性 / 数据库池 / Edge 导入探测，语义不同 |
| 200 + `{"ok": false}`（clickhouse 连接测试） | 连接测试类端点的既有契约（前端消费 `ok`），非"状态码说谎"；仅登记不改 |
| 142 个 GET 中 3 个写审计行 | 设计内（凭证查看留痕） |
| service 模块零消费 | 无（36 个模块均有引用） |
| 运行态文件入库 | 无（`git ls-files backend/data backend/db_config.json backend/clickhouse.yaml` 为空） |

---

## 4. 建议批次映射

| 批次 | 纳入项 |
|---|---|
| **B1 机械一致性** | **F10（死代码 17 项清理，含 2 处死 import）**、F5（补日志）、F9（`_node_route_fields` 归位） |
| **B2 单点收敛** | F3（`convert_datetime` 收敛 + 等价性守卫）、F6（stream/dns `_restore` 公共前缀） |
| **B3 正确性** | **F1（首要）**、F4（清单渲染失败可观测） |
| **B4 契约** | F2（`user` datetime 补 `Z`，需契约批准 + 前端断言核对） |
| **B5 测试治理** | F7、F8（去墙钟断言） |
| B7 巨文件 | 本轮不纳入（判据未满足，见提示词 §3.5） |

---

## 5. 决策点（一次一个，给推荐）

**D1｜F1 修复边界**：选项 A：只把 `HTTPException` 排除在 `except` 之外（最小改动，openssl 探测失败仍静默跳过）；选项 B：A + 探测失败时记 `logger.warning` 并在发布结果里附"CA 过期检查已跳过"提示（更可观测，文案/响应字段涉及契约，需批准）。
**推荐 B**，理由：该守卫已静默失效一次，只修穿透仍会在探测失败时无痕；但若要严格行为冻结，可先落 A 再单独立项 B。

**D2｜F2 时间契约**：选项 A：`schemas/user.py` 补 `Z`（与其他 10 处一致，前端已按 UTC 解析，风险低）；选项 B：反向统一——移除全部 `Z`，交给前端 `parseBackendDate` 统一按 UTC 解析（改动面大，且外部消费方会受影响）。
**推荐 A**，理由：与既有多数派一致、影响面最小；B 属契约大变更，收益不抵风险。

**D3｜静态分析工具（已解决，2026-12-03）**：用户指示「请安装 vulture」→ 已写入 `[dependency-groups] dev`（vulture 2.16，清华镜像安装），原始扫描存 `docs/refactoring/vulture-2026-12-03.txt`。triage 结果见 §2.4 / F10：504 条 → 17 条真候选（其余为 FastAPI/校验器/事件钩子误报 + 1 个文档化运维工具）。

---

## 6. 局限与未覆盖

1. 零消费 GET 采用启发式匹配，**不是逐端点确证**；需要时可对候选清单逐条 `grep` 前端/e2e/运维脚本。
2. 函数级死代码扫描已完成（vulture 2.16，见 §2.4）；`--min-confidence 60` 下仍有 17 条真候选待 B1 清理。
3. 未跑 PG 全量（`PG_DSN=... TEST_DB_BACKEND=pg`）——本阶段无 schema 改动；进入 B2/B4 触及写库路径时必须补跑。
4. 巨文件内部结构（`ansible_service` / `edge_import_service` / `node_task_service`）未逐函数审视，留待 B7 论证（默认不拆）。
5. 未做真实链路验证（本阶段只读；破坏性入口未触碰）。

---

## 7. 下一步

1. 等 §5 三个决策点批准（D1/D2/D3）。
2. 按 §4 批次出 openspec 变更（`proposal/design/tasks`，`skip_specs: true`；B4 若走契约变更则不 skip）。
3. 按 TDD 落 B1→B2→B3（每批独立提交 + 独立取证）。

---

## 8. 实施结果（2026-12-04，openspec `backend-refactor-plan-a`）

| 批次 | 内容 | 状态 |
|---|---|---|
| **B1** | 17 项死代码删除（含 2 处死 import；另发现 `_task_procs` V3 反向索引从未接线、只有死包装读写，一并删除）；4 处 best-effort `except` 补日志；`_node_route_fields` 迁 `services/relay_registry.node_route_fields` | ✅ |
| **B2** | `app/schemas/_common.py::serialize_utc_datetime` 单一事实源，11 处 `convert_datetime` 全部改引用；新增守卫 `tests/test_schema_datetime_serialization.py`（8 例，含「禁自写 isoformat」「必须接入单点」源码断言）；`edge_sync.restore_stream_proxy_common` 抽出 DNS/四层公共恢复前缀（D3 语义不变） | ✅ |
| **B3** | **F1**：`try` 只包 openssl 探测，CA 过期 `HTTPException(400)` 穿透；探测失败/无 openssl/解析失败 → `logger.warning` + 响应可选 `warnings`（D1-B）。RED 证据：临时回退 `cluster_ssl.py` → 新用例 2 failed；恢复 → 2 passed。**F4**：网关清单渲染失败 `logger.warning(exc_info=True)`（未加响应字段，可观测由既有 `GET /relay/gateways/inventory-status` 承担） | ✅ |
| **B4** | F2/D2-A：`schemas/user.py` 经同一 helper 自动补 `Z`（与其余 10 处一致） | ✅ |
| **B5** | `test_metrics_api` 事件循环纯度改确定性判据（慢查询未 release 时 `/health` 已返回）；`test_ansible_hard_kill` 去墙钟上界，保留 5s 退出因果断言 | ✅ |

**验证证据**

| 项 | 结果 |
|---|---|
| 定向回归（`migration/backup/inventory/status_counts/preview/install/nodes/clickhouse/edge_env/relay`） | 1112 passed |
| `ssl or relay` 域 | 473 passed |
| `schema or users or auth …` 域 | 218 passed |
| 新增守卫 `test_schema_datetime_serialization` / `test_ssl_ca_expiry_guard` | 8 passed / 2 passed |
| PG 方言冒烟（`PG_DSN` + `TEST_DB_BACKEND=pg`） | 12 passed |
| `uv run vulture app --min-confidence 80` | 3 条（`flush_context`/`instances`/`connection_record`，均为 SQLAlchemy 事件签名已知误报） |
| 全量 `uv run pytest -q` 第 1 次 | 3323 passed, **2 failed**（`route/upstream publish_status` 两条 pending 推导用例） |
| 全量第 2 次（同代码、`--tb=short` 全量日志） | **3325 passed, 11 skipped, 0 failed（13:57）** |
| 失败两条隔离复跑（5 次，含 4 核 CPU 满载） | 每次 31 passed |

**结论**：第 1 次的两条失败属**顺序敏感波动**（同代码复跑全绿、隔离+满载全绿），按 AGENTS #58 判据定性为 flake；已记录观察，不属本批回归。若后续再复现，按「会话内数据串扰 / pending 推导时间戳边界」方向单独立项。

**F 项收口**：F1 ✅ 修复（含守卫）；F2 ✅（B4）；F3 ✅（单点 + 守卫）；F4 ✅（日志；响应字段有意不加）；F5 ✅；F6 ✅；F7 ✅；F8 ✅；F9 ✅；F10 ✅（17 项）。

