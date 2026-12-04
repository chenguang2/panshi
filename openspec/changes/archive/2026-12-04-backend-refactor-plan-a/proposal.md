# Proposal: backend-refactor-plan-a

依据：`docs/refactoring/backend-refactoring-prompt-2026-12-03.md` 阶段 0 盘点
`docs/refactoring/backend-audit-plan-a-2026-12-03.md`（F1–F10）。用户已批准 D1-B、D2-A 与全部推荐。

## Why

阶段 0 盘点发现 1 个 P1 正确性缺陷（CA 过期发布守卫被 `except Exception: pass` 吞掉，实际从未生效）、3 个 P2（user datetime 缺 `Z`、`convert_datetime` 11 份重复、relay 清单重写失败静默）、若干 P3（17 项死代码、2 处墙钟断言、静默异常无日志、DNS/四层 rollback 公共前缀重复、跨模块私有函数依赖）。

## What Changes

- **B1 机械一致性**：删除 17 项死代码（vulture + 全仓零引用双证，见审计 §3 F10）；4 处 best-effort `except` 补日志；`_node_route_fields` 从 `api/v1/cluster_edge_env.py` 迁到 `services/relay_registry.py`。
- **B2 单点收敛**：`convert_datetime` 11 份实现收敛为 `app/schemas/_common.py` 单一 validator（补等价性守卫）；DNS/四层 `_restore` 公共前缀抽 helper（D3 部分恢复语义不变）。
- **B3 正确性**：修 F1——CA 过期守卫穿透 `except`（D1-B：追加探测失败 warning 日志 + 发布结果可观测提示）；F4——网关清单渲染失败不再静默。
- **B4 契约**：F2/D2-A——`schemas/user.py` 的 datetime 序列化补 `Z`（与其余 10 处一致）。**契约变更（已获批准）**：`GET /admin/users*`、`GET /auth/me` 等返回的 datetime 从无后缀变为带 `Z` 的 ISO 8601 UTC；前端 `parseBackendDate` 两种形态均按 UTC 解析，展示不变。
- **B5 测试治理**：`test_metrics_api` 的事件循环纯度断言改为确定性（release 未 set 时 `/health` 必须返回）；`test_ansible_hard_kill` 去掉 `elapsed < 6` 墙钟上界，改进程退出因果断言。

## Capabilities

`skip_specs: true`（除 B4 的 datetime 序列化标记外，无 spec 级行为变化；B4 已按 D2-A 批准并在此登记为契约变更）。

## Impact

- `backend/app/**`（约 20 文件）；`backend/tests/**`（2 个测试文件 + 新增/更新守卫）
- 无数据库列变更、无迁移、无新依赖
