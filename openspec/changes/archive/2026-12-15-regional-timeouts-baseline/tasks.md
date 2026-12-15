# Tasks

## 1. TDD 红灯

- [x] 1.1 夹具从当前活动库重建（24 → 27 条，含 timeout 字段）
- [x] 1.2 `regionalConfig.test.ts` 断言更新：27 条 / 基线超时 12/12/12（50023=300）/ 独立路由仅差 log_process / config-js vars 例外 / markdown 与 proxy_rewrite 范围计数——先验证失败

## 2. 实现（绿灯）

- [x] 2.1 `regionalConfig.ts`：`REGIONAL_BASE_TIMEOUTS`（12/12/12）+ `REGIONAL_BASE_STANDALONE`（50023/50085/50095 基线定义）+ `generateRegionalRoutes` 默认超时与独立路由生成（总数 27）+ 头注更新（设计修订：normalizeInput 取消——提取正则天然跳过空白行，页面原型验证后确认无需该函数）
- [x] 2.2 `Tools.vue`：高级参数默认展开、超时默认 12/12/12（生成器侧基线兜底：未传 timeouts 时用基线）
- [x] 2.3 `config/toolHelp.ts` 路局配置生成条目补充超时基线说明（如有该条目）

## 3. 验证

- [x] 3.1 `regionalConfig.test.ts` 全绿；`Tools.test.ts` 回归全绿
- [x] 3.2 `npx vue-tsc -b` 通过
- [x] 3.3 一致性复验：生成器输出 vs 活动库全字段比对（预期仅剩三类已声明差异：log_process / config-js vars / 50001-main 14 vs 16）
