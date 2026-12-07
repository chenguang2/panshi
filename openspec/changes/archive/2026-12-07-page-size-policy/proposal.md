# Proposal

## Why

全站分页单页上限 `MAX_PAGE_SIZE = 500`（`backend/app/config/__init__.py:2`）被前端 34 处当作「全量」使用（`PAGE_SIZE_CARD_GRID` / `PAGE_SIZE_DROPDOWN` 各 500）。**这个假设已经破损**：

- 当前活动库路由 **1597** 条，其中集群 1 独占 **1406** 条（`ps_route` 实测）；
- 实测「静态资源 → 添加 → 选集群 1」发出的请求为 `/clusters/1/routes?page_size=500`，响应 `total=1406, items=500` —— **路由下拉只提供前 500 条，另外 906 条选不到，界面无任何提示**；
- 同型机制还分布于：路由/插件表单的上游与插件组下拉、插件实体表单、集群与节点下拉、6 个卡片页全量取数、四层代理 composable、DNS 查询页、删除与批量删除的节点清单、Dashboard 节点统计。

用户 2026-12-04 裁决：按推荐做——**P0 消除「以 500 冒充全量」**（正确性），**P1 把单页上限做成可配置**（`features.yaml limits.page_size_max`，与 `static_zip_max_mb` 同机制）。

## What Changes

### 批 P0 · 全量取数走分页循环（正确性，先做）

- 新增共享工具 `src/utils/fetchAllPages.ts`：`fetchAllPages(fetchPage, { pageSize, maxPages })` —— 逐页拉取并按 `total` 校验（缺 `total` 时以「空页/短页」终止），聚合数≠`total` 抛错（防静默截断），`maxPages` 兜底（默认 200 页 = 10 万行，防对端 `total` 异常导致死循环）。
- `composables/useClusterUtils.ts` 的 `fetchAllClusterNodes` 改为委托该工具（对外签名与守卫 #96 断言不变）。
- 34 处「单页 500 当全量」改走 `fetchAllPages`：6 个卡片页（CA / 服务器证书 / 插件组 / 插件元数据 / 全局规则 / 静态资源）、四层代理 composable、DNS 查询页、9 处下拉/选择器（路由表单上游与插件组、插件实体表单、静态资源表单路由、路由列表上游、集群下拉、节点 loadAll、Dashboard 节点）、3 处删除/批量链路节点清单（`useClusterUtils` / `useBatchDelete` / 全局规则删除链）。
- 触顶提示语义修正：`StaticResourceList` / `GlobalRuleList` 现文案「仅显示前 500 个」在改成取全量后不再成立，改为「已全部加载（共 N 条），建议用搜索/分组收窄」且阈值改为渲染阈值（`RENDER_HINT_THRESHOLD = 800`），其余 4 个卡片页补同款提示。
- 新增源码守卫：生产代码不得再出现「把 `PAGE_SIZE_CARD_GRID` / `PAGE_SIZE_DROPDOWN` 直接塞进 `api.get(... params)`」的单页取全量写法（仅 `fetchAllPages` 内部允许使用这两个常量作为批大小）。

### 批 P1 · 单页上限配置化

- `features.yaml` 新增 `limits.page_size_max`（默认 500，闭区间 100–5000，mtime 热加载）；`app/core/features.py` 增加默认值/区间校验与 `page_size_max()` 读取点。
- 后端 `page_size` 参数改为**统一依赖**：`ge=1` + 硬上限 5000（静态，防滥用）+ 配置上限（每次请求读取，超限 422 并给出配置值）；22 个分页端点换装同一依赖。
- `UPSTREAM_REFERENCES_MAX_IDS` 由常量改为读配置上限（与批量删除天然对齐）。
- 前端批大小消费 `GET /system/features` 的 `limits.page_size_max`（缺省回落 500），`PAGE_SIZE_CARD_GRID` / `PAGE_SIZE_DROPDOWN` 语义改为「默认批次大小」。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

- `group-filter-on-resource-pages`：改写「卡片网格全量加载」（分页循环取全，SHALL NOT 以单页 500 充当全量）与「分页大小使用全局常量」（常量语义改为默认批次大小，随配置上限）。
- `shared-publish-flow`：「确认弹窗节点清单全量拉取」中的上限表述由硬编码 `MAX_PAGE_SIZE=500` 改为「配置的单页上限（默认 500）」。
- `table-pagination`：新增「服务端单页上限可配置」「前端全量取数必须分页循环」两条需求。

## Impact

- 新增：`frontend/src/utils/fetchAllPages.ts` + 单测；`frontend/src/views/__tests__/fullListFetch.source.test.ts`（守卫）
- 修改：前端 20 余个文件（6 卡片页 / 4 表单与下拉 / `useClusterUtils` / `useBatchDelete` / `useStreamProxyList` / `DnsQueryList` / `NodeList` / `Dashboard` / `ClusterList` / `EdgeEnv` / `constants.ts` 注释）、后端 `app/core/features.py`、`app/config/__init__.py`、`app/core/deps.py`（新增分页参数依赖）、22 个 API 文件
- 既有断言同步：多处测试主张「单次请求 `page_size: 500`」，改造后变为分页循环（多请求合并），需同步更新
- 不影响：列表页默认 20 条分页、分页选项 10/20/50/100、`total/page/page_size` 响应契约、数据库 schema（不需 `TEST_DB_BACKEND=pg` 冒烟）
- 验证面：新工具单测（total 精确/缺 total/中途失败/不一致抛错/maxPages）+ 源码守卫 + 全量 vitest + `vue-tsc -b` + 真机审计（集群 1 静态资源表单路由下拉应为 1406 条，Network 显示 3 页；卡片页提示文案）+ 后端 422 语义（配置上限+1 拒绝）
