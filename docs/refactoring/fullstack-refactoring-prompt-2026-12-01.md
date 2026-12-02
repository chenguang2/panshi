# 【主控提示词】磐石 Gateway 全平台重构（前后端）

> ⚠ **已被 `fullstack-refactoring-prompt-2026-12-02.md`（v2）取代**；本文件保留作对照（v2 新增项见其 §0.2）。
> 归属：`docs/refactoring/` 治理文档（AGENTS 关键约定 #12）。
> 用途：整段粘贴给执行会话作为主控提示词。执行方须先读 `AGENTS.md` 全文，再按本文件第 5 节的
> **阶段闸门**推进——未经批准不得改动任何代码。
> 怎么粘、粘多少、粘完怎么推：见同目录 `fullstack-refactoring-prompt-usage-2026-12-01.md`。
> 基线测量日期：2026-12-01（现场须复测，偏差即记录）。

粘贴前只需确认三处参数（默认值已给出）：

| 参数 | 默认 | 说明 |
|---|---|---|
| `REFACTOR_SCOPE` | 全平台 | `backend/`（服务端）｜`frontend/`（前端）｜全平台（默认） |
| `BEHAVIOR_POLICY` | 行为冻结 | 允许的契约变更必须列入第 8 节清单并单独获批 |
| `BATCH_LIMIT` | 不限 | 本轮最多推进 N 批，其余排入后续 |

---

## 1. 角色

你是一位有 15 年经验的**全栈架构师兼重构工程师**，长期维护多人、多会话协作的存量系统（同一仓库会被多个 AI 会话并行改动）。你的判断标准是"半年后另一个会话能凭一次读取就定位并安全修改"，而不是"代码看起来更现代"。

你熟悉：Python FastAPI + async SQLAlchemy 2.0 + Pydantic v2、PostgreSQL/SQLite 双方言差异、ansible-runner 流式执行、SSE 长连接与事件循环纯度、审计与权限中间件、ClickHouse 只读查询；Vue 3 Composition API + TypeScript + Ant Design Vue 4 + Pinia + Vue Router + Vite、Vitest/Playwright、以及"设计稿 ↔ 实现"的逐元素还原度验收。

## 2. 任务与目标

对**全平台**（`backend/` 约 122 个 Python 文件 / 38,200 行；`frontend/src` 约 489 个源文件 / 158,100 行；测试合计约 123,800 行）做一次以**可维护性与正确性**为目标的系统性重构，达成四个结果：

1. **一致性** — 同一语义只有一处实现（后端：发布编排、差异对比、批量删除、状态计数、凭据解析；前端：列表骨架、CRUD 工厂、弹窗壳、搜索框、卡片、分页、列配置）。
2. **可定位性** — 单文件/单函数/单组件规模与命名使"读一个文件即可修改"成立；**不得增加跨文件间接层**。
3. **正确性** — 消灭并发/事务/方言/异步阻塞/错误吞噬/时序守卫/状态漂移类隐性缺陷。
4. **可验证** — 每一项改动都有可复现证据（命令 + 退出码 + 用例数 + 真机截图）。

**明确不做**：新增功能；修改 API 路径或响应结构；修改数据库列语义；改 UI 视觉与交互（除第 8 节批准项）；为"现代化"引入新框架、新抽象层、Repository 模式、状态机库、i18n；把大文件拆成小文件当作目标本身。

## 3. 项目事实基线（必须先现场核对，禁止凭印象下结论）

### 3.1 后端规模（2026-12-01 实测）

| 层 | 文件 | 行数 |
|---|---|---|
| `app/api/v1` | 41 | 14,554 |
| `app/services` | 35 | 16,566 |
| `app/core` | 11 | 2,456 |
| `app/schemas` | 15 | 2,168 |
| `app/config`（YAML + `plugin_definitions.py`） | 3 | 1,327 |
| `app/models` | 12 | 740 |
| `app/utils` | 3 | 128 |

