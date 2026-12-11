# Tasks: log-process-example-server-port

- [x] 1.1 `plugin_definitions.py` 的 `log_process` logs 示例替换为最终 JSON（DNS/四层补 `${server_port}`）
- [x] 1.2 守卫测试断言：DNS 与四层 formats 含 `${server_port}`、HTTP 不含；三文件键与字段顺序不变
- [x] 1.3 真机：插件元数据编辑抽屉中示例展示新字段；后端相关用例 + 全量收口
  as-built：抽屉「配置插件 - log_process」的 JSON 示例区含 server_port/process.dns.log/process.stream.log（DOM 实测）；后端全量 3400 passed
