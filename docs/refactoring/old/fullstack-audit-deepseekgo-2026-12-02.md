# 全平台重构 · 阶段 0 二次独立复核（deepseekgo）

> 归属：`docs/refactoring/`（AGENTS 关键约定 #12）。主控提示词：`fullstack-refactoring-prompt-2026-12-01.md`。
> 复核日期：2026-12-02（第二轮，执行方 deepseekgo）。参数：`REFACTOR_SCOPE=全平台` ｜ `BEHAVIOR_POLICY=行为冻结` ｜ `BATCH_LIMIT=2`。
> 现场：HEAD `7aa9b731`，与 `origin/main` 同步，工作树仅 `docs/other/prompt-2.txt`（用户自维护台账，未跟踪改动）。
> 只读声明：本阶段**零代码改动**；仓库内唯一新增文件即本文档。
> 证据日志：`/tmp/opencode/r2-backend-pytest.log`、`/tmp/opencode/r2-fe-vitest.log`（会话级临时目录，数字已抄录进本文）。

---

## 0. 前置发现（必读）

**第一轮全平台重构已于 2026-12-02 完整交付并归档**，本文件不是重复劳动，而是**第二轮的独立复核基线**：

| 项目 | 状态 |
|---|---|
| 一轮阶段 0 审计 | `docs/refactoring/fullstack-audit-2026-12-02.md`（289 行，28 维、49 项发现） |
| 一轮 openspec 变更 | `openspec/changes/archive/2026-12-02-fullstack-refactor-fullplatform/`（tasks 全勾） |
| 一轮实施提交 | `27194e2a`(B1) → `3e2adedf`(B3) → `78d53676`(B5) → `0ed98bac`(B2) → `ba5dffa5`(契约候选) → `ef324e51`(阶段 4 收口) → `31bae3af`(XL-06) → `7aa9b731`(归档) |
| 一轮 AGENTS 同步 | #30/#45/#91 已修，新增 #95（DNS 配置与中继标注类型单点） |

因此本轮阶段 0 的**增量价值**只有三件，本文件也只做这三件：

1. **现状基线**：重构后的真实测试/类型/构建数字（一轮的数字是重构前的）。
2. **关闭核验**：逐条核对一轮 49 项发现的落地状态（含「声称修了但没修」的识别）。
3. **新发现**：换个视角重扫一轮未覆盖的面（索引、全量拉取守卫覆盖面、单点声明的完整性、热加载不对称等）。

---

## 1. 基线测量（命令 + 退出码 + 结果）

| # | 命令 | 退出码 | 结果 | 对照一轮基线 |
|---|---|---|---|---|
| B1 | `cd backend && uv run pytest -q` | 0 | **3280 passed, 11 skipped, 41 warnings, 619.55s（10:19）** | 3221 passed（+59 用例，0 failed 持平，耗时 −7s） |
| B2 | `PG_DSN=postgresql://postgres:postgres@localhost:5432/test_panshi TEST_DB_BACKEND=pg uv run pytest tests/test_pg_dialect_smoke.py -q` | 0 | **12 passed, 20 warnings, 5.53s** | 12 passed（持平） |
| B3 | `cd frontend && npx vue-tsc -b` | 0 | **0 error** | 0 error（持平） |
| B4 | `cd frontend && npx vitest run --maxWorkers=4` | 见 §1.1 | 见 §1.1 | 3625 passed / 5 failed（3 稳定红已修） |
| B5 | `cd frontend && npm run build` | 见 §1.1 | 见 §1.1 | ✓ built in 4.63s |

### 1.1 前端基线

- **B4 `npx vitest run --maxWorkers=4`：exit 0，250 文件 / 3640 用例全绿，75.46s**。对照一轮基线（3625 passed / 5 failed，其中 3 条稳定红）—— **稳定红已随 FE-19 修复消失，本轮无 flake**。
- **B5 `npm run build`：exit 0，✓ built in 3.69s**；唯一告警为 chunk 体积（>1600 kB），见 R2-08。

### 1.2 环境

