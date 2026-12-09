# Proposal: log-process-metadata-example-and-dns-log-file

## Why

用户指令（2026-12-09）：

1. 插件元数据中 `log_process` 的 `logs` 字段示例替换为真实三文件格式模板（`logs/process.log` / `logs/process.dns.log` / `logs/process.stream.log` 各自 formats 数组）——现状示例只有单文件、字段集也少，无法照抄。
2. DNS 代理（UDP）勾选「生成日志」时，日志文件改为 `logs/process.dns.log`（现状误用四层的 `logs/process.stream.log`）；四层代理保持 `logs/process.stream.log`（stream-proxy-log-toggle 已定）。

## What Changes

1. `backend/app/config/plugin_definitions.py` → `log_process.metadata_schema.logs`：
   - `examples[0]` 替换为用户提供的三文件对象（path → `{formats: [...]}`）；
   - `hints` 补一句三份标准文件用途（HTTP / DNS / 四层）。
2. `frontend/src/components/StreamProxyFormWizard.vue`：DNS「生成日志」写入 `dns_config.log_process = { logs: ['logs/process.dns.log'] }`（原 `process.stream.log`）。
3. 测试：前端向导断言 DNS 勾选后载荷文件为 `process.dns.log`；后端 `metadata_schema` 示例形状断言（三键存在、每项含 formats 数组）。

## 决策记录

- D-1：`logs` 字段示例取用户 JSON 的**内层对象**（字段语义 = path → 格式配置；外层 `logs` 键是元数据根的一部分，不应在字段示例里再包一层）。
- D-2：仅改 DNS 写路径的日志文件名；DNS 已有配置（旧值 process.stream.log）不迁移——再次保存/发布时按新值下发；如需批量纠正存量由用户按需发布。
- D-3：四层代理日志文件维持 `logs/process.stream.log`（与用户示例一致）。

## Capabilities

### 修改

- `log-process-metadata-example-and-dns-log-file`：插件元数据示例与 DNS 日志文件契约。

## Impact

- 后端 1 个定义文件 + 断言；前端 1 处载荷 + 1 个用例；无 schema/迁移。
