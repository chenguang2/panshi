# pending-changes-feature-gate Specification

## Purpose

待发布聚合页的部署级入口开关（features.yaml `pending_changes`）：默认开启（opt-out），关闭时侧栏菜单 / 路由 / ⌘K 三处入口同时消失；本页无自有 API，端点可达性仅由各域自身特性键与权限决定。

## Requirements

### Requirement: 待发布聚合页部署级开关

待发布聚合页 SHALL 受 features.yaml 特性键 `pending_changes` 控制（缺省/未列出 = 开启，opt-out 语义与既有 `feature_enabled` 一致）。开启时侧栏菜单、路由、⌘K 动作均可用；关闭时三者 SHALL 全部不可达（菜单隐藏、路由不注册、命令动作不出现）。

本页 SHALL NOT 引入端点级后端门控——该页无自有 API（只读聚合既有集群域端点），其数据端点由各域自身特性键门控；本页开关只控制展示入口。

#### Scenario: 默认开启（键缺省或 true）

- **WHEN** features.yaml 未配置 `pending_changes` 或配置为 true
- **THEN** 侧栏显示「待发布聚合」、路由可直达、⌘K 动作可检索

#### Scenario: 关闭后入口全部消失

- **WHEN** features.yaml 配置 `pending_changes: false`
- **THEN** 侧栏菜单隐藏、`/pending-changes` 深链不落页、⌘K 不再出现「打开待发布聚合页」

#### Scenario: 热加载恢复

- **WHEN** 键改回 true 后刷新页面
- **THEN** 三处入口全部恢复（免重启）

#### Scenario: 端点不受本开关影响

- **WHEN** `pending_changes` 关闭时直接调用各域列表/发布端点
- **THEN** 可达性仅由各域自身特性键与权限决定（本开关不参与）
