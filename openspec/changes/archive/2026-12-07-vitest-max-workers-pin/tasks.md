# Tasks

> 依据：`docs/refactoring/vitest-flakiness-investigation-2026-12-07.md`（P1）。用户批准后实施；本变更不含 spec delta（`skip_specs: true`）。

- [x] 1. `frontend/vitest.config.ts`：`test` 块加 `maxWorkers: 4`（附注释指向调查报告）【实施 2026-12-07】
- [x] 2. 验证：空载机器全量一轮——**1 failed / 3794 passed（EdgeClientUx 单例，隔离复跑 12/12 绿 → #58 模式 B 残量）、`Test timed out` 0 例、80.22s**（满足验收 ≤4 文件、0 超时）【实施 2026-12-07，日志 /tmp/opencode/vitest-pin-baseline.log】
- [x] 3. 收口：`openspec validate --all` 0 error；AGENTS.md #58 两型波动修订已随调查落稿
