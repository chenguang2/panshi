# 磐石 Gateway 全面体检 · 优化机会清单（2026-12-17）

> 体检基线：仓库 HEAD `6010879b`，基于代码实读 + 部署/CI 配置 + `docs/refactoring/` 既有审计文档。
> 范围：后端（FastAPI / SQLAlchemy / SQLite+PostgreSQL）、前端（Vue 3 + AntDV + Vite）、部署与 CI。
> 局限：未做生产环境压测与渗透测试；涉及生产运行形态的结论均标注「需确认」。
> 归属：`docs/refactoring/`（AGENTS.md 关键约定 #12）。

---

## 1. 优化机会清单（按优先级排序）

| 维度 | 问题（现状与证据） | 影响（风险/收益） | 优先级 | 建议动作与验证方法 |
|---|---|---|---|---|
| 安全 | 管理后台未见 TLS 配置：`deployment/panshi-backend.service` 直接 `uvicorn --port 8000`，`develop/`、`product/` 启动脚本无 `ssl_certfile`；仓库内未发现前置反代配置 | 若生产环境没有前置 HTTPS 反向代理，登录口令、JWT、配置明文经内网传输，可被嗅探 | **P0（需确认）** | 确认是否已有 nginx TLS 终结：`curl -I https://<管理地址>` 与查 nginx 配置；没有则补反代 TLS 或 uvicorn 证书 |
| 可靠性 | 发布缺少自动收敛机制：`publish_to_nodes` 逐节点推送失败后只写 `last_publish_status="partial"` + 失败明细；`main.py` 的后台任务只有 `_relay_refresh_loop` 和 `db_backup_service.backup_scheduler_loop`，漂移检测（`drift_detection.py`）仅由端点手动触发 | 节点离线时发布成功一半，节点恢复后长期带旧配置，流量行为不一致；只能靠人记得点「重发/漂移检测」 | **P1** | 增加定时只读漂移巡检（先覆盖启用中继/核心集群）+ 失败节点自动重试（带退避）或恢复上线触发；验证：发布时断一个节点，恢复后观察是否自动对齐 |
| 可靠性/架构 | 全部关键并发态都在进程内：`maintenance._migration_lock`、`relay.py::_INFLIGHT`、`auth.py::_login_failures`、relay 路由快照；当前 `systemd` 为单 uvicorn 实例（未见 `--workers`） | 现状安全，但一旦加 `--workers` 或水平扩容，迁移锁失效、限流分进程、快照分叉，属隐性炸弹 | **P1** | 把「必须单实例/单 worker」写成部署约束并在启动时加文件锁校验拒绝多实例；验证：同时起两个实例看是否被启动检查拦截 |
| 安全 | 会话 token 存 `localStorage`（`frontend/src/api/index.ts`），仓库内未见安全响应头中间件（CSP/X-Frame-Options/X-Content-Type-Options grep 0 命中）；现有 `v-html` 点（`ansi.ts`）已做 `escapeHtml` | XSS 一旦出现即可窃取 24h 有效 JWT；缺 CSP/防点击劫持属纵深防御缺口 | **P1** | 加安全响应头中间件（CSP 可先 Report-Only）；评估 httpOnly cookie 或缩短 token 寿命；验证：`curl -sI http://localhost:12344/health` 看响应头 |
| 可观测性 | 平台自身无 `/metrics`、无慢请求/慢查询日志；`/health` 恒返回 `{"status":"ok"}` 不校验数据库。现有 `app.log` 有 `request_id` 与轮转、审计日志完整 | 出故障只能靠 grep 日志；DB 挂起、迁移锁阻塞、慢接口无数据可看 | **P1** | `/readyz` 加 DB ping + 当前活动库标识；中间件记录 >500ms 请求并带 `rid`；验证：`curl /health`、人为锁库看 `/readyz` 是否转红 |
| 工程化 | 质量门禁未生效：仓库只有 `.gitlab-ci.yml`（注释写明待迁 GitLab），无 `.github/`；CI 缺前端 eslint/prettier、后端 ruff/mypy、PG 冒烟（`test_pg_dialect_smoke.py` 靠手动触发）、依赖漏洞扫描；前端 CI 用 `--no-file-parallelism` 串行跑 280 个测试文件 | 项目主要靠多会话/LLM 维护，守卫测试是核心资产，CI 不跑等于靠自觉；PG 方言回归易漏 | **P1** | 先落 GitHub Actions 等价位流水线（或尽快迁 GitLab），补 PG smoke job、`pip-audit`/`npm audit`、前端 lint；验证：开 PR 看是否自动全绿及首轮耗时 |
| 性能 | `EdgeClient._request` 每次调用顶层 `httpx.get/post/put`（新建客户端，无连接池）；`publish_to_nodes` 用 `for node` 逐节点串行 `asyncio.to_thread` | 3 节点分发时延叠加；节点超时（5/10/30s）时请求被线性拖长 | **P2** | 改共享 `httpx.Client` 连接池；节点级并发（`gather`，保留日志顺序）；验证：发布计时 + `ss` 看连接复用数 |
| 工程化/数据 | 无 Alembic，靠 `migrate.py` 手写 `COLUMN_MIGRATIONS` + `_ensure_index` 清单，漏登记即启动崩；SQLite/PG 双栈靠纪律与手动 PG 冒烟 | 改表/新增列在旧库或 PG 上出错概率高 | **P1/P2** | 先加自动校验测试（`Base.metadata` 与迁移清单/现有库列双向比对），中长期评估 Alembic；验证：对比当前库 `PRAGMA table_info` 与模型定义 |
| 性能/数据 | 生产若为 SQLite（需确认：systemd 写 PG 连接、但已知生产实际用 SQLite）：单写者 + `busy_timeout=5000`；PG 引擎 `_create_async_engine(url)` 未配 `pool_size/max_overflow`（默认 5） | 并发发布/任务日志写入时易遇锁等待，日志中曾间接出现 `database is locked` 类问题 | **P2** | 明确生产 DB 选型；显式配置连接池；日志聚合 `database is locked` 告警；验证：`EXPLAIN`/压测并发写 + grep 日志 |
| 性能/规模 | 列表模糊搜索用 `%term%` + `ilike` 全表扫描，复合过滤/排序（`publish_status` 子查询 join）无复合索引；当前 1600 路由规模可接受 | 数据量增长到万级后列表与计数变慢 | **P2（规模触发）** | 到万级再评估 FTS5/pg_trgm 或搜索字段白名单；验证：`EXPLAIN QUERY PLAN` + 10k 行造数压测 |
| 前端性能 | 构建产物 `ts.worker` 6.9MB、`editor.api` 3.6MB、`PluginEditorDrawer` 1.0MB；且同时依赖 `monaco-editor` + `vanilla-jsoneditor` + `json-editor-vue` 三套编辑器 | 首次打开插件/JSON 编辑页加载慢、内存高（构建 chunk 告警已判不专项修，但三套编辑器栈值得评估） | **P2** | 确认双模式编辑器是否可收敛到单一底层；验证：DevTools Network/Performance 首开 `PluginEditorDrawer` |
| 安全/敏感信息 | `deployment/panshi-backend.service` 已入库且含明文 `postgresql://panshi:panshi123@localhost:5432/panshi`；数据备份 zip/审计归档落盘明文（含用户口令哈希等） | 凭据扩散面；备份介质若外流风险高（内网共享凭据背景已接受，故非 P0） | **P2（需确认）** | DB URL 迁入 `/etc/panshi/secrets.env`；备份目录 0700 + 恢复流程说明；验证：`git grep panshi123`、`ls -l backend/data/backups` |
| 可靠性 | 备份调度存在（`db_backup_service`），但未见自动完整性校验/最近恢复演练记录；备份失败在 `/health` 不可见 | 备份静默失效直到真需要时才发现 | **P2（需确认）** | 备份后校验可打开并记录状态，在健康端点/UI 暴露最近成功时间；验证：查备份历史表与一次实际恢复演练 |
| 可用性 | 概念与反馈：存在已立项差距（`docs/refactoring/modernization-gaps-2026-12-08.md`：G7 骨架屏、G8 焦点环、G9 空态组件化、G13 长表单 TOC）；「保存≠发布/发布/漂移/导入回滚」对新运维有学习成本 | 误操作与认知负担 | **P2** | 随既有 modernization campaign 推进不重复立项；在 `docs/user-manual` 补「概念关系图 + 首次导览」；验证：该文档清单与手册目录 |
| 架构/运维 | 运行态配置多轨：`features.yaml`（热加载）、`db_config.json`（活动库切换）、`clickhouse.yaml`、`.jwt_secret`（兼 Fernet 密钥）；历史上发生过写库读错活动库（AGENTS #14） | 排障成本与误操作风险 | **P2** | `/health` 或 DB 管理页显眼展示当前活动库（脱敏）；验证：`curl /health` 是否含活动库标识 |
| 可用性/API | 集群域 DELETE 必须带 JSON body（AGENTS #60），裸 DELETE 返回 422；脚本/自动化易误判为失败 | 外部集成踩坑 | **P2** | 保留契约但 OpenAPI 与错误文案明示，或兼容空 body 用默认语义；验证：`curl -X DELETE` 无 body 看响应 |
| 工程化 | 33 个 E2E spec 不在 CI；无覆盖率趋势数据（223 后端测试文件 / 280 前端测试文件） | 回归保护仅靠本地运行，覆盖率盲区不可见 | **P2** | CI 加夜间/冒烟 E2E 子集与覆盖率趋势（先观察不设硬门槛）；验证：流水线报告 |

