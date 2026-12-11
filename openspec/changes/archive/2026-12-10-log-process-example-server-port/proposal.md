# Proposal: log-process-example-server-port

## Why

用户核对 `log_process` 元数据示例（2026-12-10）：DNS 与四层模板缺少 `${server_port}` 字段。日志里没有监听端口就无法区分同一节点上多个监听端口（如多个 DNS/四层代理）产生的日志行。

## What Changes

`plugin_definitions.py` 中 `log_process` 的 `logs` 示例替换为用户提供的最终 JSON：三份文件模板，**DNS 与四层模板在 `${remote_addr}` 之后增加 `${server_port}`**，其余字段与顺序保持不变（HTTP 模板不含 server_port）。

## Impact

- 后端：`plugin_definitions.py` 示例数据 + 守卫测试 `test_log_process_metadata_example.py` 增 server_port 断言。
- 前端零改动（示例经既有 JSON 只读块渲染）。
