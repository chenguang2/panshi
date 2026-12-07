# Design

## Context

调查报告定性模式 B 的两个机制：断言跑在真实定时器落地前（墙钟预算敏感）+ 泄漏挂载的定时器跨用例污染 mock 调用记录（落点随墙钟漂移）。并发降低不改变这两个机制，只降低触发概率；根治需要测试代码不再依赖墙钟时刻表。

## Goals / Non-Goals

- **Goals**: 全量 3 轮零轮换假红；测试对 CPU 负载不敏感（满载/空载结果一致）；同一断言的等待从「时序赌注」变为「条件等待」。
- **Non-Goals**: 不追求一次改完 260 个文件——按轮换名单频率分批（触碰才改之外的存量不动）；不改测试语义/断言内容本身；不动 E2E（Playwright）。

## Decisions

- **D1 · helper 显式引入而非全局注入**：vitest setupFiles 全局注入 afterEach 会波及 260 文件（部分文件有自己的清理语义，盲注入可能引入新干扰）；先例（aTableStub）也是显式 import。轮换名单文件首批接入，其余触碰才改。
- **D2 · 条件等待统一 `vi.waitFor`**：与仓内既有 4 处 `timeout: 5000` 先例同构；不用裸 `for` 轮询 + sleep（回到墙钟赌注）。默认预算 1000ms 在 4-worker 空载机器上足够，敏感用例显式 5000ms。
- **D3 · fake timers 只用于防抖路径**：`UserList` 300ms 搜索防抖、`useDebouncedSearch`——测试内 `useFakeTimers` + `advanceTimersByTime(300)` 把墙钟依赖变确定性推进。不用 fake timers 覆盖整文件（挂载链里 antd 组件对真实定时器有隐式依赖，全局 fake 易引入新假红）。
- **D4 · 产品代码 sleep 评估判据**：`useClusterUtils.ts:883/1090` 两处 sleep 若仅为「让 UI 有机会绘制」的节流（不承担正确性语义），改 rAF/条件等待安全；若承担进度事件的节奏语义（前端渲染节流防抖），保持不动并在 helper 层用 fake timers 消化。**评估结论写进 tasks 勾选项，允许「决定不改」**。
- **D5 · 批次按风险排序**：批 1 = helper + CaCertList 解剖（只读定因，不改代码）；批 2 = 高频 4 文件改造 + 全量 3 轮验收；批 3 = vi.waitFor 默认预算名单核查（13 个文件）；批 4 = 防抖 fake timers；批 5 = 产品 sleep 评估（可能空批）。每批独立 commit 独立可回滚。

## Risks / Trade-offs

- `vi.waitFor` 会拖慢单用例（条件满足即返回，通常 +几十 ms；超时场景 +预算）——接受：只在断言竞态名单内引入，不全量铺开。
- 解剖 CaCertList 可能发现产品代码真 bug（如剪贴板降级路径）——那它就从「测试治理」转「缺陷修复」，单独立子任务，不混入 helper 批次。
- afterEach 补 unmount 可能暴露既有用例间的隐式依赖（前一个用例的泄漏状态被后一个用例「依赖」）——批 2 逐文件跑验证，出现即当文件内回归处理，不静默放宽。

## Open Questions

（无——D4 的评估判据已内置，允许空批收场。）
