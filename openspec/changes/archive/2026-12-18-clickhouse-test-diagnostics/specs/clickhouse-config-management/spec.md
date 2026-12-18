# clickhouse-config-management Delta

## MODIFIED Requirements

### Requirement: 连接测试

系统 SHALL 提供按已存连接测试（`POST /connections/{id}/test`）与未保存表单测试（`POST /connections/test`）两种方式；测试 MUST NOT 修改连接参数、MUST NOT 触发缓存失效（`invalidate()`）；请求密码留空且指定已存连接时 SHALL 用其已存密码。测试成功 SHALL 同时校验指标表结构（存在 `otel_metrics_gauge` + `otel_metrics_sum` 或 `metrics_samples` + `metrics_indexes`），响应 SHALL 返回 `detected_schema`（`otel` / `metrics` / `unknown`）：连接成功但库内未识别到任何指标表 SHALL 判定 `ok: false`，`error` 说明缺少哪些表，`detected_schema: "unknown"`。按已存连接测试完成后，系统 SHALL 将本次结果作为操作元数据（`last_test_ok` / `last_test_at` / `last_test_error`）记录到该连接条目并落盘，该记录 MUST NOT 触发缓存失效。测试失败原因 SHALL 转译为中文主文案与排查建议（`error`），并保留驱动原始输出（`error_detail`）。

#### Scenario: 测试成功与失败均如实返回
- **WHEN** 调用测试端点（目标不可达或密码错误）
- **THEN** 返回 `{ok: false, error: <中文主文案+排查建议>, error_detail: <原始错误>, detected_schema: null|unknown}`，HTTP 不视为服务端错误
- **AND** 密码不可解密时 error SHALL 明确提示"重新录入密码"

#### Scenario: 测试不落盘
- **WHEN** 任意测试请求完成
- **THEN** 连接参数字段（name/host/port/database/user/password_enc/connect_timeout）与缓存版本 MUST NOT 变化
- **AND** 测试结果元数据（`last_test_*`）的留痕写入不受此限（见「测试结果留痕」场景）

#### Scenario: 测试结果留痕
- **WHEN** 按已存连接测试完成（成功或失败）
- **THEN** 该连接条目 SHALL 记录 `last_test_ok`、`last_test_at`（naive UTC）与 `last_test_error`（失败主文案，截断 200 字），供列表「上次测试」列与激活确认弹窗使用
- **AND** 未保存表单试连（无可解析的已存 id）MUST NOT 产生留痕

#### Scenario: 连接成功且识别到指标表
- **WHEN** 测试连接到可达库且库内存在 OTel 指标表或 metrics_* 指标表
- **THEN** 响应 `ok: true` 且 `detected_schema` 为 `otel` 或 `metrics`（同库两套都有时按 `metrics` 优先）

#### Scenario: 连接成功但未识别到指标表
- **WHEN** 测试连接 `SELECT 1` 成功但库内不存在任何可识别的指标表
- **THEN** 响应 `ok: false`、`detected_schema: "unknown"`，`error` 中文说明需要 OTel 三表或 metrics_* 两张表，`error_detail` 含当前库表摘要
- **AND** 按已存连接测试时留痕 `last_test_ok=false` 与对应 `last_test_error`
