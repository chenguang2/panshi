# Design

## Context

见 proposal.md。症状是「菜单项激活态」而非「内容不切换」：32 项逐一点击，`.sidebar-nav .nav-item.active` 在 `NodeList` / `ClickHouseConfig` / `RelayGateways` / `AuditLog` 四页为空集。`isActive()` 手工枚举 28 条 `route.name` 分支，新增页面漏登记即失效；`activeSectionTitle()`、`scrollActiveIntoView` 均以它为输入，故分组自动展开一起失灵。

## Goals / Non-Goals

- Goals：激活判定不再依赖逐页登记；新增菜单项零登记即正确；连带恢复「活动分组自动展开 / 滚动定位」；行为可被单测与守卫钉住。
- Non-Goals：不动侧边栏视觉与 DOM 类名（`.nav-item.active`）；不动分组折叠持久化；不重构 `navSections` 结构（#11：`useClusterUtils` 类巨物不在此列，但菜单配置抽离属另立事项）；不改 `navMeta.ts`（面包屑/全局搜索已正确）。

## Decisions

### D1 判定规则：路径最长前缀，`/` 仅精确命中

```ts
export function resolveActiveRoute(routes: readonly string[], path: string): string | null
```

- 规范化输入：`path` 先剥离 `?query` 与 `#hash`（调用方传 `route.path` 时已无，但函数对带参字符串稳健），再剥末尾多余 `/`（根路径保持 `/`）。
- 候选集：`route !== '/'` 且 `path === route || path.startsWith(route + '/')`。
- `/` 只有在 `path === '/'` 时命中（等价原 `name === 'Dashboard' || !name`）。
- 取**最长**候选（长度降序，同长取字典序最小以保证确定性）；无候选返回 `null`。

覆盖到的历史特例：`/node-tasks/123`（详情页）→ 前缀命中 `/node-tasks`；`/metrics/dashboard` → 同时命中 `/metrics` 与 `/metrics/dashboard`，最长者胜，两页不会同时高亮；`/ssl` 旧路由已有 redirect，实际 path 恒为 `/ssl/server`。

### D2 与菜单项比较，不再认识 route.name

`AppSidebar.vue` 改为：

```ts
const allItemRoutes = computed(() => navSections.value.flatMap((s) => s.items.map((i) => i.route)))
const activeRoute = computed(() => resolveActiveRoute(allItemRoutes.value, route.path))
function isActive(item: NavItem): boolean {
  return activeRoute.value === item.route
}
```

删除 28 行 if 链与单例特判。收益：判定输入从「手抄的 name 清单」变成「菜单自己的 route 列表」——菜单与判定同源，新增项不可能漏。

### D3 测试分两层：纯函数表驱动 + 源码守卫

- `src/utils/__tests__/sidebarActive.test.ts`（表驱动）：
  1. 四项回归：`/nodes`、`/clickhouse-config`、`/relay-gateways`、`/audit-log` 各自解析为自身；
  2. 根路径：`/` → `/`（且 `/nodes` 不会解析成 `/`）；
  3. 详情页：`/node-tasks/42` → `/node-tasks`；
  4. 前缀区分：`/metrics/dashboard` → `/metrics/dashboard`，`/metrics` → `/metrics`；
  5. 稳健性：`/nodes?cluster_id=3`、`/nodes/` 仍解析 `/nodes`；
  6. 无匹配（如 `/gone`）→ `null`。
- `src/components/__tests__/sidebarActiveGuard.source.test.ts`（源码扫描范式同 `relayActionGuide.source.test.ts`）：
  1. 从 `AppSidebar.vue` 解析全部 `route: '...'` 字面量（当前 32 项），逐项断言 `resolveActiveRoute(all, route) === route` —— 新增菜单自动纳入；
  2. `AppSidebar.vue` 不得再出现 `if (item.route === '` 形式的分支链（防止手抄清单回流）；
  3. 必须 `import { resolveActiveRoute }` 且 `isActive` 体内引用它。
  4. 断言每个菜单路由在同一全集下「有且仅有自身」被解析（防止两项同前缀互相抢高亮）。

### D4 验收：真机审计脚本，而不是只看单测

单测绿但页面上看不到是本仓库的老账（#57）。验收用 Playwright 全量点击 32 项：
- 每次点击后 `.sidebar-nav .nav-item.active` 的长度必须为 1 且文本等于点击项；
- `localStorage['sidebar.expandedSections'] = []` 后深链 `/nodes`、`/clickhouse-config`、`/relay-gateways`、`/audit-log`，断言所在分组 `aria-expanded=true` 且该组 `section-items` 可见；
- 对照组 `/upstreams` 行为不变。

## Risks / Trade-offs

- [前缀规则带来意外匹配] → 最长前缀 + `/` 精确命中两条约束已覆盖现有全部 32 项；守卫第 4 条断言「每项只解析为自身」把「两项抢同一路径」变成红灯。若将来出现真正需要共享高亮的父子菜单（当前无），显式改成 `routeNames` 数组即可，不必回退手抄清单。
- [详情页高亮范围扩大] → 仅 `/node-tasks/:id` 一类详情页存在，行为与修复前一致（原 if 链也把 `NodeTaskDetail` 归到节点任务）。
- [删除 if 链时误伤 sidebar 其它逻辑] → `isActive` 只被 `activeSectionTitle`、`scrollActiveIntoView`、模板 `:class` 三处消费，签名不变；`vue-tsc -b` + 组件测试 + 真机审计三重兜底。

## Migration Plan

单提交可整体 revert。顺序：1 纯函数 + 单测（RED→GREEN）→ 2 源码守卫（在未接线代码上 RED）→ 3 AppSidebar 接线（守卫 GREEN）→ 4 全量验证 + 真机 32 项审计 → 按用户指令提交与归档。
