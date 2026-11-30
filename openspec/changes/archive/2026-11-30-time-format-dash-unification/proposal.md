# Proposal

## Why

全站时间展示两套形态并存无语义逻辑：slash 线（`formatDateOnly` 纯日期 + `formatDateTime` 含秒，约 50 处消费方）与 dash 线（`formatDate`/`formatDateTimeDash`，审计/备份/DNS查询/用户管理）。同为纯日期，路由创建时间是 `2026/11/05`、用户创建时间是 `2026-07-22`——历史演化产物。用户裁决按分析建议统一：**以 dash 为准**（datetime 场景已 dash 主导且不可逆，只有 date-only 归 dash 才能全站单一形态）。

## What Changes

- **`formatDateOnly` 改产出 dash** `YYYY-MM-DD`（单点，RouteList 创建时间、SSL 有效期×3、版本管理、zip 内容、StreamProxy 抽屉、相对时间回落等 10+ 消费方自动跟随）。
- **`formatDateTime` 改产出 dash 含秒** `YYYY-MM-DD HH:mm:ss`（单点，44 处消费方自动跟随：节点详情/Ansible 清单/自启动/静态资源/EdgeEnv/节点任务/ClickHouse/四层代理/中继网关/统一管理）。
- **设计稿 10 份示例数据 slash → dash**（routes/upstreams/central/plugin-groups/plugin-metadata/static-resources/ansible-inventory/server-certs/global-rules/edge-env；设计↔实现一一对应）。
- 测试反转：`format.test.ts` slash 断言、`TimezoneDisplaySentinel.test.ts`。
- **零行为变化**：时区语义（Asia/Shanghai、naive UTC 解析）不动，纯字符形态。

## Capabilities

### Modified Capabilities

- `mockup-parity-verification`：ADDED requirement「时间展示形态统一」——全站时间字符形态 SHALL 为 dash 家族（`YYYY-MM-DD`、`YYYY-MM-DD HH:mm[:ss]`），SHALL NOT 出现 slash 日期。

## Impact

- `frontend/src/utils/format.ts`：两函数实现（parseBackendDate 语义不动）。
- `frontend/src/utils/__tests__/format.test.ts`、`frontend/src/views/__tests__/TimezoneDisplaySentinel.test.ts`：断言反转。
- `docs/ui/Live-Artifact-5/proposal-c/*.html`：10 份设计稿示例日期。
- 验证：定向 vitest + grep 全仓无残留 slash 日期渲染 + 真机抽查路由/SSL/节点详情三处。