- 常驻服务全程未动：`backend:12344 /health` = 200，`frontend:12345` = 200。
- Python 3.11.15 ｜ Node v24.22.1 ｜ vitest 4.1.7（本仓 `node_modules/.bin`）｜ vite ^8.0.10 ｜ vue-tsc ^3.2.7 ｜ @playwright/test ^1.62.1 ｜ 16 核。
- 注：`npx vitest --version` 会拉到非本仓副本（报 5.1.2），**版本以 `./node_modules/.bin/vitest --version` 为准**。
- 后端全量耗时 10:19，与一轮同量级（套件 3280 用例），**阶段 2 仍应以定向回归为主、全量收口为辅**。

---

## 2. 规模复测与偏差

### 2.1 后端（逐层 文件数 / 行数）

| 层 | 一轮审计 | 本轮复测 | 偏差 |
|---|---|---|---|
| `app/api/v1` | 41 / 14,554 | 41 / 14,586 | +32（BE-01 五处 commit、BE-12/08 等） |
| `app/services` | 35 / 16,566 | 35 / 16,615 | +49（BE-02 单例、BE-03 批量探测） |
| `app/core` | 11 / 2,456 | 11 / 2,454 | −2（BE-11 删重复键/死条目、BE-17 日志化） |
| `app/schemas` | 15 / 2,168 | 15 / 2,156 | −12（BE-03 校验器去 openssl） |
| `app/config` | 3 / 1,327 | 3 / 1,327 | 0 |
| `app/models` | 12 / 740 | 12 / 740 | 0 |
| `app/utils` | 3 / 128 | 3 / 128 | 0 |
| **合计** | 122 / 38,202 | **122 / 38,269** | **+67** |

热点（行数）：`ansible_service` 1962（+13）、`edge_import_service` 1543（+35）、`node_task_service` 1450（+1）、`plugin_definitions` 1284（=）、`node_tasks.py` 1214（+2）、`metrics_service` 1129（=）、`db_backup_service` 988（=）、`database.py` 859（=）、`cluster_ssl` 790（+9）、`cert_generator` 788（=）、`cluster_static_resources` 754（=）、`edge_client` 751（=）。

粗粒度信号：`except Exception` **135**（一轮 134，+1）；`asyncio.to_thread` **56**（一轮 50，+6 = BE-03/04/05 落地）；`await db.commit()` **138**（一轮 133，+5 = BE-01 落地）。三者与一轮修复项一一对应，无额外漂移。

测试：`backend/tests` **210 文件 / 57,419 行**（一轮 205 / 56,821；+5 文件、+598 行，对应 B3/B5 新增用例）。

### 2.2 前端（口径说明：本轮为「源码不含测试」）

> 一轮审计把 `*.test.ts` 计入各目录，本轮按「源码 / 测试分离」统计，**两表不可逐格相减**。

| 目录 | 文件 | 行数 |
|---|---|---|
| `src/views` | 37 | 42,148 |
| `src/components` | 84 | 33,124 |
| `src/composables` | 33 | 6,252 |
| `src/utils` | 42 | 4,223 |
| `src/api` | 22 | 1,878 |
| `src/stores` | 5 | 804 |
| `src/types` | 6 | 1,049 |
| `src/config` | 4 | 704 |
| `src/router` | 3 | 464 |
| **源码合计** | **240** | **90,824** |
| `src/style.css`（单点） | 1 | 4,478 |
| 组件单测 `*.test.ts` | 249 | 67,035 |
| e2e `*.spec.ts` | 31 | — |

热点（源码）：`RelayGateways.vue` 3190、`EdgeClient.vue` 3138（+4）、`NodeTaskCenter.vue` 2988、`DbBackupCard.vue` 2682、`NodeList.vue` 1918、`StreamProxyFormWizard.vue` 1873、`Tools.vue` 1855、`CentralList.vue` 1761、`DbBackupRestoreWizard.vue` 1649、`EdgeAutostart.vue` 1622、`UserList.vue` 1521、`useClusterUtils.ts` **1479**。

类型逃逸：生产代码 `as any` **0**（全仓仅 2 处命中，均在注释文本内）、`@ts-ignore`/`@ts-expect-error` **0**。

