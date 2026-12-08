# Tasks: frontend-power-features

## 1. ⌘K 动作层（G4）

- [x] 1.1 TDD RED：`utils/__tests__/commandRegistry.test.ts`（注册表单点/条目形状/关键词匹配）
- [x] 1.2 `utils/commandRegistry.ts`：PaiCommand 类型 + 首批动作（暗色切换 / 待发布页 / 跳集群子页×集群动态）
- [x] 1.3 GlobalSearch.vue 双段渲染（页面/动作段头 + 跨段 ↑↓ 循环 + Enter 分发）；GREEN
- [x] 1.4 守卫 `commandRegistry.source.test.ts`（单点注册 + 双段 + 既有导航行为断言）

## 2. 待发布聚合页（G5）

- [x] 2.1 路由注册 `/pending-changes`（permission: clusters）+ 侧栏项（核心功能组·统一管理之后）+ sidebarActive 同源零登记核对
- [x] 2.2 TDD RED：页面测试（带渲染/空带折叠/失败隔离/平台级 EmptyState）
- [x] 2.3 `views/PendingChanges.vue`：逐带懒加载（并发上限 4）+ fetchAllPages + pending 口径（updated_at > published_at）+ 行内差异/发布桥接
- [x] 2.4 守卫 `pendingChanges.source.test.ts`（路由 + 侧栏 + 共享拉取工具 + 口径）

## 3. 长表单 TOC（G13）

- [x] 3.1 TDD RED：`components/__tests__/FormToc.test.ts`（items 渲染/spy 高亮/点击滚动/阈值）
- [x] 3.2 `components/FormToc.vue`（sticky rail + IntersectionObserver scroll-spy + reduced-motion 降级）
- [x] 3.3 RouteFormModal 分组锚点 + 接线；PluginEditorDrawer（表单模式）同款；阈值判定 + 校验让位
- [x] 3.4 守卫 `formToc.source.test.ts`（两表单接线钉死）

## 4. 验证与收口

- [x] 4.1 `npx vue-tsc -b` EXIT 0
- [x] 4.2 全量 vitest 零失败（负载预检 #58）
- [x] 4.3 真机三件验收：⌘K 动作执行（暗色切换/跳集群）、聚合页带渲染 + 差异/发布链路、两表单 TOC spy；亮暗双态截图
- [x] 4.4 `openspec validate --all` 0 error 收口 + tasks 勾选
