## Purpose

特性开关配置文件 `features.yaml` 的热加载：按文件 mtime 变化自动重载，无需重启进程；热加载失败降级（features-hot-reload-hardening）——运行中配置手改出错不再终止进程，沿用上一份可用配置。

## Requirements

### Requirement: features.yaml 热加载

系统 SHALL 通过 `backend/app/core/features.py` 的 `get_features()` 实现 `features.yaml` 热加载：每次调用 SHALL 检查文件 mtime，mtime 变化时 SHALL 重新读取、校验、缓存；mtime 未变化时 SHALL 返回缓存值。配置文件被删除时 SHALL 返回默认空配置。

**失败语义（features-hot-reload-hardening）**：内存已有可用配置时（运行中热加载），解析或校验失败 SHALL 记录一次告警（stderr，含「沿用上一份可用配置」指引）并 SHALL 沿用内存中的上一份可用配置（进程 SHALL NOT 退出），且失败文件的 mtime SHALL 记入缓存（同一坏文件不逐请求重试告警），文件再次修改后 SHALL 自动恢复重载；内存无可用配置时（启动/首载），解析或校验失败 SHALL 打印具体错误并以 `sys.exit(1)` 终止（fail-fast 防拼写错误，保持既有行为）。

#### Scenario: 文件修改后自动生效

- **WHEN** 修改 `features.yaml` 使 mtime 发生变化后再次调用 `get_features()`
- **THEN** 系统 SHALL 重新读取文件，返回新配置

#### Scenario: 文件未变化时使用缓存

- **WHEN** `features.yaml` 的 mtime 未变化时重复调用 `get_features()`
- **THEN** 系统 SHALL 返回缓存值，不重复读取文件

#### Scenario: 配置文件被删除

- **WHEN** `features.yaml` 不存在
- **THEN** 系统 SHALL 返回默认空配置

#### Scenario: 配置非法时终止（首载）

- **WHEN** 进程首载（内存无可用配置）读到解析或校验失败的 `features.yaml`
- **THEN** 系统 SHALL 打印具体错误并调用 `sys.exit(1)` 终止进程

#### Scenario: 运行中改坏文件沿用上一份可用配置

- **WHEN** 服务运行中 `features.yaml` 被改出未知键或语法错误后任一调用触发热加载
- **THEN** 进程 SHALL 存活，接口 SHALL 返回上一份可用配置，stderr SHALL 出现「沿用上一份可用配置」告警

#### Scenario: 修正文件后自动恢复

- **WHEN** 坏文件被修正保存后再触发 `get_features()`
- **THEN** 新配置 SHALL 生效（无需重启）

#### Scenario: 坏文件期间不逐请求刷屏

- **WHEN** 坏文件未修正期间连续多次触发 `get_features()`
- **THEN** 「沿用上一份可用配置」告警 SHALL 仅出现一次（失败 mtime 记账）
