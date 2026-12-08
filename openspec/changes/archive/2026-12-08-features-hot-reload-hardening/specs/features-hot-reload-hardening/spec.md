# 变更影响：features-hot-reload-hardening

## ADDED Requirements

### Requirement: features.yaml 热加载失败降级

features.yaml 的 mtime 热加载（`get_features()` / `get_branding()`，已有可用配置在内存时）遇解析或校验失败 SHALL 记录一次告警并沿用内存中的上一份可用配置，SHALL NOT 使进程退出；失败文件的 mtime SHALL 记入缓存（同一坏文件不逐请求重试告警），文件再次修改后 SHALL 自动恢复重载。启动/首载（内存无可用配置）遇坏文件 SHALL 维持打印错误并退出（fail-fast 防拼写错误，现状不回退）。

#### Scenario: 运行中改坏文件不杀后端

- **WHEN** 服务运行中 features.yaml 被改出未知键/语法错误后任一请求触发 get_features
- **THEN** 进程存活、接口返回上一份可用配置、stderr 出现「沿用上一份可用配置」告警

#### Scenario: 修正后自动恢复

- **WHEN** 坏文件被修正保存后再触发 get_features
- **THEN** 新配置生效（无需重启）

#### Scenario: 启动期严格不变

- **WHEN** 进程首载（内存无可用配置）读到坏文件
- **THEN** 打印具体错误并退出（现状行为）

#### Scenario: 不逐请求刷屏

- **WHEN** 坏文件未修正期间连续多次触发 get_features
- **THEN** 告警仅出现一次（mtime 记账）