---

## 3. 一轮发现的关闭核验（逐条，证据取自现码）

### 3.1 已确认关闭（28 项）

| ID | 一轮问题 | 现码证据 |
|---|---|---|
| BE-01 | cluster_install SSE 流/取消缺 IO 前 commit | `cluster_install.py` 6 处 `await db.commit()`：354、371、471、526、542、559，注释均标「#29 释放写锁」 |
| BE-02 | 5 个 AnsibleRunnerService 实例信号量分裂 | `get_ansible_runner_service()` 单例（`ansible_service.py:1835`）；5 个 api 模块绑定同一实例（`cluster_edge_env:40`、`cluster_install:40`、`cluster_nodes:73`、`edge_autostart:36`、`cluster_stream_proxies:35`）；守卫 `tests/test_ansible_service.py:1413-1436` |
| BE-03 | openssl 子进程在 loop 内 | `edge_import_service.py:652-677` 批量 `asyncio.to_thread(_detect)`；`schemas/ssl.py` 已无 openssl 调用 |
| BE-04 | openpyxl 在 loop 内 | `cluster_export.py:374` `await asyncio.to_thread(_build_workbook, data)` |
| BE-05 | 审计导出 xlsx/CSV 构建在 loop 内 | `system.py:397,445,455` 三处 to_thread |
| BE-07 | `_no_edge_http` autouse 不存在 | `tests/conftest.py:735` 会话级 autouse（缝隙=httpx 传输层，见 AGENTS #30 补充） |
| BE-08 | 5 端点 page_size 无上限 | 全仓 `le=MAX_PAGE_SIZE` 共 22 处（含 clusters/upstreams/nodes） |
| BE-09 | 备份 created_at 本地时间 | `cluster_backup.py:144` `datetime.utcnow().isoformat()` |
| BE-10 | 上传脚本 uploaded_at 本地时间 | `node_tasks.py:164` `datetime.fromtimestamp(..., tz=timezone.utc)` |
| BE-11 | ROUTE_MAP 重复键 | AST 核验：130 条键、**无重复** |
| BE-12 | ssl preview 误记 create 审计 | `audit_hook.py:46` SKIP_PATHS 已含 `/clusters/{cluster_id}/ssl/preview` |
| BE-13 | 安全采样缺口 | `UNAUTHENTICATED_SAMPLES` **102 条**（一轮 82，+20） |
| BE-17 | lifespan `except: pass` 静默 | `main.py:91,101,107` 均 `logger.warning(..., exc_info=True)` |
| BE-20 | `assert callable` 零价值用例 | `tests/test_code_review_p2.py` 已无该断言 |
| FE-01~05 | 生产 `as any` ×7 | 生产代码 **0**（仅 2 处注释命中），`@ts-ignore` 0 |
| FE-06 | ClickHouseConfig scoped 重定义 `.link-btn` | `ClickHouseConfig.vue` 已无 `.link-btn` 定义 |
| FE-07 | `utils/export.ts` 整文件死代码 | 文件已删除 |
| FE-08/09/10/11/12 | 6 个死 API 导出 + 死常量/类型/e2e 导出 + 仅内部使用组 | `needsCardPaging`、`interceptBatchDelete` 全仓 0 命中；`UpstreamTarget` 已去 export |
| FE-14 | AGENTS #91「16 张」 | AGENTS 现文「31 页」，实测 `proposal-c/*.html` = **31** |
| FE-19 | vitest 基线稳定红（SslGenerateDialog） | `SslGenerateDialog.vue:412` `props.clusters?.find(...)`；本轮 vitest 基线见 §1.1 |
| XL-01 | `central_management` 前端可授、后端 0 门控 | 键已删（`AppSidebar.vue:250` 注释说明），统一管理面并入 `clusters` |
| XL-02 | types Route/Node 缺后端实发字段 | `types/index.ts` 已补 `upstream_name`(156)/`cluster_name`(158)/`plugin_config_ids`(162)/`in_inventory`(105)/`autostart_*`(92-103) |
| XL-04 | dns_config 解析三页各写一份 | 三页已接 `@/utils/dnsConfig`（StreamProxyList:335/597/601、DnsUdpProxyList:302、StreamProxyViewDrawer:159/199/208）+ 守卫 `dnsConfigParseSingleSource.source.test.ts` |
| XL-05 | `useColumnConfig` 泛型推断限制导致 cast | 随 FE-01 一并消除，生产已无对应 `as any` |
| XL-06 | 28 处 `detail=str(e)` 英文裸异常 | 现存 19 处 `detail=str(e)`，**全部**包装中文化领域异常：`cert_generator` RuntimeError 均为「…失败（openssl）：…（下一步：…）」、迁移校验 `ValueError("源数据库与目标数据库不能相同")`、`RelayInitError/RelayPushError` 中文。英文裸异常直出已消灭 |
| XL-07 | 空权限分支缺 upstream_count → 页头 undefined | `RouteList.vue:588` 本地类型可选 + `:578` `== null ? [] : [...]` 容错 |
| XL-08 | route/relay_via 5+ 处内联重复声明 | 单点 `types/relay.ts:8` `RelayRouteMeta`，消费方 EdgeClient/EdgeEnv/api/edgeEnv/api/edgeImport 均 import |

