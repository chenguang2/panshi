# Tasks

## 1. 纯函数 + 表驱动单测（TDD）

- [x] 1.1 RED：新建 `src/utils/__tests__/sidebarActive.test.ts`，按 design D3 六组断言（四项回归 / 根路径 / 详情页 / 指标前缀区分 / 带 query 与尾斜杠 / 无匹配）；跑测红（`Failed to resolve import "../sidebarActive"`，模块不存在，RED 证据）
- [x] 1.2 GREEN：新建 `src/utils/sidebarActive.ts` 实现 `resolveActiveRoute`；1.1 复跑 **45/45 全绿**

## 2. 源码守卫（TDD 红先行）

- [x] 2.1 新建 `src/components/__tests__/sidebarActiveGuard.source.test.ts`：解析 `AppSidebar.vue` 全部 `route: '...'`，逐项断言解析为自身；断言无 `if (item.route === '` 分支链；断言 import 与 `isActive` 接线；断言每项独占解析。在未接线代码上跑 **2 项红**（if 链仍在 + 未引用 `resolveActiveRoute`；33 条路径断言此时已绿，证明缺陷在组件接线而非规则）
- [x] 2.2 接线后守卫 + 纯函数 **80/80 全绿**（含 32 项全覆盖断言）

## 3. AppSidebar 接线（删除手抄清单）

- [x] 3.1 `isActive()` 改为 `activeRoute.value === item.route`（新增 `allItemRoutes` / `activeRoute` computed），删除 28 行 if 链与特判
- [x] 3.2 `AppSidebar.test.ts` 25 例先红后绿——首版把 computed 放在 `initExpandedSections()` 之后触发 TDZ（`Cannot access 'activeRoute' before initialization`，组件挂载即崩），改为紧邻 `navSections` 之后声明后 **105/105 全绿**

## 4. 验证与收口

- [x] 4.1 `cd frontend && npx vue-tsc -b` EXIT 0
- [x] 4.2 `npx vitest run --maxWorkers=4`：3756/3760 与 3753/3760 两轮失败集完全不重叠（备份向导/集群列表/路由列表/四层代理 → 节点弹窗/路由弹窗/统一管理/中继区域/用户列表），六个文件隔离复跑 **151/151 全绿** → 环境波动（#58），无回归
- [x] 4.3 真机审计（脚本 `/tmp/opencode/sidebar-active-audit.mjs`）：**点击 32/32 通过**（激活项恒为 1 且等于点击项，修复前 4 项为 0）；`expandedSections=[]` 后深链 `/nodes`→核心功能、`/clickhouse-config`→监控、`/relay-gateways`→运维管理、`/audit-log`→系统管理，四页均自动展开且高亮；对照组 `/upstreams` 不变；详情页 `/node-tasks/1`、`/node-tasks/999` 均保持「节点任务」激活
- [-] 4.4 待用户「commit」指令 范围复核 + `git diff --cached` 对照撰写提交信息；提交后复验（#316）

## Workflow follow-up

- 归档（openspec archive + push）按用户指令执行，不在本任务内
