# Tasks: backend-refactor-plan-a

## B1 机械一致性

- [x] 1.1 删除 17 项死代码（设计表 1–15）+ `_edge_protocol` 死 import
- [x] 1.2 4 处 best-effort `except` 补日志（不改变控制流）
- [x] 1.3 `_node_route_fields` 迁 `services/relay_registry.node_route_fields`，api 两处改引用
- [x] 1.4 定向回归：`-k "migration or backup or inventory or status_counts or publish_preview or cluster_install or cluster_nodes or clickhouse or edge_env"`

## B2 单点收敛

- [x] 2.1 新建 `schemas/_common.py`（`serialize_utc_datetime` + `UTC_DATETIME`），6 文件 11 处改引用
- [x] 2.2 等价性守卫：6 schema 序列化快照断言（含 `Z` 后缀）
- [x] 2.3 `edge_sync.restore_stream_proxy_common` 抽公共前缀，DNS/四层 `_restore` 改调用
- [x] 2.4 定向回归：dns/stream rollback + schemas

## B3 正确性

- [x] 3.1 RED：过期 CA 发布应 400（当前必失败）
- [x] 3.2 GREEN：F1 try 范围收窄 + 穿透 + 探测失败 warning + 发布结果 warnings
- [x] 3.3 F4 relay 清单渲染失败 warning（+ 响应可选字段）
- [x] 3.4 定向回归：ssl publish/rollback、relay

## B4 契约（D2-A）

- [x] 4.1 `schemas/user.py` datetime 补 `Z`（并入 `_common`）
- [x] 4.2 反转/更新受影响断言 + 前端展示核对（parseBackendDate 兼容）

## B5 测试治理

- [x] 5.1 `test_metrics_api` 事件循环纯度改确定性断言
- [x] 5.2 `test_ansible_hard_kill` 去墙钟上界
- [x] 5.3 全量 `uv run pytest -q` + PG 冒烟 + `openspec validate`