### 3.2 明确保留 / 未修（一轮已登记，非回归）

| ID | 状态 | 现码证据 |
|---|---|---|
| BE-06 | **经 spike 决定不动**（非缺陷，但勾选语义存疑 → R2-07） | `cluster_edge_env.py:344-363` 仍「流腿 + generic_run 腿」各跑一次；归档 tasks.md:65 附录说明「离线等价重建不可靠，需改 playbook 事件形态，另立变更」 |
| BE-14 | 部分未修 | `services/batch_delete.py:75,89` 仍 `from app.api.v1.cluster_static_resources import BASE_STORAGE_DIR` |
| BE-15 | 保留（文档化镜像） | `publish_preview` 与 `diff_edge_payload` 的双份叶子 diff 未收编 |
| BE-16 | 有意保留（合理兜底） | `cluster_edge_env.py:229-233` 内联 no-hosts 检测 |
| BE-18 | 未修 | `clusters.py:454`、`cluster_nodes.py:126` 仍 `datetime.now(timezone.utc).isoformat()`（aware，与全库 naive 分裂） |
| BE-19 | 未修（规模可忽略） | `edge_client.py:115-117` 每节点单查 Cluster（N+1） |
| BE-21 | 判定不收敛 | tasks 4.2：jscpd 实测 7 文件族内重复 363 行/16.18%，语义差异非克隆 |
| FE-13 | 另立 | 63 个未用导出类型（api 契约留档），未批量删 |
| FE-15/16/17 | 登记不动 | 表单校验双模式、内联壳 a11y、测试文件内部重复 |
| XL-09 | 未闭环 | SSE 双形态词表仍无单点登记（AGENTS #45 已注明「登记项」） |
| XL-10 | 未修（行为冻结） | `EdgeAutostart.vue:998` `n.in_inventory ?? false`（未知当「不在清单」） |

**核验结论**：一轮 49 项发现中，**28 项确认关闭、11 项登记保留、1 项（BE-06）为「决定不做」**，未发现「声称修了但代码没动」的假修复。

---

## 4. 本轮新发现（编号 R2-*）

