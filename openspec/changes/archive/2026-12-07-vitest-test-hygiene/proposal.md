# Proposal

## Why

前端全量 vitest 的中等负载轮换假红（每轮 2–5 个文件、隔离复跑全绿）主因是**测试代码的时序假设**而非并发设置：① 单次 `flushPromises` 后立即断言，而断言对象落在真实定时器（防抖 300ms、进度循环 30/400ms sleep）或更深的异步链上；② 260 个测试文件仅 25 个有 `afterEach` 清理，带 `setInterval`/防抖定时器的组件跨用例存活，幽灵调用按墙钟落点污染后续用例的断言窗口——失败集因此逐轮漂移、互不重叠。并发钉到 4（vitest-max-workers-pin）只消灭超时类；本变更根治模式 B。依据：`docs/refactoring/vitest-flakiness-investigation-2026-12-07.md` §二.4 / §四。

## What Changes

- 新增共享测试 helper：`afterEach` 统一「unmount 挂载过的 wrapper + `vi.restoreAllMocks()`」（落点仿 `__tests__/helpers/aTableStub.ts` 先例），供各测试文件显式引入。
- 轮换名单高频文件改造（首批 4 个）：`UserList.pagination` / `useClusterUtils` / `CaCertList` / `CentralList`——单次 flush 后断言改为 `vi.waitFor` 条件等待（仓内已有 4 处 `timeout: 5000` 先例），挂载泄漏补清理。
- `CaCertList` 剪贴板用例作为首个解剖样本（两轮独立全量红、静态链路必绿的矛盾，先定因再改）。
- 防抖/真实定时器路径改 fake timers + `advanceTimersByTime`（消除对墙钟的依赖）。
- 评估 `useClusterUtils.ts:883`（30ms）与 `:1090`（400ms）两处产品代码真实 sleep 能否改条件等待——**评估先行、按判据决定是否动产品代码**，动则单批单 commit。

## Capabilities

### New Capabilities

（无——测试工程治理，无系统行为变化。）

### Modified Capabilities

（无——不改任何 spec 行为；已设 `skip_specs: true`。）

## Impact

- `frontend/src/__tests__/helpers/`（新增 1 个 helper 文件）+ 首批 4 个测试文件 + 后续批次按轮换名单扩展。
- 可能触及 `src/composables/useClusterUtils.ts` 两处 sleep（仅当评估判据通过，独立批次）。
- 验收基线：全量 3 轮 × `--maxWorkers=4`，失败集收敛到 0（或仅剩经隔离复跑证实的稳定回归）；`vue-tsc -b` 不受影响（纯测试文件改动）。