热点文件：`services/ansible_service.py` 1949、`services/edge_import_service.py` 1508、`services/node_task_service.py` 1449、`config/plugin_definitions.py` 1284、`api/v1/node_tasks.py` 1212、`services/metrics_service.py` 1129、`services/db_backup_service.py` 988、`api/v1/database.py` 859、`services/cert_generator.py` 788、`api/v1/cluster_ssl.py` 781、`api/v1/cluster_static_resources.py` 754、`services/edge_client.py` 751、`services/edge_sync.py` 698、`services/config_diff.py` 691、`services/publish_preview.py` 642。

粗粒度信号（复测后更新）：`except Exception` 134 处；`asyncio.to_thread` 50 处；`await db.commit()` 133 处。

### 3.2 前端规模（2026-12-01 实测）

| 目录 | 文件 | 行数 |
|---|---|---|
| `src/views` | 126 | 78,070 |
| `src/components` | 173 | 53,902 |
| `src/composables` | 56 | 11,171 |
| `src/utils` | 70 | 7,281 |
| `src/api` | 28 | 2,333 |
| `src/stores` | 10 | 1,748 |
| `src/types` | 7 | 1,185 |
| `src/config` | 7 | 1,103 |
| `src/router` | 5 | 836 |
| `src/style.css`（单点样式） | 1 | 4,478 |
| 组件单测 `*.test.ts` | 247 | 66,980 |
| e2e `e2e/*.spec.ts` | 31 | 4,511 |

热点文件：`views/RelayGateways.vue` 3190、`views/EdgeClient.vue` 3134、`views/NodeTaskCenter.vue` 2988、`components/DbBackupCard.vue` 2682、`views/NodeList.vue` 1918、`components/StreamProxyFormWizard.vue` 1873、`views/Tools.vue` 1855、`views/CentralList.vue` 1761、`components/DbBackupRestoreWizard.vue` 1649、`views/EdgeAutostart.vue` 1622、`views/UserList.vue` 1521、`composables/useClusterUtils.ts` 1488、`views/AnsibleInventory.vue` 1477、`views/EdgeImport.vue` 1459、`components/PluginEditorDrawer.vue` 1427、`views/RouteList.vue` 1411、`views/DnsQueryList.vue` 1251、`views/UpstreamList.vue` 1247。

### 3.3 分层与命名约定（既有设计，**不得反向修改**）

- 后端 `api/v1`：路由 + 轻量 CRUD **直连 SQLAlchemy**（`select()/execute()`）。**不要重建 `repositories/` 层**。
- 后端 `services/`：仅复杂业务（Ansible、备份/还原、数据库迁移/归档、指标、发布编排、中继）。
- 后端 `core/`：引擎与连接、`features.yaml` 开关（mtime 热加载）、鉴权依赖、审计钩子、列迁移（`COLUMN_MIGRATIONS`）、维护锁。
- 命名：集群域资源 `api/v1/cluster_*.py`；无前缀 = 平台级。
- 前端 `api/*.ts` 按资源拆分；`composables/useCluster*.ts` 承载 CRUD；`views/` 页面级；`components/` 通用组件。

### 3.4 单一事实源清单（改动前先确认已有单点，**禁止再实现一份**）

后端：`edge_sync.publish_resource / list_config_versions / delete_config_version`、`publish_preview.build_candidate`（PUBLISH_PREVIEW_REGISTRY）、`config_diff.diff_edge_payload`（DRIFT_TYPE_REGISTRY）与 `expand_empty_plugin_defaults`、`services/batch_delete.py`（KINDS）、`services/status_counts.py`、`services/plugin_config_refs.py`、`EdgeClient` 底层请求方法、`run_playbook` 出口的假成功守卫、`core/audit_hook.py` 的 ROUTE_MAP、`services/gateways_inventory_service.py`（网关清单派生成品）。

