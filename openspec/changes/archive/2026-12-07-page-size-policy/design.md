# Design

## Context

见 proposal.md。事实基线（实测）：`MAX_PAGE_SIZE=500` 是 22 个分页端点的 `le=` 上限；前端 `PAGE_SIZE_CARD_GRID`/`PAGE_SIZE_DROPDOWN` 同为 500 且有 34 处把单页当全量。集群 1 路由 1406 条 > 500，静态资源表单的路由下拉因此静默只给前 500 条（`total=1406, items=500` 实测）。500 条路由响应 292KB / 34ms（SQLite 本机），说明「放大单页」不是解法。

## Goals / Non-Goals

- Goals：消除一切「单页当全量」的静默截断；上限值可随部署调整而不改代码；截断类问题在代码层不可回流（守卫）。
- Non-Goals：不做游标分页（keyset）改造；不做卡片页虚拟滚动（P3 另议）；不放大默认每页 20 条；不引入新的响应契约字段；不动数据库 schema。

## Decisions

### D1 共享工具 `fetchAllPages`（P0 核心）

```ts
export interface PagedResult<T> { items: T[]; total?: number }
export async function fetchAllPages<T>(
  fetchPage: (page: number, pageSize: number) => Promise<PagedResult<T>>,
  options?: { pageSize?: number; maxPages?: number },
): Promise<T[]>
```

语义（与既有 `fetchAllClusterNodes` 对齐并通用化）：

1. `pageSize` 默认取「后端当前单页上限」（P1 之后由 features 提供；P0 阶段为 500）；
2. 循环 `page=1..`，累计 `items.length`；
3. **`total` 可判定时以它为准**：`total` 存在则拉到 `items.length >= total` 为止；`total` 缺失/非数则以「返回空页或短于 `pageSize` 的页」终止（向后兼容无 `total` 的端点）；
4. **一致性校验**：结束后若 `total` 存在且 `items.length !== total` → 抛错（防对端分页抖动/权限裁剪导致的静默丢行），错误信息带 requested/collected/total；
5. **`maxPages` 兜底**（默认 200 页 = 10 万行）：超限抛错而不是无限拉；
6. 任一页失败整体抛错，不做「部分结果静默继续」（同 `fetchAllClusterNodes` 现行语义）。

`fetchAllClusterNodes` 保留为薄封装（`fetchAllPages` + 节点端点），既有守卫 `clusterNodesFullFetch.source.test.ts` 继续有效。

### D2 34 处改造分四类，逐类单一写法

| 类 | 消费方 | 改造要点 |
|---|---|---|
| A 卡片页/全量列表 | CA、服务器证书、插件组、插件元数据、全局规则、静态资源、四层代理 composable、DNS 查询 | 单页 500 → `fetchAllPages`；`total` 用后端返回的真实总数（不再以数组长度冒充） |
| B 下拉/选择器 | 路由表单（上游、插件组）、插件实体表单（上游）、静态资源表单（路由）、路由列表（上游）、集群列表/EdgeEnv（集群）、NodeList `loadAll`、Dashboard（节点） | 同上；列表规模大的（路由 1406）顺带保留客户端搜索过滤 |
| C 删除/批量链路 | `useClusterUtils`、`useBatchDelete`、全局规则删除链 | 节点清单必须取全（否则「全选」漏节点），已有一处用 `fetchAllClusterNodes`，统一 |
| D 分页/统计页 | `CentralList` 的卡片分页 `pageSize: 500`、NodeList 统计腿 | 保持「一页装下」意图，但改为：`pageSize = min(total, 上限)` 或直接 `fetchAllPages`，避免超限静默少一半 |

### D3 触顶提示语义重写（不做「前 N 个」谎言）

现有 `StaticResourceList`「仅显示前 500 个静态资源」与 `GlobalRuleList` 的 `rulesTruncated` 在取全量后不成立。改为：

- 常量 `RENDER_HINT_THRESHOLD = 800`（渲染提示阈值，与分页上限解耦）；
- 当 `total >= RENDER_HINT_THRESHOLD` 显示：「已全部加载（共 N 条）；数据量较大，建议用搜索或分组收窄」；
- 其余 4 个卡片页补同款提示（总共 6 页一致）。

理由：500 是传输上限，「什么时候提醒用户收窄」是渲染问题，两者混用才导致这次的假文案。

### D4 守卫：禁回流（P0）

新增 `src/views/__tests__/fullListFetch.source.test.ts`：

