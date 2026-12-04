# Proposal

## Why

用户实测反馈「点击左侧菜单项，右面界面会变，但有的菜单项并不变化」。逐项验证 32 个菜单项后确认：**右侧内容 32/32 都正确切换**（SPA 点击、整页深链、内容指纹三种方式各验一遍），真正失效的是**菜单项自身的激活态**——以下 4 项点击后页面正确切换，但侧边栏没有任何一项高亮（`active=[]`）：

| 菜单项 | 路由 | 路由名 |
|---|---|---|
| 节点管理 | `/nodes` | `NodeList` |
| ClickHouse 配置 | `/clickhouse-config` | `ClickHouseConfig` |
| 中继区域管理 | `/relay-gateways` | `RelayGateways` |
| 审计日志 | `/audit-log` | `AuditLog` |

根因：`components/AppSidebar.vue` 的 `isActive()` 是**手写 if 链按 `route.name` 逐条枚举**（`32 nav items / 28 isActive branches`），新增页面漏登记即静默失效。同页依赖它的 `activeSectionTitle()` 随之返回 `null`，产生连带症状：**进入这 4 页不会自动展开所在分组**——实测把所有分组收起后深链 `/nodes`、`/relay-gateways`，侧边栏一项都不显示（对照 `/upstreams` 自动展开并高亮），`scrollActiveIntoView` 同样失效。

`router/navMeta.ts` 的 `pageNameMap` / `sectionMap` 是全的（面包屑、Ctrl+K 全局搜索对这 4 页正常），说明只有「侧边栏激活判定」这一条链靠手抄枚举——这正是 #53 类漂移的典型温床。

主 spec `sidebar-layout` 早已要求「the current active page SHALL be highlighted in the sidebar」与「the active route's section SHALL always be expanded」，本次是实现回归修复 + 把判定规则收紧为不会漂移的形态。用户裁决方案 A（2026-12-04）。

## What Changes

- 新增纯函数 `src/utils/sidebarActive.ts` 的 `resolveActiveRoute(routes, path)`：**路径最长前缀**决定激活项——`/` 仅精确命中；其余按 `path === route || path.startsWith(route + '/')` 取最长匹配（`/node-tasks/123` 详情页自然沿用列表项；`/metrics` 与 `/metrics/dashboard` 由最长前缀区分）。
- `AppSidebar.vue` 删除 28 分支的 `isActive()` if 链，改为「菜单项路由全集 → `resolveActiveRoute` → 与 `item.route` 比较」；`activeSectionTitle()` / `scrollActiveIntoView` 不改（它们消费 `isActive`，自动恢复）。
- 新增纯函数单测（表驱动：根路径 / 四项漏登记回归 / 详情页 / 指标前缀区分 / 无匹配 / 带 query 或尾斜杠的稳健性）。
- 新增源码守卫：解析 `AppSidebar.vue` 全部 `route: '...'`（当前 32 项），逐项断言「在该路径下解析出的激活项恰为自身」；并断言 if 链不得回流、必须引用 `resolveActiveRoute`。新增菜单项自动被覆盖，无需登记。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

- `sidebar-layout`：新增需求「侧边栏激活项由路径推导」（ADDED，不改写既有场景）：激活判定 SHALL 由当前路径与菜单项路径的最长前缀匹配推导，SHALL NOT 依赖手工维护的路由名清单；每个菜单项 SHALL 在自身路径下被判为激活；详情页沿用所属列表项。

## Impact

- 新增：`src/utils/sidebarActive.ts`、`src/utils/__tests__/sidebarActive.test.ts`、`src/components/__tests__/sidebarActiveGuard.source.test.ts`
- 修改：`src/components/AppSidebar.vue`（`isActive()` 函数体 + import，约 −30/+6 行）
- 视觉零变化（激活态的样式与 DOM 类名不变）；不涉及后端、权限键、features.yaml
- 验证面：纯函数单测 + 源码守卫 + 全量 vitest + `vue-tsc -b` + 真机 32 项逐一点击审计（激活项恒为 1 且等于点击项）+ 分组全收起后深链四页自动展开
