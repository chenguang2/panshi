# Tasks

> 执行口径：`BATCH_LIMIT=2`，本轮实施 **B1（组 2）→ B3（组 3）**，严格 TDD（RED→GREEN→重构，AGENTS #16）；每批独立提交，commit message 对照 `git diff --cached` 实写。组 4/5 为登记项，不在本轮预算内。
> 通用验证命令：后端定向 `cd backend && uv run pytest <定向> -q`；前端 `cd frontend && npx vue-tsc -b`；改动文件 `npx eslint <files>`；收口全量见各批末条。

## 1. B0 基线与守卫体检（已完成 2026-12-02，证据见审计文档）

- [x] 1.1 全量基线五件套：pytest 3221 passed / PG 冒烟 12 passed / vue-tsc 0 error / vitest 3625+5（3 稳定 2 波动，已定性）/ build 绿
- [x] 1.2 静态工具：vulture 505 候选、knip 116 行（真死 12 项）、jscpd 7.63%（Python 健康）
- [x] 1.3 28 维审计 + 文档产出 `docs/refactoring/fullstack-audit-2026-12-02.md`

## 2. 批次 B1 · 机械一致性（双端，低风险，先行）

> 影响文件：backend `core/audit_hook.py`、`main.py`、`tests/test_code_review_p2.py`；frontend `components/SslGenerateDialog.vue` + 其测试、`utils/export.ts`（删）、`api/ssl.ts`、`api/streamProxy.ts`、`composables/useCardClusterGrouping.ts`、`composables/useTopologyPopover.ts`、`types/index.ts`、`e2e/helpers/destructiveFlow.ts`、knip 内部使用组 4-5 文件；docs `AGENTS.md`（#45/#91 两行）
> 行为变化：无（FE-19 为健壮性守卫；删除项均零引用）。契约敏感项 BE-12 已移出本批（见组 5）
> 验证命令：`cd frontend && npx vue-tsc -b && npx vitest run --maxWorkers=4`；`npx eslint <改动文件>`；`npm run build`；后端定向 `uv run pytest -k 'audit or route_map' -q`
> 回滚方式：revert B1 单一提交
> 预计行数：删 ≈260 / 增 ≈20

- [x] 2.1 BE-11：删 ROUTE_MAP 重复键（audit_hook.py:127）与被 SKIP 遮蔽的 migrate-stream 死条目（:149）
- [x] 2.2 BE-17：main.py lifespan 4 处 `except Exception: pass` 改 `logger.warning(..., exc_info=True)`
- [x] 2.3 BE-20：删除 `test_code_review_p2.py:73-75` 零价值用例（行为已由同文件翻转测试覆盖）
- [x] 2.4 FE-19：SslGenerateDialog `headerChips` 改 `props.clusters?.find` + 11.1 批测试挂载补 `clusters: []`（RED=基线 3 失败，GREEN=回绿；定向跑该测试文件）
- [x] 2.5 FE-07：删除 `src/utils/export.ts` 整文件
- [x] 2.6 FE-08：删 api/ssl.ts:20-32（deleteSslCertificate、publishSslCertificate）与 api/streamProxy.ts:12-31（delete/publish/rollback/deleteHistory 4 个）
- [x] 2.7 FE-09/10/11/12：删 needsCardPaging、RELAY_CODE_PATTERN/RELAY_CODE_ERROR_MSG、StreamProxyTarget、e2e interceptBatchDelete；UpstreamTarget 去 export；knip「仅内部使用」组（ACCENT_DEFAULT/clusterDisplayLabel/showNameConfirm/BRANDING_DEFAULTS）去 export 关键字
- [x] 2.8 DOC-3：AGENTS #45 改记「已收敛（2026-12-02 复核）」
- [x] 2.9 DOC-4：AGENTS #91「16 张」→「31 页」
- [x] 2.10 B1 收口：vue-tsc + vitest 全量（预期 3628 passed / 0 failed）+ eslint 0 新增告警 + build 绿 + 后端定向绿；提交

## 3. 批次 B3 · 正确性缺陷（后端为主，TDD）

> 影响文件：backend `api/v1/cluster_install.py`、`services/ansible_service.py`、`api/v1/cluster_install.py`/`cluster_edge_env.py`/`cluster_nodes.py`/`edge_autostart.py`/`cluster_stream_proxies.py`（单例消费）、`services/node_task_service.py`、`schemas/ssl.py` + `services/cert_generator.py` 调用面 + `services/edge_import_service.py`、`api/v1/cluster_export.py`、`api/v1/system.py`、`api/v1/clusters.py`、`api/v1/cluster_nodes.py`、`api/v1/cluster_upstreams.py`、`api/v1/upstreams.py`、`services/cluster_backup.py`、`api/v1/node_tasks.py`；各配回归测试
> 行为变化：无对外契约变化（page_size>500 由 200 变 422 = #54 既定标准；备份 created_at 时钟修正为 UTC——如判属冻结面见 design D6 开关）
> 验证命令：每项先 RED；定向 `uv run pytest -k 'cluster_install or ansible or ssl or export or backup or node_task or page_size' -q`；PG 冒烟 `TEST_DB_BACKEND=pg PG_DSN=postgresql://postgres:postgres@localhost:5432/test_panshi uv run pytest tests/test_pg_dialect_smoke.py -q`（触及写路径必跑，#31）
> 回滚方式：revert B3 提交（B1 不受影响）
> 预计行数：增 ≈280（含测试）/ 删 ≈25

