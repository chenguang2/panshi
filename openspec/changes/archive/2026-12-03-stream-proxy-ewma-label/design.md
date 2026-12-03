# Design: stream-proxy-ewma-label

## 决定

| 项 | 值 |
|---|---|
| option 文案 | `延迟最小（EWMA）` |
| 取值 | `ewma`（不变） |
| 透传 | `edge_client.py` type_mapping `"ewma": "ewma"`（不变） |
| 同站参照 | UpstreamList.vue:71「延迟最小」（守卫测试钉死） |
| DNS 查询页 | `dnsLbLabel` ewma → 「延迟最小」（展示面短名，与另三算法中文并列） |

## 为什么是「延迟最小（EWMA）」而非只写中文或只写缩写

- 只写中文：熟悉 APISIX 的用户按 `ewma` 搜索/对照文档时失配
- 只写缩写：本次用户实际困惑的来源（EWMA 是行业缩写，非平台术语）
- 两者并列：与上游页语义一致（延迟最小），又保留精确标识；宽度 800px 弹窗足够

## 验证

1. `npx vue-tsc -b` 零错误
2. `npx vitest run` 相关域（无测试钉旧文案，理论零影响；跑 components + views 冒烟）
3. 真机：四层代理向导 Step2 下拉可见「延迟最小（EWMA）」并成功提交（值仍为 ewma）

## 单一事实源（扩围后）

`frontend/src/utils/loadBalanceLabel.ts`：
- `LOAD_BALANCE_DISPLAY_LABELS` / `loadBalanceLabel(algo, fallback)` —— 展示面（徽章、卡片、表格、抽屉）
- `loadBalanceOptionLabel(algo)` —— 配置下拉（`延迟最小（EWMA）`）

消费方 8 处：StreamProxyList、DnsUdpProxyList、DnsQueryList、StreamProxyViewDrawer、StreamProxyFormWizard、DnsQueryFormModal、UpstreamList（筛选 + 徽章）、UpstreamFormModal。

守卫 `utils/__tests__/loadBalanceLabel.test.ts`：8 单元断言（含四算法齐整、fallback 语义、两层口径）+ 3 源码断言（禁 .vue 内大写「EWMA」/ 禁自建 `ewma:` 映射 / EdgeClient 豁免仍保留裸值）。
