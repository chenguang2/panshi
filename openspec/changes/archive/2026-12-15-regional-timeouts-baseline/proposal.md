# Proposal

## Why

2026-12-15 对照确认：活动库（上海局）全部 5000x 上游配置了 12/12/12 超时（50023 为 300s），与生成器基线「不下发超时」不一致；且活动库 `50001-config-js` 的 server_port 修正未落库（恢复副本有）。用户裁决：**12/12/12 是有意的**，作为生成器新基线；`50023/50085/50095` 三条独立路由的超时（300/12/12）也纳入工具配置——生成范围由 24 条扩至 27 条，使生成输出与现网库完全一致。

## What Changes

- `regionalConfig.ts`：
  - 新增 `REGIONAL_BASE_TIMEOUTS`（12/12/12）作为默认基线超时——未显式传 `opts.timeouts` 时自动下发（`RegionalOptions.timeouts` 显式值仍可覆盖）
  - 新增 `REGIONAL_BASE_STANDALONE`：3 条独立路由基线定义（50023：三节点 `10.128.216.160/161/162:8333` + 300s 超时 + ws；50085：`10.3.73.141:85` + 12s；50095：`10.3.67.195:9005` + 12s），`generateRegionalRoutes` 末尾追加生成（server_port vars、无插件、log_process 按文档附加）
  - 生成总数 24 → **27**，与现网库 5000x 系列完全一致；头注「范围外」说明更新
- `Tools.vue`：路局配置生成的高级参数默认展开、超时默认 12/12/12（生成器侧基线兜底，UI 值仅作覆盖）
- 测试夹具 `fixtures/shanghai-regional-routes.json` 从当前活动库重建（24 → 27 条，含 timeout 字段）；`regionalConfig.test.ts` 断言同步（27 条/超时基线/50023 三节点 300s/独立路由无插件仅差 log_process）

## Capabilities

### New Capabilities

### Modified Capabilities

- `regional-route-config-generator`: 生成清单 24→27 条（纳入 50023/50085/50095 独立路由）、上游基线含 12/12/12 超时（50023 为 300s）、交付说明含独立路由上游与说明更新。