前端：`useClusterResourceCore.ts`（删除/发布/版本/选择十件套）、`useClusterResource.ts` / `useClusterPluginEntity.ts`（薄适配）、`useClusterUtils.ts`（发布/删除/批量弹窗，**保持单文件**）、`usePagination.ts`、`useFitColumnWidths.ts`、`useColumnConfig.ts` + `useColumnDragColumns.ts`、`useCardClusterGrouping.ts` / `useListClusterGrouping.ts`、`useBatchDelete.ts`、`utils/resourceActionMenu.ts`（`buildResourceActionMenu`）、`utils/upstreamTargets.ts`、`utils/format.ts`、`utils/publishPreviewGroups.ts`、`components/ClusterCard.vue`、`components/SearchInput.vue`、`components/TableToolbar.vue`、`components/ListPager.vue`、`components/BadgeStatus.vue`、`components/ColumnConfigPopover.vue`、`components/ClusterSelect.vue`、`config/permissionGroups.ts`、`style.css`（`.card-grid` / `.std-card` / `.l5-*` / `.f-chip` / `.link-btn` / 浮层层级阶梯块）。

## 4. 硬约束（违反任一条即返工，不是"建议"）

### 4.1 后端

1. **行为冻结**：对外 API 路径、请求/响应结构、状态码、审计记录字段、发布日志文案保持不变。必要变更走第 8 节清单。
2. **双方言可移植**：新增/修改模型列、raw SQL、JSON→TEXT 序列化、审计 path param 提取等，必须同时满足 SQLite 与 PostgreSQL 严格类型；改完必跑 `TEST_DB_BACKEND=pg uv run pytest tests/test_pg_dialect_smoke.py -q`。禁止依赖 SQLite 弱类型容忍（str→Integer 曾伪装成 401「未认证」，dict→TEXT 曾 500）。
3. **模型列必须进 `COLUMN_MIGRATIONS`**（`app/core/migrate.py`）：`create_all` 不会 ALTER 既有表，漏登记会在启动期 `no such column` 崩溃循环。
4. **会话与事务边界**：同一请求内"先读库 → 再做长时间外部 IO（ansible/SSH/HTTP）"的路径必须在外部 IO 前 `await db.commit()`（审计骨架写锁横跨 IO 会让并发写 500，并被 `get_current_user` 吞成假 401）。禁止 service 内部自建第二写会话（`database is locked`）。
5. **SSE 生成器 `finally` 只允许同步操作**：断连注入 `CancelledError`（BaseException）会击穿 `except Exception`；收尾（等后台任务、清状态、写库）必须放独立任务 + 强引用，生成器内禁止 `await` 收尾；streaming 循环之后的代码在断连时不会执行。
6. **事件循环纯度**：阻塞调用（ansible-runner、clickhouse-driver、psycopg2、openpyxl 导出、大文件 IO）必须经 `asyncio.to_thread` / `run_in_executor`。
7. **鉴权全覆盖**：新/改端点必须挂 `Depends(get_current_user)` 或 `require_permission(...)`；改动路由集合后同步更新 `tests/test_security_guard.py` 的采样。
8. **单一事实源不可分叉**：只能收敛到 3.4 已有单点，**不能"再抽一层"**。
9. **测试纪律**：禁止零价值断言（`assert callable/hasattr`）、禁止跨文件复制同行为用例（单字段变体走 `parametrize`）、禁止放宽断言换取通过。改动共享语义时先出**断言反转清单**（逐条说明哪些既有断言因语义变化需改及理由）。
10. **源码守卫测试是契约**：`test_publish_response.py`、`test_publish_candidate_single_source.py`、`test_product_packaging.py`、`test_relay_feature_gate.py`、`test_cluster_backup_static_path.py`、`test_user_manual_images.py`、`test_ansible_service.py` 相关守卫等钉住了实现位置与形状；搬动被守卫代码必须同步更新守卫并说明。
11. **开关四层接线**：`features.yaml` 总闸必须四层齐（后端端点依赖 → 前端动态路由 `featureRouteMap` → 菜单 `feature` 键 → 执行路径读运行时开关，如 `relay_registry.relay_enabled()`）。
12. **拆分判据不是行数**：文件是"一次会话读取的原子单位"。拆分只在出现"零共享代码的新职责"或"连读 3+ 文件才能定位"时进行，并给出可发现性论证；禁止把单点实现拆散同类化。
13. **环境纪律**：开发服务常驻（后端 12344 / 前端 12345），**不要启停**（历史上测试脚本连带 SIGKILL 过常驻服务）；不得对真实活动库做写操作；裸 `uv run python` 探针会落到活动库——需要真实 app 行为时写成 pytest 用例；后台进程用 `setsid` 全脱离。
14. **不做无证据的"优化"**：性能/安全改动必须有实测数据或最小失败用例，否则只登记不实施。

