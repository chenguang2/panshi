# Proposal: pending-changes-feature-gate（待发布聚合页 features.yaml 开关）

## Why

用户指令（2026-12-08）：待发布聚合页也要像 `database_management` 一样在 features.yaml 中可配置。现状该页是**静态路由 + 恒显示侧栏菜单**，部署方无法按需关闭（例如不关心发布聚合的部署嫌菜单冗余，或希望隐藏跨集群只读视图）。

## What Changes

新特性键 `pending_changes`（features.yaml，默认 `true` = 现状行为不变），四层接线按 AGENTS #61：

1. **后端（`KNOWN_FEATURES`）**：白名单加入 `pending_changes`（严格校验防拼写；`/system/features` 透出）。
   - 端点级门控 **N/A（有意，需在 design 记录理由）**：本页无自有 API，纯前端只读聚合（`GET /clusters`、各域列表端点、发布编排）；各域端点已由自身特性键门控（`stream_proxy`/`ssl_cert`/`task_center` 等），本页不拥有任何需门控的写路径。
2. **前端路由**：`PendingChanges` 从静态 `Layout` children 迁入 `featureRouteMap.pending_changes`（关闸后路由不注册 → 深链落 catch-all 占位）。
3. **侧栏菜单**：`AppSidebar` 的「待发布聚合」条目加 `feature: 'pending_changes'`。
4. **执行路径**：⌘K 动作注册表（`utils/commandRegistry.ts`）的「打开待发布聚合页」按 `featuresStore.has('pending_changes')` 门控（否则命令面板仍能跳到已关闭页面）。

## 决策记录

- D-1：默认 `true`（显式 opt-out 语义与 `database_management` 同款「未列出即 true」约定？——**核对**：KNOWN_FEATURES 中的键未配置时按 `feature_enabled` 缺省 true，行为与现状一致）。
- D-2：不做「页内按域裁剪」（某些域特性关闭时隐藏对应行）：属独立议题，当前页对关闭域会显示 0 行，不产生错误数据。
- D-3：菜单/路由/命令三处同时门控，不引入第二个开关。

## Capabilities

### 新增

- `pending-changes-feature-gate`：本页部署级开关契约。

## Impact

- `backend/features.yaml`（+1 键）、`backend/app/core/features.py`（KNOWN_FEATURES）、`frontend/src/router/index.ts`（路由迁移）、`components/AppSidebar.vue`（feature 键）、`utils/commandRegistry.ts`（动作门控）、相应测试与守卫。
- 风险：低——默认开启，关闭时仅隐藏入口（无数据/迁移影响）。
