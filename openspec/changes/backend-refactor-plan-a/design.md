# Design: backend-refactor-plan-a

## B1 死代码删除清单（删除前逐项再核「全仓引用数 0」）

| # | 项 | 位置 | 处理 |
|---|---|---|---|
| 1 | `_register_proc` / `_unregister_proc` | `api/v1/cluster_install.py:138/145` | 删除（registry 由调用点直接操作） |
| 2 | `NginxAction` | `api/v1/cluster_nodes.py:45` | 删除 |
| 3 | `client_logs` 未用赋值 | `api/v1/cluster_ssl.py:732` | 改 `client_result, _ = ...` |
| 4 | `get_task_script_path` | `config/script_upload.py:34` | 删除 |
| 5 | `MASKED_PASSWORD` | `core/db_config.py:46` | 删除 |
| 6 | `EXCLUDED_TABLES` | `core/db_migration.py:40` | 删除（行为由显式表清单实现） |
| 7 | `DbBackupTargetResponse` / `RestoreListResponse` | `schemas/db_backup.py` | 删除 |
| 8 | `NGINX_CMD_LABEL` | `services/ansible_service.py:1152` | 删除 |
| 9 | `close_client` | `services/clickhouse_client.py:143` | 删除 |
| 10 | `sqlite_applicable` | `services/db_backup_service.py:714` | 删除 |
| 11 | `_strip_comment` | `services/edge_env_limits.py:30` | 删除 |
| 12 | `_current_inventory_text` | `services/inventory_service.py:323` | 删除 |
| 13 | `candidate_config` 未用解包 | `services/publish_preview.py:361` | 改 `_, candidate_edge = ...` |
| 14 | `pending_expr` / `unpublished_expr` | `services/status_counts.py:56/60` | 删除（实际用 SQL 版表达式） |
| 15 | 死 import `_edge_protocol` | `cluster_dns_proxies.py:31` / `cluster_stream_proxies.py:540` | 删除 |

保留（按策略）：`get_db_url`（运维探针用法，AGENTS #68）；`flush_context`/`connection_record`（SQLAlchemy 事件签名，#46 FP）。

## B1 F5 日志补全

`db_config.py:94`（debug）、`clickhouse_config.py:192`（debug）、`database.py:487`（warning）、`cluster_install.py:203`（debug）——仅加日志，不改控制流。

## B1 F9 `_node_route_fields` 归位

现位于 `api/v1/cluster_edge_env.py:43`，被 `cluster_install.py:484` 跨模块 import。
新位置：`services/relay_registry.py` 的 `node_route_fields(ip)`（数据源本就是该模块的路由快照）。api 两处改为引用服务层。

## B2 F3 `convert_datetime` 收敛

`app/schemas/_common.py`：

```python
def serialize_utc_datetime(v: datetime) -> str: return v.isoformat() + 'Z'
UTC_DATETIME = Annotated[datetime, PlainSerializer(serialize_utc_datetime, return_type=str)]
```

各 schema 的 `@field_serializer('...')` 换为对 `serialize_utc_datetime` 的引用（保持字段级 serializer 语义不变）。
等价性守卫：对 6 个 schema 各构造带 datetime 的实例，断言序列化结果 `endswith('Z')` 且与原输出逐字一致（除 B4 的 user 修正）。

## B2 F6 `_restore` 公共前缀

`services/edge_sync.py` 增 `restore_stream_proxy_common(target, cfg)`（name/load_balance/scheme/remote_addr/sni/status/targets/timeout/keepalive_pool 的 json 处理）。DNS 版在此之上追加 `dns_config`/`checks`；四层版保持 D3 已批的部分恢复语义。守卫：`test_dns_proxy_rollback.py` + 四层 rollback 相关用例必须全绿。

## B3 F1 CA 过期守卫（D1-B）

现状 `cluster_ssl.py:_apply_cert_chain` 的 `try` 同时包含 openssl 探测与过期判定，`except Exception: pass` 吞掉 `HTTPException(400)`。
修法：
1. `try` 只包 `detect_openssl` / `get_cert_expiry`（失败 → `logger.warning(..., exc_info=True)` 并记入 `skipped_warnings`，跳过检查）；
2. CA 过期 → `raise HTTPException(400, ...)` 在 try 外，必然穿透；
3. 发布结果附可观测提示：`publish_resource` 的 `post_version_hook` 返回值链路已支持附加字段时，把 "CA 过期检查已跳过（openssl 不可用）" 附在资源结果 `warnings`（新增可选数组，附加字段，前端忽略即兼容）。

## B3 F4 relay 清单静默失败

`relay.py:283` 的 `except Exception: pass` → `logger.warning("网关清单重写失败，inventory 可能与库不一致", exc_info=True)`；响应体新增可选 `inventory_warning` 字段（附加字段，前端忽略即兼容）。

## B4 F2 datetime `Z`

`schemas/user.py` 的 `convert_datetime` 追加 `'Z'`（或直接改用 `_common.serialize_utc_datetime`，与 B2 合并落地）。
影响：`GET /admin/users`、`GET /auth/me` 等响应 datetime 带 `Z`；前端 `parseBackendDate` 已兼容两种形态，展示不变；后端如有测试断言无 `Z` 需同步反转。

## B5 测试确定性

- `test_metrics_api.py`：`health_elapsed < 1.0` → 断言「`release` 未 set 时 `/health` 已返回」（确定性；阻塞实现会挂到 release 之后，必然失败）。
- `test_ansible_hard_kill.py`：删除 `elapsed < 6`；保留「目标进程在 `timeout=5` 内退出」的因果断言。

## 验证策略

每批：`uv run pytest -q -k "<域关键字>"` + 相关守卫；B4/B5 完成后跑全量；触及 schema 写库路径时补 `TEST_DB_BACKEND=pg` 冒烟。
