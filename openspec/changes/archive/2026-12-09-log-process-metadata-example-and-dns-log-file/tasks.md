# Tasks: log-process-metadata-example-and-dns-log-file

## 1. 元数据示例（D1）

- [x] 1.1 `log_process.metadata_schema.logs.examples[0]` 换为三文件模板 + hints 补三份用途
- [x] 1.2 后端断言（三键 + DNS formats 含 plugin_state 字段）

## 2. DNS 日志文件（D2）

- [x] 2.1 向导 `buildDnsConfig` 写入 `logs/process.dns.log`
- [x] 2.2 前端用例（DNS 勾选 → 载荷文件为 dns.log）

## 3. 真机与收口（D4）

- [x] 3.1 真机：元数据表单示例可见三文件（含 plugin_state 字段）；DNS 编辑保存载荷 `dns_config.log_process.logs == ["logs/process.dns.log"]`（Edge 发布腿因本机不可达集群未实测，载荷与 build_dns_plugins 透传由后端用例覆盖）
- [x] 3.2 后端相关测试 + 前端 vue-tsc/全量 vitest 零失败 + validate 收口