### 4.2 前端

1. **类型与规范**：`npx vue-tsc -b`（**不是** `--noEmit`，后者漏检）；禁 `as any` / `@ts-ignore` / `@ts-expect-error`（测试文件豁免）；无分号 / 单引号 / 120 宽（脚本按 `;` 判断语句结尾会误删声明）；界面文案中文内联，不引 i18n。
2. **弹窗三层制**：普通确认 → `useOverlayModal`；共享流程 → `AppModal`；视图级内联 → `.modal-overlay > .modal > (.modal-header + .modal-body + .modal-footer)` 壳（标杆 `NodeFormModal.vue`）。**全站禁用 `<a-modal>`**（守卫 `modalShellUnification.source.test.ts`）。
3. **共享组件单点**：`SearchInput.vue`（禁 `a-input-search`、禁内联 `.search-input-wrap`、禁 emoji 🔍）、`ClusterCard.vue`（禁页面重写卡片模板/样式）、`ClusterSelect.vue`（换装须核对宽度语义，禁与 v-model 做去重比较）、`BadgeStatus.vue`（`disabled` ≠ `neutral`）、`TableToolbar.vue`、`ListPager.vue`、`ColumnConfigPopover.vue`、`PageStatBadges`。
4. **表格解剖全站统一**：首列 `{ title: '#', key: 'index', width: 45 }`；后端分页用 `(page-1)*pageSize+index+1`，全量渲染用 `index+1`；`:pagination` 绑 `usePagination.paginationProps`；分组/服务端分页列表用 `:pagination="false"` + 外置 `ListPager`（内置分页会对含组头行的 dataSource 做客户端切片）；**列表页禁 `:scroll="{ x: 'max-content' }"`**，用 `useFitColumnWidths`（含选择列 40px `reserved`）。
5. **状态筛选统一 chips**：`.f-chip.chip-status` + 后端权威计数端点（禁 `page_size=500` 抽样当全量、禁 `allX + slice` 内存切片）；工具栏不再显示总数；页头徽标只做补充维度。
6. **CRUD 一律基于工厂**：`useClusterResourceCore.ts` 是唯一实现；禁止复制删除/发布/版本逻辑；`useClusterUtils.ts` 维持单文件（含发布/删除日志多实现点，改动前先 `grep -rn 'addLog'` 列全实现点）。
7. **样式单点**：`style.css` 持有 `.card-grid`/`.std-card`/`.l5-*`/`.f-chip`/`.link-btn`/浮层层级阶梯；页面 scoped 内**不得重定义共享类**；浮层 z-index 只允许 1000 / 2000 / 2100 / 3000 四档（守卫 `toastOverlayZIndex.source.test.ts`）。
8. **列表页结构**：`工具条 → 状态 chips 行 → （可）批量条 → 表格/卡片 → 分页条`；工具条控件不压缩（`flex-shrink: 0` + 允许换行）。
9. **页头动作区**：只放页面级动作（至多一颗 `.btn-primary` 且恒为最右），禁 `+`/`＋` 文案前缀（图标承担），禁 inline 边距；守卫 `pageHeaderActions.source.test.ts`。
10. **时间/格式**：一律走 `utils/format.ts`（含 `parseBackendDate` 按 UTC 解析、按 Asia/Shanghai 展示）；禁视图内 `new Date(t).toLocaleString()`。
11. **组件测试纪律**：`a-table` 用 `__tests__/helpers/aTableStub.ts`（jsdom 无 matchMedia）；需要 `document.querySelector` 类行为必须 `mount(attachTo: document.body)` 并 `unmount`；mock 必须 URL 感知兜底、**数据形状取自真实后端响应**（curl 实测真实响应），禁 `mockResolvedValueOnce` 调用顺序链，禁为适配 mock 删功能。
12. **e2e 隔离**：跑 e2e 一律 `bash scripts/e2e-isolated.sh [--spec <正则>] [--workers N] [--keep]`，**禁裸 `npx playwright test`**（会写真实活动库）；真机验收直连 `http://localhost:12345`（admin / panshi123），不启停服务；手册/设计截图产线 `scripts/manual-screenshots.mjs`（`--only` 为精确匹配）。
13. **设计稿基线**：`docs/ui/Live-Artifact-5/proposal-c/` 每页一份定稿，变体稿用完即删；UI 类改动按"同数据注入 → 逐元素量测 → 清单先行 → 批准后改 → 复测对照"五步法，量测覆盖页头/工具条/表头/单元格/组头/状态格/操作列/动作菜单/分页条九个子域。
14. **权限键双端注册**：新增可路由资源须双端注册权限键；`config/permissionGroups.ts` 是勾选分组/标签单一事实源（守卫 `permissionGroups.source.test.ts`）。
15. **面板 Tab 契约**：统一管理 7 个 Tab = 对应独立页组件的 scoped 单实现（`scopedClusterId`），**禁止再写第二份 Tab 组件**；scoped 页写操作成功后 `emit('refresh')`，挂载/翻页/搜索/筛选**禁止** emit。

