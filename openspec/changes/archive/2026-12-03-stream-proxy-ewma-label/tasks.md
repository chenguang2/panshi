# Tasks: stream-proxy-ewma-label

- [x] 1.1 StreamProxyFormWizard.vue option 文案 `EWMA` → `延迟最小（EWMA）`
- [x] 1.2 真机验证：向导 Step2 下拉显示新文案、提交后 `load_balance` 仍为 `ewma`
- [x] 1.3 `npx vue-tsc -b` 零错误 + 相关 vitest 冒烟绿
- [x] 1.4 DNS 查询结果页 `dnsLbLabel` ewma → 「延迟最小」+ 测试三处断言同步（2026-12-03 用户追加）
- [x] 1.5 扩围收口：新建 `utils/loadBalanceLabel.ts` 单一事实源，8 处消费方全部改用（含仍裸写 EWMA 的 StreamProxyList / DnsUdpProxyList / StreamProxyViewDrawer / DnsQueryFormModal）
- [x] 1.6 源码守卫 `utils/__tests__/loadBalanceLabel.test.ts`（8 单元 + 3 源码断言），防第 9 份映射漂移
- [x] 1.7 真机验证：四层代理卡片显示「延迟最小」、DNS UDP 卡片中文算法名、全页无裸 EWMA；`--maxWorkers=4` 相关域 145/145 绿
