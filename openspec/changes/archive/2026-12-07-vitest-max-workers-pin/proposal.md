# Proposal

## Why

前端全量 vitest 在本机（16 核）默认并发 15 worker 下与常驻后台负载争抢 CPU/内存，轮换性假红（vitest-flakiness-investigation-2026-12-07 §三：同机同负载 A/B 实测，默认 15 worker 28 文件/54 例失败 vs `--maxWorkers=4` 4 文件/4 例失败、5s 超时类 29 → 0）。vitest 4 非 watch 模式默认 worker 数 = 核数 − 1（源码 `getDefaultThreadsCount`），对这台常驻非空载的开发机是错配值。

## What Changes

- `frontend/vitest.config.ts` 的 `test` 块新增 `maxWorkers: 4`，把全量跑的并发从「核数−1（=15）」钉到 4。
- 不改 `testTimeout`（默认 5000ms 保持不变——调查结论：超时不是日常轮换的主因，放大预算反而钝化真实回归反馈）。
- 不改任何测试文件与生产代码。

## Capabilities

### New Capabilities

（无——本变更只调前端测试运行器并发配置，无系统行为变化。）

### Modified Capabilities

（无——工具配置变更，不触及任何 spec 行为；已设 `skip_specs: true`。）

## Impact

- `frontend/vitest.config.ts`：+1 行配置。
- 运行影响：全量时长 160s（A/B 实测值），失败假红面从 28 文件缩到 4 文件以内；单文件/触碰文件定向跑不受影响（并发上限仅约束文件级并行度）。
- 依据与数据：`docs/refactoring/vitest-flakiness-investigation-2026-12-07.md`。