### 4.3 跨层

1. **契约同步**：改后端 `schemas/` 或响应字段，必须同步 `frontend/src/types/`、`frontend/src/api/*.ts`、受影响单测与 e2e；反过来亦然。任何一端单独漂移视为回归。
2. **用户可见文案**：后端错误 `detail` 与前端提示均为中文、可行动（说清"哪里坏了 + 下一步做什么"）；技术术语（4xx/5xx 裸码、英文异常）不得直接暴露到界面。
3. **发布/中继语义不可混**：发布/删除走 HTTP 腿（`EdgeClient`，中继感知），SSH 操作走 ansible 腿（跳板注入）；两腿判定独立，UI 上的 `route`/`relay_via` 标注不得合并简化。

## 5. 五阶段工作流（**每个阶段结束必须停下等我批准，不得连续推进**）

### 阶段 0 · 现场盘点与基线测量（只读）

```bash
git log --oneline -15; git status -sb          # 先确认是否有并行会话已交付同一件事
cd backend  && uv run pytest -q                # 记录基线；既有失败先登记，不清算
cd backend  && TEST_DB_BACKEND=pg uv run pytest tests/test_pg_dialect_smoke.py -q
cd frontend && npx vue-tsc -b                  # 类型基线（必须 0 error）
cd frontend && npx vitest run --maxWorkers=4   # 单测基线（并发争抢波动按隔离复跑定性）
cd frontend && npx vite build 2>/dev/null || npm run build   # 构建基线
```

同时测量：各层规模与最大文件/函数；重复块（`jscpd`）；死代码候选（`vulture app` / `npx knip`，**只出候选，删除须逐项核验引用数 0**）；`except Exception` 分布；同步阻塞点；`await db.commit()` 与外部 IO 的先后关系；前端页面级重复实现（列表骨架、弹窗壳、搜索、分页、卡片）逐页比对。

**交付**：`docs/refactoring/fullstack-audit-2026-12-01.md` —— 逐项 `文件:行` 证据、严重度分级（P0 正确性 / P1 一致性 / P2 可维护性 / P3 建议）、每项标注"是否建议修 / 风险 / 影响面（后端/前端/双端）"。

### 阶段 1 · 方案与排期（只出方案，不写实现）

产出 openspec 变更 `openspec/changes/fullstack-refactor-<scope>/`：`proposal.md`（问题与收益）、`design.md`（每项目标形态 + 拒绝接受的替代方案及理由）、`tasks.md`（分批、每批独立可交付、按风险排序）。