---

## 2. 已核实做得好的（不重复立项）

- 分页与全量拉取规范（`page_size_param` 统一校验 + `fetchAllPages`/`fetchAllClusterNodes` + 守卫测试）。
- 审计：路由级 `audit_start` + `ROUTE_MAP` + 归档导出齐全；敏感操作可追溯。
- 发布域：版本快照/回滚/发布差异预览同源单点（`publish_diff` + 守卫）、漂移检测模型（基线驱动 + 多节点均匀性）、部分失败逐节点明细。
- 安全基线：JWT/Fernet 生产占位守卫、Edge SM4/API Key 生产守卫、登录失败限流（虽偏弱）、SSL 私钥响应脱敏、密码强度共享校验且封禁默认口令。
- 测试治理：conftest 全局隔离库、`--timeout=90`、xdist 两遍分法、大量源码守卫测试、PG 方言冒烟套件。

---

## 3. 如果只做 3 件事

1. **把管理面传输与浏览器侧纵深防御补齐**：确认并落地 HTTPS；加安全响应头中间件。这是「凭据/配置是否明文曝光」的底座，改动小、收益确定。
2. **给「发布最终一致性」补自动闭环**：定时只读漂移巡检 + 失败节点自动/半自动重试，并在卡片/健康视图暴露结果。这是网关管理平台最核心的可靠性价值，比任何单点性能优化都重要。
3. **让 CI 真正跑起来并补齐关键门禁**（GitHub Actions 或迁 GitLab）：PG 冒烟、依赖扫描、前端 lint、后端静态检查 + 现有全量测试。项目靠多会话与守卫测试维持质量，CI 不生效时这些守卫只在人记得跑时存在。

---

## 4. 待补充信息（避免臆测）

1. 实际生产部署形态：单机单进程还是多实例/多 worker？生产到底跑 **SQLite 还是 PostgreSQL**（systemd 样例写 PG、此前记录写生产 SQLite，二者矛盾）？
2. 管理后台前面是否有 nginx/网关做 HTTPS 终结？是否有内网域名/证书管理？
3. 当前规模与增长预期：集群数、节点数、路由数、同时在线的运维用户数上限，以及最关心的响应时间目标。
4. 实际遇到过的故障：是否发生过发布部分失败后节点长期不同步、`database is locked`、读错活动库、慢页面等？排个痛感顺序。
5. 是否已有外部监控/日志平台（Prometheus、ELK 等）可对接，还是只能自建？
6. 备份与恢复：是否有定期恢复演练流程？备份介质保存在哪里、谁有权限？
7. 安全合规要求：是否要求 MFA、密码复杂度标准、审计留存期限？
8. 工程约束：CI 会迁 GitLab 还是留在 GitHub？能否引入新依赖（Alembic、连接池改造等）？