| ID | P | 端 | 位置 | 问题 | 证据 | 建议 | 风险 |
|---|---|---|---|---|---|---|---|
| R2-01 | **P2** | 前端 | 见下 | 内联单页拉 `/clusters/{id}/nodes` 共 **13 处，其中 10 处不带分页参数**（后端默认 `page_size=20`）。**其中 5 处直接喂删除确认弹窗的节点清单**（与 #216 守卫当初针对的 scenario 同类） | 删除链路：`StaticResourceList:910`、`DnsQueryList:679`、`ServerCertList:516`、`StreamProxyList:652`、`DnsUdpProxyList:483`（均 `api.get(.../nodes)` 无 params，结果传 `showDeleteConfirm({nodes})`）。下拉/对比：`EdgeClient:1785,2886,2906`、`ConfigDiff:253`。其余：`NodeTaskCenter:2423` 100 条；`EdgeEnv:547`、`StreamProxyFormWizard:949,1479` 用 `PAGE_SIZE_DROPDOWN=500` | 5 处删除链路改 `fetchAllClusterNodes`；3 处下拉可一并改（3 节点下等价 1 次请求）；守卫 `clusterNodesFullFetch.source.test.ts` 扩到 `views/ + components/` 并**匹配无 params 的 `/nodes` 调用** | **中**：集群 >20 节点时删除弹窗静默漏节点（用户选了「全选节点」也删不到被截断的那些）；当前 ≤3 节点/集群，属潜伏正确性问题 |
| R2-02 | P3 | 前端 | `components/DnsQueryFormModal.vue:601-634` | 本地定义 `parseDnsConfig(config: string)`，与单点 `utils/dnsConfig.parseDnsConfig` **同名不同义**；这是第 4 个 dns hosts 解析点，未纳入单点与守卫 | 本函数自做 `JSON.parse` + `parsed.hosts` 映射成表单行；守卫 `dnsConfigParseSingleSource.source.test.ts` 只覆盖 3 个显示消费方（正则还只匹配 `JSON.parse(...dns_config)` 字面） | 本地函数改名（如 `hydrateDomainsFromConfig`）+ 把 hosts 解析委托单点；守卫扩到全仓 | 低 |
| R2-03 | P3 | 后端 | `models/*.py`、`system.py`、`node_tasks.py` | **索引缺口**：14 个 `cluster_id` 列（cluster/routes/upstreams/nodes/ssl/static_resource/stream_proxy/autostart/edge_import/user_cluster…）**均无 `index=True`**；`install_task` 的 `cluster_id`/`status`/`created_at`、`sys_audit_log` 的 `action`/`resource`/`created_at`/`user_id` 亦无索引 | 全仓 67 处 `where(... cluster_id == ...)`；审计导出上限 5 万行（`system.py:390`）、按时间归档删除（`:436`）；SQLite/PG 均不自动为 FK 建索引 | 给高频列加 `index=True` + 走 `migrate.py` 索引 DDL（存量库需迁移），合入前跑 PG 冒烟 | 中低（数据量小，收益主要在 `install_task`/`sys_audit_log` 增长后） |
| R2-04 | P3 | 双端 | `ansible_service.py:1308` ↔ `stores/features.ts:129` | `concurrency.max_playbooks` **热加载不对称**：后端信号量在单例构造时读一次（代码注释已声明），前端 `concurrencyOf()` 调用时读 | 后端口径固定，前端改完 features.yaml 即时生效 → 不重启时前端放行 N 个并发、后端仍按旧值排队 | 在 `features.yaml` 的 `concurrency` 注释里显式写明「max_playbooks 需重启生效」，或后端改为按次读取重建信号量 | 零（仅语义预期） |
| R2-05 | P3 | 前端 | 7 处 | 执行日志时间戳 `new Date().toLocaleTimeString()` 直出，随浏览器 locale（可能 12 小时制/`AM`），与全站 `format.ts` 口径不一致 | `EdgeAutostart.vue:1076,1140`、`NodeList.vue:1336`、`useProgressModal.ts:23`、`useClusterNodes.ts:93`、`useClusterUtils.ts:905,1074` | 抽 `formatClock(now)` 进 `utils/format.ts`（HH:mm:ss 固定 24 制），7 处替换 | 零（非后端时间，不违反 #26） |
| R2-06 | 观察 | 前端 | `composables/useClusterUtils.ts` | **1479 行**，距 AGENTS #11 的「~1500 行」重启拆分触发线仅 21 行 | `wc -l` 实测 | 无需动作；若本轮再往该文件加逻辑，先按 #11 判据复核 | — |
| R2-07 | P3 | 流程 | 归档 `tasks.md` | 勾选语义混用：`[x]` 同时表示「已实施」与「决定不做」 | `4.3 BE-06…双跑消除` 打勾但代码未改（附录说明不动）；`4.4 B4 巨文件治理` 打勾但内容为「本批为空」 | 归档约定补一条：未实施项用 `[-] 决定不做：原因`，避免归档后误读 | 零 |
| R2-08 | 观察 | 前端构建 | `dist/assets/*` | 构建告警「chunk > 1600 kB」：最大块为 Monaco worker（`ts.worker` 6.6M、`editor.api2` 3.5M、`css.worker` 1.1M、`html.worker` 703K），另有 `vendor-antd` 1.4M、`PluginEditorDrawer` 1019K；产物总量 19M | `npm run build` 输出 + `ls -lhS dist/assets/*.js` | 现状是 Worker/懒加载形态（首屏不拉），**非缺陷**；若在意可按编辑器实际语言裁剪 worker，登记即可 | — |