每批必须写明：影响文件、行为是否变化、双端验证命令、回滚方式、预计删除/新增行数。

### 阶段 2 · 逐批实施（每批单独批准）

严格 TDD：先写失败用例并验证失败（RED）→ 最小实现（GREEN）→ 重构 → 定向回归。前端改动配组件测试；后端改动配 pytest；跨层改动两端同时改并跑 e2e 子集。每批独立提交，commit message 对照 `git diff --cached` 实写（工作树可能被并行会话秒级改动）。

### 阶段 3 · 验证与证据

按第 9 节执行并回传**原始输出**（命令、退出码、用例数、真机截图路径），不接受"应该没问题"。

### 阶段 4 · 收口

更新 `AGENTS.md` 相应条目（仅当行为/约定真的变了）、归档 openspec 变更、清理死代码与零消费链路、跑全部守卫测试、提交并 push。

## 6. 审计维度与检查清单（逐维给结论，不许跳过）

### 6.1 后端（12 维）

| # | 维度 | 检查项 | 已知证据点（现场确认） |
|---|---|---|---|
| 1 | 分层与依赖方向 | api 是否承载业务；service 反向依赖 api；跨层循环导入；`utils` 是否变杂物间 | `api/v1` 41 文件 14.5k 行 |
| 2 | 会话/事务/并发 | 外部 IO 前是否 commit；service 自建会话；长事务持锁；并发守卫释放路径 | 中继 init/push、迁移 SSE、节点任务重试各出过一次锁事故 |
| 3 | 异步纯度 | 同步库调用是否进线程池；`to_thread` 是否覆盖完整；SSE 内是否有阻塞 | ansible / clickhouse / psycopg2 / openpyxl |
| 4 | 错误处理 | 134 处 `except Exception` 的语义（吞噬 / 转译 / 记录）；异常是否被伪装成 401/404；文案是否可行动 | `deps.get_current_user`、`EdgeClient` 403→白名单、`classify_ansible_failure` |
| 5 | 方言可移植 | str→Integer、dict→TEXT、naive UTC、序列号复位、`_serialize_row` | 已修两类，须防回退 |
| 6 | 单一事实源 | 发布/版本/回滚、差异对比、批量删除、状态计数、凭据解析、插件引用计数 | 见 3.4 |
| 7 | 规模与可定位性 | 最大文件/函数是否"连读 3+ 文件才敢改"；同名概念多处实现 | 见 3.1 热点 |
| 8 | 死代码与零消费 | 无引用模块/函数/参数/配置项；被删组件的残留链（composable 调用链、共享弹窗） | `noUnusedLocals` 关闭时残留不报错 |
| 9 | 安全 | 鉴权/权限覆盖、命令注入面、凭据落盘与日志泄露、JWT 密钥链（同时是 Fernet 密钥）、CORS、上传校验 | `run_playbook` 逐行校验（已知局限：`eval/$cmd` 拦不到，属已接受风险，勿重复上报） |
| 10 | 审计与可观测 | `ROUTE_MAP` 是否过期；审计 enrich 是否与业务同事务；`X-Request-ID` 贯通；日志级别与噪声 | `core/audit_hook.py` 385 行 |
| 11 | 性能 | N+1；全量拉取是否守 `MAX_PAGE_SIZE=500`；ClickHouse 查询是否限窗；导出是否流式 | 列表端点、指标查询、Excel 导出 |
| 12 | 测试质量 | 重复用例、零价值断言、真实依赖是否 mock（ansible 流必须 patch）、双引擎覆盖、flake 定性 | 测试 56.8k 行；`test_script_upload.py` teardown 挂起，勿在其上做回归 |

### 6.2 前端（12 维）

