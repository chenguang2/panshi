# log-process-metadata-example-and-dns-log-file Specification

## Purpose

插件元数据 log_process 的 logs 字段示例为三份标准日志文件模板（HTTP/DNS/四层），且各代理形态写入对应文件：DNS 代理写 logs/process.dns.log，四层代理写 logs/process.stream.log。

## Requirements

### Requirement: log_process 元数据示例与各形态日志文件

插件元数据 `log_process` 的 `logs` 字段示例 SHALL 为三份标准日志文件的对象模板（`logs/process.log` / `logs/process.dns.log` / `logs/process.stream.log`，各含 formats 数组）。DNS 模板与四层模板的 formats SHALL 在 `${remote_addr}` 之后包含 `${server_port}`（同一节点多监听端口的日志可区分）；HTTP 模板 SHALL NOT 包含 `${server_port}`。DNS 代理（UDP）勾选「生成日志」时 SHALL 写入 `logs/process.dns.log`；四层代理（normal）SHALL 写入 `logs/process.stream.log`。

#### Scenario: 元数据示例三文件模板

- **WHEN** 打开插件元数据 `log_process` 编辑表单
- **THEN** `logs` 字段示例展示三份标准文件及各自 formats（DNS 模板含 `plugin_state.dns_upstream.*` 与 `${server_port}`，四层模板含 `${server_port}`，HTTP 模板不含）

#### Scenario: DNS 生成日志写入 dns 文件

- **WHEN** DNS 代理勾选「生成日志」并保存/发布
- **THEN** `dns_config.log_process.logs == ["logs/process.dns.log"]`，Edge 插件同值

#### Scenario: 四层代理文件不变

- **WHEN** 四层代理勾选「生成日志」并发布
- **THEN** `plugins.log_process.logs == ["logs/process.stream.log"]`
