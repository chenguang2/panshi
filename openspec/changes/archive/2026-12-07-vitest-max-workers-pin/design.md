# Design

## Context

调查报告 `docs/refactoring/vitest-flakiness-investigation-2026-12-07.md` 已定性两类波动：模式 A（极端负载下挂载链撞 5s testTimeout，15 worker 实测 29 例）与模式 B（断言竞态 + 泄漏定时器，中等负载下每轮 2–5 文件轮换，与并发设置无关）。本变更只消灭模式 A 的触发面：把并发从 15 钉到 4。

## Goals / Non-Goals

- **Goals**: 全量跑并发确定性（不再随核数推导）；模式 A（超时假红）清零；单 worker RSS 200–560MB × 15 的内存峰值压到 ×4。
- **Non-Goals**: 不修模式 B（断言竞态归 `vitest-test-hygiene` 变更）；不动 testTimeout；不动 CI/E2E（Playwright 自起 Vite，与本配置无关）。

## Decisions

- **D1 · `maxWorkers: 4` 而非 `fileParallelism: false`（串行）**：A/B 实测 4 worker 已把超时类清零、失败面缩到断言竞态残量；串行全量时长涨 5–8 倍且历史一轮 `--no-file-parallelism` 也漂过（0–3 例），收益边际。
- **D2 · 写死 4 而非按核数公式**：本开发机 16 核但常驻非空载；并发上限的目的是「确定性」，公式化（核数/2 等）会让上限随环境漂移。4 = A/B 实测值，也为未来换机器保留一个需显式复核的常量。
- **D3 · 不动 `testTimeout`**：轮换日志 6 份中超时计数为 0，超时只在极端负载成批出现；P0（机器清场）+ 本变更后极端负载触发面已消失，放大超时反而掩盖真实回归。

## Risks / Trade-offs

- 4 worker 在空闲 16 核机上并非吞吐最优（全量 ~160s，可能还能更快）——接受：确定性优先于极限速度，全量时长本就不是开发反馈回路的热点（定向触碰文件跑才是）。
- 若未来测试文件数翻倍，4 worker 时长线性上涨——届时按当年 A/B 复测再调常量（顺带核对 AGENTS #58）。

## Open Questions

（无。）