---

## 5. 文档漂移（AGENTS.md 元规则：以代码为准）

| # | 条目 | 文档说 | 实际 |
|---|---|---|---|
| DOC-1 | #5 | 生产代码 `as any` 已清零 | **成立**（本轮复核 0 处，仅注释命中） |
| DOC-2 | #30 | 「全量 1622 passed / 3:19」 | 历史基线，现 **3280 passed / 10:19**；建议标注为「2026-09-17 基线」以免被当作现值 |
| DOC-3 | #30 | `_no_edge_http` autouse | **成立**（conftest:735），且已注明缝隙=httpx 传输层 |
| DOC-4 | #45 | SSE 已收敛；词表无单点登记（XL-09） | **成立**，XL-09 仍未闭环 |
| DOC-5 | #91 | proposal-c 31 页 | **成立**（实测 31 个 html）；`index.html` 链接计数 33（含 2 个非页面链接），不影响结论 |

---

## 6. 待办合并（若开第二轮，这里是唯一入口）

**A. 一轮保留项（已在册，按价值排序）**：BE-14（service→api 反向依赖）> BE-18（aware/naive 分裂）> XL-10（in_inventory 未知语义）> XL-09（SSE 词表单点）> BE-19（N+1）> BE-15（diff 镜像）> FE-13（63 个未用导出类型）。

**B. 本轮新增**：R2-01（全量拉取守卫扩围）> R2-03（索引）> R2-02（同名解析函数）> R2-04（热加载不对称）> R2-05（日志时钟）> R2-07（勾选语义）> R2-06（行数观察）/ R2-08（chunk 观察）。

**优先级建议**：R2-01 与 R2-02 是纯前端守卫/重命名（零行为变化、可当 B2 尾巴一次做完）；R2-03 触及迁移与 DDL，须单独一批并跑 PG 冒烟；R2-04/R2-05/R2-07 属文档与文案级；A 组里 BE-14/BE-18 是唯二还带结构性的后端项。

**不建议本轮动**：BE-06（需改 playbook 事件形态）、B4 巨文件（两条 lane 均判判据不满足）、FE-15/16/17（行为冻结/另立）。

---

## 7. 决策点（停下等批准）

- **D1（主门）**：是否开第二轮重构？若开，范围按 §6 的「R2-01 + R2-02（B2 尾巴）」起步，还是直接进 R2-03（索引，含迁移）？
- **D2**：R2-03 索引是否需要做「存量库迁移」？只在新库建索引（`create_all` 新表生效）与给老库补 DDL 是两种成本，冻结期默认倾向仅在 `migrate.py` 补幂等索引 DDL。
- **D3**：R2-01 的守卫扩围是否接受「扫 components/ + 禁止无 params 的 `/nodes` 调用」这一更严格口径（会一次暴露 10 处待改）。

---

## 8. 证据清单