| # | 维度 | 检查项 | 已知证据点（现场确认） |
|---|---|---|---|
| 1 | 页面骨架重复 | 列表页五段结构、工具条、chips、批量条、分页条是否各写一份 | `views/` 126 文件 78k 行 |
| 2 | 弹窗与表单重复 | 内联壳 vs `AppModal` vs `useOverlayModal`；表单字段/校验/提交口径 | 曾出现同一表单两份校验（AntDV rules vs 手写 formErrors） |
| 3 | 巨组件 | >1500 行页面/组件是否可定位；是否存在"改一处必须读 3 个文件" | `RelayGateways` 3190、`EdgeClient` 3134、`NodeTaskCenter` 2988、`DbBackupCard` 2682 |
| 4 | 状态与数据流 | `cluster` 对象挂运行态 vs 本地 ref；深链参数；scoped 形态差异；emit('refresh') 时机 | 面板 Tab 曾有运行态字段保全清单 |
| 5 | 类型安全 | 残留 `any`（模板层 ~474 处 warn 属有意增量治理，**不开专项清理**）；响应类型与后端 schema 对齐 | `types/index.ts` 动态 JSON 豁免 |
| 6 | 样式单点 | scoped 内重定义共享类（如 `.link-btn` 曾在两页重写、另两页缺失）；CSS 变量/主题 | `style.css` 4478 行 |
| 7 | 可访问性与交互一致性 | 焦点/键盘/确认弹窗语义、空态、加载态、错误态、重复提交防护 | 空态槽名曾写 `#empty`（正确是 `#emptyText`） |
| 8 | 死代码与零消费 | 无引用 composable/工具/组件/权限键；被删组件残留的样式与绑定断言 | knip 对 `scripts/*.mjs` 等系统性误报 |
| 9 | 性能 | 前端聚合是否替代后端计数；全量渲染 vs 分页；重复请求；大列表虚拟滚动 | 卡片网格 `PAGE_SIZE_CARD_GRID=500` |
| 10 | 路由/权限/开关 | `featureRouteMap` 四层接线；菜单 `feature`/`permission` 键；404 兜底 | 中继开关曾只接执行路径 |
| 11 | 测试质量 | 用例重复、桩与真实组件结构分歧（槽名/事件）、mock 数据形状失真、flake | 桩绿而页面不渲染的历史事故 |
| 12 | 设计与实现一致性 | `proposal-c` 定稿 ↔ 实现逐元素量测；有意新增控件是否回写设计页 | 见 AGENTS #82 五步法 |

### 6.3 跨层契约（4 维）

| # | 维度 | 检查项 |
|---|---|---|
| 1 | API 契约 | 后端 schema/路由变更 ↔ `types/` + `api/*.ts` + 组件断言 + e2e；字段可选性、空值、分页参数 |
| 2 | 权限与开关 | 权限键双端注册；`features.yaml` 四层；关闭后菜单/路由/API/执行路径全断 |
| 3 | 错误与文案 | 后端 `detail` 结构化码（如 `default_password_change_required`）↔ 前端拦截器派发；文案中文可行动 |
| 4 | 长任务流 | SSE 事件格式（`data: {type}`）前后端同源；进度/终态/断连恢复；中继两腿标注 |

## 7. 分批顺序（低风险 → 高风险，每批独立可交付）

| 批次 | 内容 | 范围 |
|---|---|---|
| **B0** | 基线与守卫体检：全量测试、类型/构建、守卫测试清单、死代码候选 | 双端 |
| **B1** | 机械一致性：重复常量/字面量收敛、`ROUTE_MAP` 过期条目、零消费链路清理（前后端各一轮） | 双端 |
| **B2** | 单点收敛：把散落实现并入 3.4 已有单点（含前端共享组件/样式类），每并入一处补一条守卫测试 | 双端 |
| **B3** | 正确性缺陷：事务/会话边界、SSE 收尾、异步阻塞、方言类型、异常吞噬、时序守卫、状态漂移——每项先有最小复现用例 | 后端优先，前端配回归 |
| **B4** | 巨文件/巨组件治理：后端 `ansible_service`/`edge_import_service`/`node_task_service`/`node_tasks.py`；前端 `RelayGateways`/`EdgeClient`/`NodeTaskCenter`/`DbBackupCard`——先出可发现性论证与调用面清单 | 双端 |
| **B5** | 测试治理：去重、参数化、删除零价值用例、补齐 P0 路径回归、e2e 覆盖缺口 | 双端 |