1. 生产代码（排除 `__tests__` 与 `utils/fetchAllPages.ts`）不得出现 `page_size: PAGE_SIZE_CARD_GRID` / `PAGE_SIZE_DROPDOWN` 作为 `api.get` 的 params 单页取数——用正则扫描 `page_size: PAGE_SIZE_(CARD_GRID|DROPDOWN)`，命中即红；
2. 必须存在 `import { fetchAllPages }`（或其封装）在改造后的关键消费方（至少 6 个卡片页 + 2 个表单 + 2 个删除链路）中出现；
3. `useClusterUtils.fetchAllClusterNodes` 必须委托 `fetchAllPages`（用 `fetchAllPages(` 字样断言）。

守卫的价值：本次缺陷的本质是「一个常量被当成两种语义（传输批大小 / 数据全集）」，守卫把这两者钉死在代码层。

### D5 上限配置化（P1）：静态硬上限 + 动态配置上限

FastAPI 的 `Query(le=...)` 在**导入期**求值，无法直接读 mtime 热加载的配置。方案：

- `app/config/__init__.py`：保留一个**硬上限**常量 `PAGE_SIZE_HARD_MAX = 5000`（防滥用/防 OOM 的最终防线，改它需要发版）；
- 新增依赖 `page_size_param`（放 `app/core/deps.py`）：`Query(20, ge=1, le=PAGE_SIZE_HARD_MAX)` + 读取 `features.page_size_max()`，超配置值 → 422，`detail` 明确「当前部署上限为 N（features.yaml limits.page_size_max）」；
- 22 个端点把 `page_size: int = Query(20, ge=1, le=MAX_PAGE_SIZE)` 换成 `page_size: int = Depends(page_size_param)`（响应模型与默认值不变）；
- `MAX_PAGE_SIZE` 常量退役或降级为「默认值」引用，避免两套上限并存；
- `UPSTREAM_REFERENCES_MAX_IDS` 改为函数 `upstream_references_max_ids()`（每次读取配置）；
- 前端 `featuresStore.limits.page_size_max`（`/system/features` 已透出 `limits`）：`fetchAllPages` 的批大小取它，`PAGE_SIZE_CARD_GRID` / `PAGE_SIZE_DROPDOWN` 仅在 features 未就绪时兜底。

风险控制：配置范围 100–5000 有校验（越界启动失败，与 `static_zip_max_mb` 同款）；前端批大小不得大于后端上限（否则 422）——由「批大小取自同一配置」结构性保证。

### D6 既有断言同步

以下测试主张「单次请求 `page_size: 500`」，改造后应变为分页循环（多请求合并或首次页 + 续页）：

- `GlobalRuleList.test.ts:412`（`/clusters/1/nodes` 单页 500）
- `PluginMetadataList.test.ts:448`、`NodeList.test.ts`（统计腿 500）、`Dashboard.test.ts`（多个 `page_size: 500` 桩）、`PluginConfigList.publishState.test.ts`、`NodeList.scoped.test.ts`
- `clusterNodesFullFetch.source.test.ts`（保持绿：工具仍存在且被委托）

原则：**断言的意图（取全量）不变，只允许改断言的形状（单请求 → 多请求合并）**；任何「为了过测试而放弃取全量」的改法都视为回归。

## Risks / Trade-offs

- [34 处改造面大] → 分四类推进，每类改完即跑该类测试；源码守卫兜底防漏改（漏改处仍含 `page_size: PAGE_SIZE_*` 直接入参，守卫立刻红）。
- [多页请求放大后端压力] → 只在「确实需要全集」的入口使用；列表页仍单页 20 条。批大小 = 后端上限，页数最少。
- [大响应/大 DOM] → 卡片页取全量后若真超 800 条给出收窄提示；虚拟滚动列为 P3，不在本批。
- [`total` 缺失的端点] → 以空页/短页终止；现有 22 个分页端点都返回 `total`（响应模型统一），该分支为防御性兼容。
- [P1 依赖注入替换 22 个端点] → 若某端点漏换仍用旧常量，行为退化为 500 静态上限（不坏但不可配）；守卫不覆盖后端，改为在 `tests/` 加一条源码断言「分页端点的 page_size 参数不得硬编码 le=MAX_PAGE_SIZE」。

## Migration Plan

分两批，每批验收后再放行下一批：

1. **批 P0**：工具 + 单测（TDD）→ 委托重构 → 34 处改造（四类）→ 提示语义 → 守卫 → 全量验证 + 真机审计；
2. **批 P1**：features 配置项 → 后端依赖 + 22 端点换装 → 引用上限 → 前端批大小 → 测试同步 → 真机验证（配置改 800 后，`page_size=801` 应 422、静态资源下拉仍取全量）。

任一批可独立 revert：P0 不动后端；P1 不动 P0 的取数语义。
