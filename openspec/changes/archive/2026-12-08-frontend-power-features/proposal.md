# Proposal: frontend-power-features（批次③）

## Why

现代化差距分析（docs/refactoring/modernization-gaps-2026-12-08.md）功能层三项：

- **G4 ⌘K 只有导航**：GlobalSearch（Ctrl+K，DefaultLayout 全局挂载）已通导航跳转（collectNavEntries → router.push），但无动作层——「切暗色」「去某集群的路由页」「看待发布」等高频操作仍需多步点击。调研共性：Linear/Supabase 的面板 = 导航 + 动作双段。
- **G5 待发布散在 9 页**：`pending_publish`（updated_at > published_at，#264）散在各资源页 chips，运维发版前无法一眼回答「现在总共有哪些待发布、分布在哪些集群」；Traefik Hub 的 Pending changes 聚合审阅是同领域直接对标。
- **G13 长表单无锚点**：RouteFormModal / PluginEditorDrawer 字段多且纵向长（≥8 分组或 ≥2 屏），无分组锚点导航；APISIX 新版 FormSection + sticky TOC + scroll-spy 是同领域可抄形态。

## What Changes

1. **⌘K 动作层升级**（G4，纯增量）：新增集中式命令注册表（utils/commandRegistry.ts，单点注册禁散注册），GlobalSearch 面板改「页面 / 动作」双段渲染；首批动作 = 暗色切换（接批次① data-theme 桥）、跳集群子页（输入集群名过滤 → 路由/节点/上游深链）、待发布聚合页跳转。动作框架不开放给业务页自行注册（v1 收敛，避免散注册失控）。
2. **待发布聚合页**（G5，纯前端聚合、后端零改动）：新页 `/pending-changes`（复用 `clusters` 权限键，不新增权限键），集群分带 × 资源域分组行；pending 判定复用各列表数据（updated_at > published_at）；行内接既有「差异预览」（publish-preview API）与「发布」（executePublish）；逐带懒加载（并发上限 4，单页 page_size=500）。
3. **长表单 TOC**（G13）：共享 `FormToc.vue`（右侧 sticky 锚点 + scroll-spy），挂 RouteFormModal 与 PluginEditorDrawer 表单模式；显示阈值 = 分组数 ≥6 或表体滚动高 ≥2 屏；字段集分组语义先行（为分组补锚点 id）。

## 决策记录

- D-1（本变更）：⌘K 动作 = **集中注册表**（单点），v1 不开放页面级散注册——动作集中可发现、可守卫；后续按需再开放。
- D-2（本变更）：聚合页权限复用 `clusters` 键（聚合视图 = 集群域数据的只读重组 + 既有发布动作），不新增权限键 → 不动 test_security_guard / permissionGroups。
- D-3（本变更）：聚合页不做服务端聚合端点（后端零改动纪律）；代价 = 逐带懒加载的首屏延迟，以骨架 + 渐进填充兜底。
- D-4（本变更）：TOC 阈值 = 分组数 ≥6 或表体高 ≥2 屏；两表单都超阈（实测核对），两处都挂。

## Capabilities

### 修改

- `power-features`（新能力）：⌘K 动作层、待发布聚合页、长表单 TOC 的契约与接线。

## Impact

- 改 GlobalSearch.vue + 新 utils/commandRegistry.ts；新页 PendingChanges.vue + 路由 + 侧栏项（permission: clusters，#61 四层：静态核心页无 feature gate、④ 执行路径 = 页面自身）；FormToc.vue 新组件 + 两表单接线；无后端、无 API 变更。
- 风险：GlobalSearch 既有键盘导航行为保持（升级不替换）；聚合页首屏懒加载节奏；表单锚点 id 需与既有校验滚动共存。
