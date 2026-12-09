# stream-proxy-log-toggle Specification

## Purpose

四层代理（proxy_type=normal）提供「生成日志」开关（log_enabled，默认 0）。开关为 1 时发布载荷携带 plugins.log_process（logs/process.stream.log）；为 0/NULL 时平台不发送 plugins。开关随备份保留、随 Edge 导入回填、随版本回滚恢复；DNS 代理的日志开关（dns_config.log_process）不受影响。

## Requirements

### Requirement: 四层代理「生成日志」开关

四层代理（`proxy_type=normal`）SHALL 提供「生成日志」开关（`log_enabled`，0/1，默认 0 = 不生成）。开关为 1 时，发布载荷 SHALL 携带 `plugins.log_process = {"logs": ["logs/process.stream.log"]}`；为 0/NULL 时平台 SHALL NOT 发送 `plugins`（不管理 Edge 侧插件）。开关值 SHALL 随集群备份/导出保留、随 Edge 导入回填（Edge 路由存在 `plugins.log_process` → 1）、随版本回滚恢复。

#### Scenario: 默认不生成日志

- **WHEN** 新建四层代理未勾选「生成日志」
- **THEN** 发布载荷无 `plugins` 键，Edge 侧不因平台新增日志插件

#### Scenario: 勾选后发布生成日志

- **WHEN** 勾选「生成日志」并发布
- **THEN** Edge 流路由 `plugins.log_process.logs` = `["logs/process.stream.log"]`，且差异预览在发布前可见该变更

#### Scenario: 编辑回填与取消

- **WHEN** 编辑 `log_enabled=1` 的代理
- **THEN** 复选框为勾选态；取消勾选并发布后平台不再发送 plugins

#### Scenario: 导入与回滚往返

- **WHEN** 从 Edge 导入带 `plugins.log_process` 的流路由，或回滚到含 `log_enabled=1` 的版本
- **THEN** 平台记录 `log_enabled=1`

#### Scenario: DNS 代理不受影响

- **WHEN** DNS 代理发布/回滚（其日志开关在 `dns_config.log_process`）
- **THEN** 行为与现状完全一致（本开关仅作用于 normal 类型）
