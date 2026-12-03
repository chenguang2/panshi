# Proposal: stream-proxy-ewma-label

## Why

四层代理向导的负载均衡算法下拉把 EWMA 裸写为 `EWMA`（StreamProxyFormWizard.vue:234），而同站上游管理页同一算法的用户可见文案是「延迟最小」（UpstreamList.vue:71，且有守卫测试钉死）——同一算法三种叫法（向导 `EWMA` / 上游页 `延迟最小` / DNS 查询页 `EWMA`），用户需查缩写含义（2026-12-03 用户询问「EWMA 代表什么」的实际暴露）。

## What Changes

- 四层代理向导 `load_balance` 下拉 option 文案：`ewma` 由 `EWMA` → **`延迟最小（EWMA）`**（配置控件保留缩写括注供识别）。
- DNS 查询结果页算法标记映射：`ewma` 由 `EWMA` → **`延迟最小`**（2026-12-03 用户追加要求；展示面与「轮询 / 一致性哈希 / 最少连接」中文短名并列，与上游管理页「延迟最小」完全一致）。
- **口径两层（本变更确立）**：配置下拉 = `延迟最小（EWMA）`；展示标记（徽章 / 卡片 chip / 筛选）= `延迟最小`。展示面四算法一律中文短名，长度一致。
- **扩围（2026-12-03 用户追问「列表页卡片还是 ewma」暴露）**：该标签映射实际在前端存在 **8 份重复实现**，其中 4 处仍是裸 `EWMA`（StreamProxyList / DnsUdpProxyList / StreamProxyViewDrawer / DnsQueryFormModal）。已全部收口到**单一事实源 `frontend/src/utils/loadBalanceLabel.ts`**（展示面 `loadBalanceLabel` 中文短名 + 配置下拉 `loadBalanceOptionLabel` 带缩写括注），8 处消费方全部改为引用，并新增源码守卫 `utils/__tests__/loadBalanceLabel.test.ts`（禁 .vue 内出现大写「EWMA」字面量与自建 `ewma:` 映射；EdgeClient 裸值透传豁免）。
- 纯文案变更：不触及取值、透传（`ewma` → Edge `type: ewma` 不变）、默认值、校验、布局。
- 不改 Edge 直连页（EdgeClient.vue 的两处裸 `ewma` 属 Edge API 原始值透传表单，其余选项同样裸值，形态一致）。

## Capabilities

**Modified Capabilities**: 无（纯文案对齐，无 spec 级行为变化；`.openspec.yaml` 置 `skip_specs: true`）。既有 `延迟最小` 文案约定已由 UpstreamList 守卫测试钉住，本变更使向导与之对齐。

## Impact

- `frontend/src/components/StreamProxyFormWizard.vue` 一行 option 文案
- `frontend/src/views/DnsQueryList.vue` 一行映射值 + `DnsQueryList.test.ts` 三处断言文案（按批准后语义反转）
- 上游管理页「延迟最小」（含守卫测试）保持不变，成为展示面唯一短名的既有锚点