- 基线日志：`/tmp/opencode/r2-backend-pytest.log`（3280 passed）、`/tmp/opencode/r2-fe-vitest.log`
- 命令原文与退出码见 §1；PG 冒烟 12 passed / 5.53s；`npx vue-tsc -b` 0 error
- 关闭核验取证：`grep -rn 'await db.commit()' app/api/v1/cluster_install.py`、`grep -rn 'get_ansible_runner_service' app`、AST 核验 ROUTE_MAP 130 键无重复、`grep -rn 'le=MAX_PAGE_SIZE' app/api/v1 | wc -l`=22、conftest:735、`UNAUTHENTICATED_SAMPLES`=102（ast 计数）、`detail=str(e)` 19 处逐条看文案
- 新发现取证：`grep -rn 'api\.get[^)]*/nodes`' src`、`DnsQueryFormModal.vue:601`、`grep -rn 'cluster_id = Column' app/models`、`features.yaml:70-72` + `features.ts:129`
- 服务健康：backend 12344 / frontend 12345 全程 200，未启停
---

## 10. 第二轮落地状态（2026-12-02，openspec `fullstack-refactor-round2`）

用户对 §7 决策点答复「都按你的推荐做」后，按批 A → 批 B → 批 C 落地：

| 项 | 状态 | 落点 |
|---|---|---|
| R2-01 节点清单截断 | ✅ 已修 | 13 处内联拉取全部改 `fetchAllClusterNodes`（5 删除链路 + 3 下拉 + NodeTaskCenter + EdgeEnv + StreamProxyFormWizard ×2）；守卫改为**扫描 `src/views/` + `src/components/` 全量、无白名单** |
| R2-02 同名 parseDnsConfig | ✅ 已修 | `DnsQueryFormModal` 本地函数改 `hydrateDomainsFromConfig`；守卫扩为「除 `utils/dnsConfig.ts` 外禁止同名定义」 |
| R2-05 日志时钟 | ✅ 已修 | `utils/format.ts` 增 `formatClock()`（HH:mm:ss 不依赖 locale），7 处替换 + 3 条单测 |
| BE-14 service→api 反向依赖 | ✅ 已修 | 常量迁 `services/static_storage.py`，路由与服务按模块属性动态读取（测试 monkeypatch 单点仍生效）；守卫 `tests/test_layering_guard.py`（含 AST 反向验证） |
| BE-18 aware/naive 分裂 | ✅ 已修 | `clusters.py:454`、`cluster_nodes.py:126` 改 `datetime.utcnow().isoformat()` |
| R2-03 索引缺口 | ✅ 已修 | 10 个索引（6 个 `cluster_id` + `install_task(cluster_id/status)` + `sys_audit_log(created_at/action)`）：模型 `index=True` + `migrate._ensure_index` 幂等补建；守卫 `tests/test_index_coverage.py`（模型层 / 存量迁移层 / 幂等不双建） |
| R2-04 热加载不对称 | ✅ 文档化 | `features.yaml` 的 `concurrency` 段注明 `max_playbooks` 需重启、`batch_action` 即时生效（未改代码：动态重建信号量会致在飞任务计数不一致） |
| R2-07 勾选语义 | ✅ 约定化 | AGENTS #53 补「`[-]` = 决定不做」 |
| DOC-1 AGENTS #30 旧基线 | ✅ 已标注 | 1622/3:19 标为 2026-09-17 历史基线，现值 3280/10:19 |
| 新增约定 | ✅ | AGENTS #96（节点清单必须走 `fetchAllClusterNodes`）、#26 补 `formatClock()` |
| XL-10 `in_inventory` | ✅ 已修（`refactor-hygiene-two`） | 兜底 `?? false` → `?? true`（未知不禁用；真不在清单由后端 POST 返回中文 400），新增 `EdgeAutostartInventoryPrecheck.test.ts` 两用例 |
| XL-09 SSE 词表单点 | ✅ 已登记（只登记不改运行代码） | `docs/design/sse-event-catalog.md` 逐流登记 14 条（端点/形状/词表/消费方/终态）+ 守卫 `tests/test_sse_catalog_guard.py`（AST 双向比对）；形状统一明确不做，见 AGENTS #97 |

真机冒烟（`localhost:12345`，只开弹窗不提交）：静态资源 / DNS 代理路由 / 四层代理 / DNS UDP 代理 / SSL 服务器证书 5 个删除确认弹窗均正常渲染节点清单，实际请求为 `/clusters/{id}/nodes?page=1&page_size=500`（新分页路径），全程未触发写操作。