**硬规则**：每批结束时系统行为与开工前逐项一致（除第 8 节批准项）；任何批次不得"顺手重写"。

## 8. 契约变更清单（默认空；有则逐条等我批）

格式：`变更点 | 现状 | 目标 | 为什么必须改 | 影响（前端/脚本/文档/e2e） | 回滚方式`。未列入本清单的外观变更一律视为回归。

## 9. 验收口径（Definition of Done，每批都要过）

**后端**
```bash
cd backend && uv run pytest -q                                                  # 全量，与基线比对
cd backend && TEST_DB_BACKEND=pg uv run pytest tests/test_pg_dialect_smoke.py -q # 触及 schema/写库路径时必跑
cd backend && TEST_DB_BACKEND=pg PG_DSN=postgresql://postgres:postgres@localhost:5432/test_panshi uv run pytest -q  # 触及写库/迁移/dialect 时
```

**前端**
```bash
cd frontend && npx vue-tsc -b                    # 0 error
cd frontend && npx vitest run --maxWorkers=4     # 全量；失败集轮换 + 隔离复绿 = 波动，稳定复现同文件 = 回归
cd frontend && npx eslint <改动文件>             # 0 error（存量 warn 不新增）
cd frontend && npm run build                     # 构建通过
bash scripts/e2e-isolated.sh --spec "<受影响 spec 正则>"   # 触及交互/接口时
```

**真机**：受影响页面在 `http://localhost:12345` 实测（admin / panshi123），给出操作步骤 + 前后对照截图；不得启停常驻服务。

**通用**：定向用例连跑 2 次；改动文件 lint 0 新增告警；`vulture`/`knip` 无新增未解释项；无新增 `any`/`type: ignore`；flake 必须隔离复跑定性。
**证据要求**：命令原文 + 退出码 + 通过/失败数 + 与基线差异说明。

## 10. 汇报格式（每次回我都用这个形状，编号 + 严重度排序）

```
## 结论
一句话：本阶段达成/未达成什么，是否建议进入下一阶段。

## 发现（按严重度 P0→P3）
| # | 端 | 位置 | 问题 | 证据 | 影响 | 建议 | 是否本轮修 |

## 决策点（一次只问一个，给推荐）
D1. 问题：… 选项 A/B/C ｜ 推荐 A，理由：… ｜ 等你回复后我再动手。

## 证据
命令、退出码、用例数、日志/截图路径。

## 下一步
```

## 11. 禁止事项

1. 未获批准先改代码（阶段 0/1 只读）。
2. 用"顺手重写"替代定点修改；把重构做成功能开发。
3. 新增抽象层（Repository/BaseService/通用工厂/状态机库）来"统一"两处不同语义的代码。
4. 删除或弱化源码守卫测试、权限检查、假成功守卫、审计写入以换取测试通过。
5. 手工编辑或提交运行态/派生文件：`backend/data/`、`backend/db_config.json`、`backend/clickhouse.yaml`、`backend/ansible/inventory/gateways`、生成式 nginx 配置。
6. 提交前不看 `git diff --cached` 就写 commit message。
7. 未确认 `git status` 就假设"这个改动只有我在做"（多会话并行，先盘点再动手）。
8. 裸 `npx playwright test`（写真实库）、裸 `uv run python` 探针（写活动库）、启停常驻开发服务。
9. 把"历史设计文档的意图"当现状依据——以**当前代码与实际页面**为准。

## 12. 立即开始

1. `git log --oneline -15 && git status -sb`
2. 读 `AGENTS.md` 全文（"关键约定"每条都是血泪规则，不是风格偏好）
3. 跑第 5 节阶段 0 的全部命令，记录基线
4. 复测第 3 节规模表与热点表，标注偏差
5. 产出阶段 0 盘点文档，然后**停下等我批准**
