# Design: log-process-metadata-example-and-dns-log-file

## D1 元数据示例（`plugin_definitions.py`）

```python
"logs": {
    "type": "object",
    "description": "日志格式模板，键为日志文件路径，值为格式配置",
    "examples": [{
        "logs/process.log": {"formats": [
            "${req_start_time#time_format,%Y%m%d%H%M%S,%03d}", "${traceid}", "${clientip}",
            "${cookie_X-EDGE-SESSIONID}", "${method}", "${uri}", "${request_time}",
            "${status}", "${upstream_addr}", "${route_id}",
        ]},
        "logs/process.dns.log": {"formats": [
            "${req_start_time#time_format,%Y%m%d%H%M%S}", "${traceid}", "${remote_addr}",
            "${protocol}", "${plugin_state.dns_upstream.questions}", "${plugin_state.dns_upstream.answers}",
            "${plugin_state.dns_upstream.addr}", "${upstream_addr}",
            "${upstream_session_time#fixdefault,0,0}", "${session_time}", "${upstream_status}",
            "${status}", "${route_id}",
        ]},
        "logs/process.stream.log": {"formats": [
            "${req_start_time#time_format,%Y%m%d%H%M%S}", "${traceid}", "${remote_addr}",
            "${protocol}", "${upstream_addr}", "${upstream_session_time#fixdefault,0,0}",
            "${session_time}", "${upstream_status}", "${status}", "${route_id}",
        ]},
    }],
    "hints": "键为日志文件名，值为包含 formats（格式串或数组）和 formats_sep（分隔符）的对象。"
             "标准三份：logs/process.log（HTTP 路由）/ logs/process.dns.log（DNS 代理）/ logs/process.stream.log（四层代理）",
}
```

- 渲染：字段类型 object → 表单模式为 JSON textarea；示例为复杂对象 → 抽屉用 JsonEditorVue 只读折叠展示（`isComplexExample` 分支），长示例可折叠不撑爆布局。

## D2 DNS 日志文件

`StreamProxyFormWizard.vue` `buildDnsConfig()`：

```ts
if (dnsEnableLog.value) {
  dnsConfig.log_process = { logs: ['logs/process.dns.log'] }   // was: logs/process.stream.log
}
```

- 回填逻辑不变（仅判 `dns_config.log_process` 是否存在）。
- 存量记录不改库；下次编辑保存即按新文件下发（D-2）。

## D3 测试

- 后端：`tests/test_plugin_definitions*.py`（若存在）或新增断言——`log_process.metadata_schema.logs.examples[0]` 含三键，且 `process.dns.log` 的 formats 含 `plugin_state.dns_upstream.questions`。
- 前端：`StreamProxyFormWizard.test.ts` 新增——DNS 勾选生成日志 → 提交载荷 `dns_config.log_process.logs == ['logs/process.dns.log']`；四层开关（stream-proxy-log-toggle）不受影响。

## D4 真机

- DNS 代理编辑勾选「生成日志」→ 保存 → 发布 → Edge 路由 `plugins.log_process.logs == ["logs/process.dns.log"]`。
- 插件元数据编辑 `log_process` → 表单「logs」字段示例可展开看到三文件模板。
