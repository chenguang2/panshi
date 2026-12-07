# Proposal

## Why

本机实测：空闲态 uvicorn 实例（无请求、无操作）仍持续消耗 CPU——清理僵尸后保留的年轻实例各烧 ~25%（瞬时），历史实例生存期均值 35–43%（`docs/refactoring/vitest-flakiness-investigation-2026-12-07.md` §八.1）。多实例部署时浪费放大（本机曾 13+ 实例 ≈ 4–5 核持续被吞）；对生产常驻部署（网关机/服务器）是真实资源占用与容量干扰。

## What Changes

- **诊断阶段**：建立最小可控环境（单实例空载、固定端口），逐一排除候选热源并归因：
  1. relay 快照刷新循环（`relay_registry` / lifespan `_relay_refresh_loop` 30s TTL）
  2. ClickHouse 采集/查询循环（`clickhouse_client` / metrics）
  3. metrics/仪表盘轮询任务
  4. uvicorn `--reload` watcher（watchfiles，WSL inotify 行为待区分）
  5. 审计/日志后台任务、其他 lifespan 注册任务
- **修复阶段**：按诊断结果落地（任务占位，候选形态 = 空闲降频/退避、feature 门控、reload watcher 排除规则、生产部署去 `--reload` 确认）。
- 不改正常负载下的采集频率语义（可观测性优先）。

## Capabilities

### New Capabilities

（无——性能诊断与后台任务调优，无 spec 行为变化。）

### Modified Capabilities

（无——`skip_specs: true`。）

## Impact

- `backend/app`（lifespan / 后台循环 / 可能的 features.yaml 门控）
- 诊断工具 py-spy 仅本机临时安装（国内镜像，约定 #「国内网络环境」），不入库
- 依据：调查报告 §八.1；本变更为诊断先行——修复任务在诊断结论出来前为占位
