# route-form-modal-state-reset Specification

## Purpose

路由编辑弹窗每次打开视为全新会话：子组件（高级匹配）内部状态随会话重挂载复位，插件组选择在新建分支显式清零——杜绝上一路由的条件与插件组勾选跨会话残留并写入数据。

## Requirements

### Requirement: 路由弹窗子组件状态不得跨会话存活

路由编辑弹窗每次打开 SHALL 视为全新会话：`RouteAdvancedMatch` 的内部状态（条件行、JSON 编辑器内容与模式）SHALL NOT 从上一个编辑会话残留。实现方式为按会话重挂载（`:key`）；会话内的「防误清」守卫行为保持不变。

#### Scenario: 先编辑带条件路由再编辑无条件路由

- **WHEN** 编辑带 2 条 vars 的路由并进入高级匹配，关闭后改为编辑 `vars=[]` 的路由并进入高级匹配
- **THEN** 高级匹配显示 0 条条件（不是上一路由的条件）

#### Scenario: 会话内防误清守卫不受影响

- **WHEN** 同一会话中用户正在编辑条件行、父组件回传瞬时空值
- **THEN** 会话内正在编辑的条件不被清除（既有守卫行为保持）

### Requirement: 新建路由不得继承上一会话的插件组选择

visible watch 的新建分支 SHALL 重置 `pluginConfigIds`，使「编辑带插件组的路由 → 新建路由」流程中插件组 tab 为空、提交载荷 `plugin_config_ids` 为 `[]`。

#### Scenario: 编辑带插件组的路由后新建路由

- **WHEN** 编辑 `plugin_config_ids` 非空的路由 A，关闭后点新建路由并保存
- **THEN** 新路由的 `plugin_config_ids` 为 `[]`，不含 A 的插件组
