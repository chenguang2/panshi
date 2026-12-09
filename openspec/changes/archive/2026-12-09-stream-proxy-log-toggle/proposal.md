# Proposal: stream-proxy-log-toggle（四层代理「生成日志」开关）

## Why

用户指令（2026-12-09）：四层代理设置中增加与 DNS 代理（UDP）同款的「生成日志」选项，默认不勾选；勾选后开始生成请求日志。

现状差异：DNS 代理把开关存在 `dns_config.log_process`，发布时经 `build_dns_plugins` 转成 Edge `plugins.log_process`；四层代理（`proxy_type=normal`）的发布载荷 `_build_stream_proxy_candidate` **完全不构造 `plugins`**，模型也没有可存日志开关的字段（`ps_stream_proxy` 无 plugins / log 相关列）。因此需要：新增存储字段 + 发布载荷 + UI 勾选 + 往返一致（导入/回滚/漂移）。

## What Changes

1. **新列 `log_enabled`**（`ps_stream_proxy`，Integer 0/1，默认 0）：`COLUMN_MIGRATIONS` 幂等迁移（AGENTS #118），PG 方言冒烟（#31）。schema（Create/Update/Response）同步。
2. **发布载荷**：`_build_stream_proxy_candidate` 在 `log_enabled` 为真时附 `plugins.log_process = {"logs": ["logs/process.stream.log"]}`（与 DNS 同款日志文件与形态）；关闭时不发 `plugins`（保持现状语义，避免覆盖 Edge 侧已存在的其它插件——**开关关闭 = 平台不管理 plugins**）。
3. **UI**：`StreamProxyFormWizard` 普通四层代理（非 DNS）高级配置区新增复选框「生成日志（四层代理请求日志）」，默认不勾选；编辑时按 `log_enabled` 回填。查看抽屉显示该状态。
4. **往返一致**：
   - Edge 导入 normal stream 路由时识别 `plugins.log_process` → 落 `log_enabled=1`（此前导入完全丢弃 plugins）；
   - 回滚白名单补 `log_enabled`（AGENTS #18 同模型双形态：恢复清单两域同步核对）；
   - 漂移检测沿用 `stream_proxy` 类型（normalize=identity），基线开始含 plugins 后自动纳入对比；补充多节点均匀性与候选预览用例。

## 决策记录

- D-1（推荐）新列 `log_enabled`；不把开关塞进 `dns_config`/`description` 等既有 JSON（语义污染、导入导出易错）。
- D-2（推荐）日志文件沿用 DNS 的 `logs/process.stream.log`，便于统一采集/归档；如希望四层独立成 `logs/process.stream.log` 之外的路径可改。
- D-3（推荐）开关放在**高级配置区**；基础区保持简洁（DNS 的勾选在其专属 DNS 区，四层无对应专属区）。
- D-4（推荐）「关闭」= 平台不发送 `plugins`（不主动关闭 Edge 侧日志插件）；与 DNS 语义一致（DNS 关闭也不发 log_process）。

## Capabilities

### 新增

- `stream-proxy-log-toggle`：四层代理日志开关契约。

## Impact

- 后端：model + COLUMN_MIGRATIONS、schema、publish_preview、rollback 白名单、edge_import_service、测试（含 PG 冒烟）。
- 前端：StreamProxyFormWizard（复选框/回填/提交）、StreamProxyViewDrawer（展示）、守卫/组件测试。
- 数据：新列默认 0，对存量零影响；发布行为仅在有勾选时变化。