- [x] 3.1 BE-01 RED：写 5 条失败用例——流启动/SSH 执行瞬间 `db.in_transaction() is False`（patch `_run_ansible_stream`，#248；审计行落库断言）
- [x] 3.2 BE-01 GREEN：cluster_install 4 条流 `return StreamingResponse` 前 + cancel_install SSH 前补 `await db.commit()`（对齐 :354 先例），5 用例转绿 + 既有 test_cluster_install 33 passed
- [x] 3.3 BE-02 RED：失败用例断言 `get_ansible_runner_service()` 单实例（3 条失败）
- [x] 3.4 BE-02 GREEN：ansible_service 增模块级单例；5 个 api 模块 `_ansible_service` 改绑单例（保留变量名兼容 monkeypatch）；node_task_service 直连 services 层单例（消 :1184 反向 import）；test_ansible_service 91 passed + 五模块定向 403 passed
- [x] 3.5 BE-03：校验器去 openssl、create 端点 to_thread 探测、edge 导入 `_batch_detect_ssl_algorithms` 批量预探测（RED 4 failed → GREEN；ssl/edge_import/create_contract 回归 147 passed）
- [x] 3.6 BE-04/05：cluster_export `_build_workbook`、system `_audit_xlsx` + 归档 CSV 构建/写盘改 to_thread（RED 3 failed → GREEN；excel/audit 回归 49 passed）
- [x] 3.7 BE-08：5 端点 `page_size` 补 `Query(ge=1, le=MAX_PAGE_SIZE)`（RED 5 failed → GREEN 6 passed；clusters/upstreams sweep 175 + node sweep 184 passed）
- [x] 3.8 BE-09：cluster_backup `created_at` 改 naive utcnow（FakeDatetime 钉死口径；backup export/import/import_datetime 回归 47 passed）
- [x] 3.9 BE-10：node_tasks `uploaded_at` mtime 转 UTC 墙上时间（真实 mtime + TZ=+0800 钉死；node_task sweep 254 passed）
- [x] 3.10 B3 收口：后端全量 `uv run pytest -q`（对基线 3221 只增不减、0 failed）+ PG 冒烟 12 passed + 前端三件套（vue-tsc/vitest 全量/build，预期 0 failed）+ 定向 e2e（`bash scripts/e2e-isolated.sh --spec 'install|backup'` 如命中受影响 spec）；提交

## 4. 后续批次（本轮 BATCH_LIMIT 外，登记不实施）

- [x] 4.1 B2 单点收敛（2026-12-02 第二轮实施，提交 0ed98bac）：FE-01~05（`as any` ×7 清零，纯类型层）+ XL-02/04/07/08（types Route+5/Node+4 补登记、utils/dnsConfig 单点收编三页、types/relay.ts RelayRouteMeta 单点收编五处、upstream_count 可选 + 页头容错）；补 2 条源码守卫；mockupParity r9-④ 切片随 XL-07 语义同步
- [x] 4.2 B5 测试治理（2026-12-02 第二轮实施）：BE-07（conftest 会话级 autouse，缝隙=**httpx 传输层**——首版打在 `_request` 上短路了 6 个 httpx 缝隙单元测试，已修正；全量 3263 passed 定案）、BE-13（UNAUTHENTICATED_SAMPLES +20 条：admin/users、clickhouse、autostart POST、edge-env deploy、export/backup/import、全局批量删除、clusters/my、SSL 私钥下载）、BE-21（jscpd 实测 7 文件族内重复 363 行/16.18%，属每资源语义差异非复制克隆，判定不收敛、登记不动）、FE-17（两个巨测试文件内部参数化属独立测试语义工程，另行立项不动）
- [ ] 4.3 BE-06：edge_read_env 双跑消除（先实测流事件形态再动，备选）
- [ ] 4.4 B4 巨文件治理：**判据不满足，本批为空**——论证已记录于审计文档 §5.1 维度 7 / §5.2 维度 3，无需实施

## 5. 契约变更候选（逐项等批，未批不动）

（非任务项，登记于 proposal「What Changes」末条；格式按主控提示词第 8 节）

1. XL-01 `central_management` 权限键：现状=前端可授予后端 0 门控 | 目标=后端统一管理面端点挂 `require_any_permission('clusters','central_management')` 或前端删键并入 clusters | 影响=非 admin 权限语义（403→200 或菜单项消失）
2. BE-12 ssl preview 审计跳过：现状=只读预览写 `ssl_cert_create` 审计 | 目标=SKIP_PATHS 增补 | 影响=审计轨迹少一类噪音行
3. XL-06 28 处 `detail=str(e)` 中文转译 | 影响=错误文案变化（英文裸异常→中文可行动）
4. XL-10 EdgeAutostart inventory 兜底 `?? false` → 「未知不禁用」 | 影响=竞态窗口内操作可用性
5. FE-06 ClickHouseConfig `.link-btn` 删 scoped 回落 style.css 单点 | 影响=该页文本按钮 padding/hover 向全站基准对齐（视觉微调）
