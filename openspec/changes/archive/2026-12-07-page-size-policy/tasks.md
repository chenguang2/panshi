# Tasks

> 两批推进：**批 P0 先做**（正确性，纯前端），验收后暂停，等放行再做批 P1（配置化）。

## 批 P0 · 全量取数走分页循环

- [x] 1.1 RED：新建 `src/utils/__tests__/fetchAllPages.test.ts` —— total 精确（多页合并）/ 缺 total（空页与短页终止）/ 中途失败整体抛错 / 聚合数≠total 抛错 / `maxPages` 兜底抛错 / 单页即全量不续拉；跑测红（模块不存在）
- [x] 1.2 GREEN：新建 `src/utils/fetchAllPages.ts` 按 design D1 实现；单测 **9/9 全绿**
- [x] 1.3 `useClusterUtils.fetchAllClusterNodes` 改为委托 `fetchAllPages`（保持原签名与错误语义，文案单位统一为「条」）；`clusterNodesFullFetch.source.test.ts` **4/4 绿**
- [x] 2.1 A 类改造（卡片页/全量列表 8 处）：CA / 服务器证书 / 插件组 / 插件元数据 / 全局规则 / 静态资源 / 四层代理 composable / DNS 查询 —— 计数改用后端 `total`
- [x] 2.2 B 类改造（下拉/选择器 9 处）：路由表单（上游、插件组）/ 插件实体表单 / 静态资源表单（路由）/ 路由列表（上游）/ 集群列表 / EdgeEnv（集群）/ NodeList `loadAll` / Dashboard（节点）
- [x] 2.3 C 类改造（删除/批量链路 3 处）：`useClusterUtils` / `useBatchDelete` / 全局规则删除链
- [x] 2.4 D 类改造（分页/统计 2 处）：`CentralList` 卡片分页、NodeList 统计腿 —— 不得因超限少一半数据
- [x] 3.1 常量语义：`RENDER_HINT_THRESHOLD = 800` 新增；`PAGE_SIZE_CARD_GRID` / `PAGE_SIZE_DROPDOWN` 注释改为「全量取数循环的单次批量」
- [x] 3.2 提示语义重写：`StaticResourceList` / `GlobalRuleList` 的「仅显示前 500」改为「已全部加载（共 N 条），建议搜索收窄」（按 total 判定）；其余 4 个卡片页补同款
- [x] 4.1 守卫：新建 `src/views/__tests__/fullListFetch.source.test.ts`（禁单页常量入参 / 关键消费方引用 `fetchAllPages` / `fetchAllClusterNodes` 委托断言）；改造后 **18/18 绿**（首跑 2 红：`useBatchDelete` 泛型调用形态 + 截断文案断言过宽，均已按「只改断言形状」修正）
- [x] 4.2 既有断言同步（design D6 清单）：单请求 `page_size: 500` → 分页循环断言；只改形状不改意图
- [x] 5.1 `npx vue-tsc -b` EXIT 0；全量 vitest 三轮 3787 用例，失败集逐轮变化（4 → 2 → 5 个文件，互不重叠）且隔离复跑全绿 → 环境波动（#58）；注：本批为每页多加 2–3 个分页请求，重挂载型用例耗时上升，波动面略大于历史基线
- [x] 5.2 真机审计（http://localhost:12345）：静态资源 → 添加 → 选集群 1，Network 三页 `page=1/2/3&page_size=500` → `total=1406`、items 500+500+406；组件内部 `routes.length = 1406`（修复前 500）；`/static_resources` 4 条、`/clusters` 11 条均单页取全；卡片页提示改由 `RenderHint`（阈值 800）承担，`RenderHint.test.ts` 2/2 绿
- [-] 5.3 待用户「commit」指令 提交（批 P0 独立提交，便于单独 revert）

## 批 P1 · 单页上限配置化（待放行）

- [x] 6.1 `features.py`：`KNOWN_LIMIT_KEYS` / `LIMIT_DEFAULTS` / `LIMIT_RANGES(100,5000)` 增加 `page_size_max`，新增 `page_size_max()` 读取点与 `LIMIT_UNITS`（错误文案单位「条」）；`tests/test_features_limits.py` 新增 `TestPageSizeMax` 12 例（缺省/配置/边界/越界退出/热加载）
- [x] 6.2 `app/config/__init__.py`：新增发版级硬上限 `PAGE_SIZE_HARD_MAX = 5000`；`MAX_PAGE_SIZE = 500` 降级为「配置缺省」的历史别名（注释明确不得再当用户上限引用）
- [x] 6.3 `app/core/deps.py::page_size_param`：`ge=1` + 硬上限 5000（静态）+ 配置上限（请求期读取）+ 422 detail「page_size 最大 N（当前部署上限，见 features.yaml limits.page_size_max）；请求值 M」
- [x] 6.4 19 个文件 / 22 个端点换装 `Depends(page_size_param)`；新增 `tests/test_page_size_config.py`（默认 501→422、配置 800 时 800 通过/801 拒绝且 detail 含配置项名、硬上限 5001 拒绝、上限下调立即生效、源码不得再写 `le=MAX_PAGE_SIZE`、≥18 文件使用统一依赖）
- [x] 6.5 `UPSTREAM_REFERENCES_MAX_IDS` 常量 → `upstream_references_max_ids()` 函数（读同配置，改配置即生效）；批量删除 ids 与分页上限天然对齐
- [x] 6.6 前端新增 `utils/pageSizeLimit.ts`（读 `features.limits.page_size_max`，无 Pinia 上下文回退 500）；`fetchAllPages` 批量缺省取配置、显式批量一律夹紧到上限（配置调小不会 422）；`fetchAllApiPages` 缺省同源；11 个消费方移除写死的 `pageSize: PAGE_SIZE_*`（批量随配置，配置 800 时路由清单 2 页 800+606 实测）；`PAGE_SIZE_CARD_GRID/DROPDOWN` 仅作兜底常量
- [x] 6.7 测试同步：`test_features_limits` 的 limits 断言改为两键；新增 API/源码守卫 12 例；受影响的 auth_hardening / db_backup / node_task / ssl_key / audit_operations / page_size_clamp 共 141 例全绿；后端全量 **3342 passed / 11 skipped**；PG 冒烟 `test_pg_dialect_smoke` **12 passed**（无 schema 变更，按 #31 触发式复核）
- [x] 6.8 真机（http://localhost:12344 + 12345）：配置 800 时 `page_size=800` 200 / `801` 422 / `5000` 422 / `5001` 422；前端静态资源表单路由清单批次随配置变为 800 → **两页 800+606 = 1406**；`/system/features` 透出 `limits.page_size_max`；验证后配置已恢复 500（501 重新返回 422）

## Workflow follow-up

- 两批各自验收后按用户指令归档与 push；批 P0 归档前不得开始批 P1
