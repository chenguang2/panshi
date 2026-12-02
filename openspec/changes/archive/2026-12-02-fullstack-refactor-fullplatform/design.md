# Design

## Context

审计证据链见 `docs/refactoring/fullstack-audit-2026-12-02.md`（编号 BE-xx/FE-xx/XL-xx 在本文直接引用）。行为冻结与硬约束以主控提示词 §4 为准；本变更 `.openspec.yaml` 已设 `skip_specs: true`（零 spec 级需求变化；BE-01 的修复实质是对 `audit-middleware` 现有规格「每个 mutating 请求建审计骨架」的违规修复，而非规格变更）。

## Goals / Non-Goals

**Goals:**
- 消灭 2 组 P1 正确性缺陷（审计丢失 + 并发失控）与全部已实锤的异步阻塞漏网
- vitest 基线回绿（SslGenerateDialog 稳定红清零）
- 死代码清零（已核验 12 项）与 ROUTE_MAP 死重清理
- 每项修复带最小复现/回归用例；两批各自独立可交付、可回滚

**Non-Goals:**
- 不改巨文件结构（B4 判据不满足）；不做 types 层收敛（B2，下一轮）；不做测试治理专项（B5，下一轮）
- 不动契约候选清单五项（XL-01 / BE-12 / XL-06 / XL-10 / FE-06，逐项等批）
- 不新增任何抽象层（Repository/BaseService/通用工厂）

## Decisions

**D1 · BE-01 cluster_install 5 端点补「外部 IO 前 commit」。**
目标形态：照同文件 `install-openresty_stream:354` 先例，在 `return StreamingResponse`（4 条流）与 cancel 的 SSH 执行前插入 `await db.commit()`，保留行内注释。回归测试断言流启动瞬间 `db.in_transaction() is False`（AGENTS #29 既有断言模式），5 端点各一条。
拒绝替代：① 把提交时机上移到审计钩子/中间件层——改变全部路由的提交语义，风险与收益不成比例；② 审计骨架改独立会话写——直接违反 AGENTS #4（禁第二写会话，`database is locked`）。

**D2 · BE-02 AnsibleRunnerService 进程级单例。**
目标形态：`ansible_service` 提供模块级 `get_ansible_runner_service()`（懒构建、进程级唯一）；5 个 api 模块**保持现有模块级变量名** `_ansible_service` 改绑单例返回值——既有测试按模块属性 monkeypatch 的兼容性不变（patch 单个模块属性 = 只影响该模块，与今日行为一致）；`node_task_service.py:1184` 的反向懒 import 同步改直连单例（顺带消除 BE-14 的一半）。
拒绝替代：① 依赖注入/容器化——新增抽象层，违反硬约束 8；② 每次调用新建实例——信号量彻底失去限流意义；③ 全局变量直接替换——丢掉懒构建与测试替换点。

**D3 · BE-03 openssl 探测移出事件循环。**
目标形态：Pydantic 校验器不再执行 openssl（同步上下文无法 await）；探测移到端点内 `await asyncio.to_thread(detect_cert_algorithm, ...)` 后显式传入 algorithm；edge 导入在 convert 前对证书列表批量探测一次（单次 to_thread）。探测函数与结果值不变 → 行为等价。实施第一步先 grep `detect_cert_algorithm` 全调用面并列清单，防漏。
拒绝替代：① 在 validator 内起线程——validator 返回值语义被破坏且掩盖阻塞本质；② 把探测挪到 services 层每次隐式重跑——增加重复 openssl 进程开销。

**D4 · BE-04/05 openpyxl 与审计导出 to_thread。**
目标形态：`await asyncio.to_thread(_build_workbook, data)`（cluster_export）、`to_thread(_audit_xlsx, rows)` 与归档落盘 to_thread（system.py 两处）。三处均为一行级改动，无争议替代。

**D5 · BE-08 page_size 统一钳制。**
目标形态：5 端点改 `Query(<现默认>, ge=1, le=MAX_PAGE_SIZE)`，与 `cluster_routes.py:74` 同款；>500 返回 422 是 AGENTS #54「501 → 422」的既定平台标准，前端实测最大请求 pageSize=500（卡片网格白名单与下拉全量），无真实消费方越界。配一条 422 用例。
拒绝替代：静默 clamp 到 500——吞错、违背可验证性目标。

**D6 · BE-09/10 时间列修正为 naive UTC。**
目标形态：`cluster_backup.py:144` 改 `datetime.utcnow().isoformat()`；`node_tasks.py:164` 对 mtime 先 `astimezone(timezone.utc)` 再去 tz（:555 有先例）。前端 `parseBackendDate` 既有解析逻辑不变，展示偏移随之消失。定性说明：B3 批定义为正确性缺陷修复（导出文件时钟错 8 小时），非契约重构；若用户判定「备份导出文件内容属冻结面」，此项可移入契约清单（任务 3.7 标注了该开关）。
拒绝替代：改 aware ISO（带后缀）——与全库 naive UTC 口径（#26）分裂，制造 BE-18 同类新债。

**D7 · BE-11 ROUTE_MAP 清理。**
删除 :127 重复键（dns-proxies publish，值相同）与 :149 被 SKIP_PATHS 遮蔽的 `migrate-stream` 死条目（SKIP 先于 ROUTE_MAP 判定，该条目永不可达）。不迁移任何映射语义。

**D8 · BE-17 lifespan 静默 except 改日志。**
4 处 `except Exception: pass` → `logger.warning(..., exc_info=True)`，不阻断启动语义。零行为影响。

**D9 · FE-19 SslGenerateDialog 基线红修复。**
目标形态：组件侧 `headerChips` 改 `props.clusters?.find(...)`（健壮性守卫，prop 缺省不再崩）；测试侧 11.1 批挂载补 `clusters: []`（对齐同文件其余挂载点）。RED 已天然存在（基线 3 用例失败），GREEN 即回绿。
拒绝替代：只补测试 prop——组件对缺省 prop 的崩溃缺口仍在，其他调用方传 undefined 依旧崩。

**D10 · FE-07~12 死代码删除。**
12 项均经「排除定义文件后全仓（含 .vue 模板与测试）引用数 = 0」核验（AGENTS #46 判据）。`export.ts` 整文件删；6 个死 API 导出删（删除/发布/回滚的真实链路在 `useClusterResourceCore`）；`needsCardPaging`、`RELAY_CODE_PATTERN/RELAY_CODE_ERROR_MSG`、`StreamProxyTarget` 删；`UpstreamTarget` 去 export 保留类型；e2e `interceptBatchDelete` 删；knip「仅内部使用」组去 export 关键字。knip 误报类目（scripts/*.mjs、env.d.ts、命名空间导入、getClusterNodes 14 引用、API_BASE 22 引用）一律不动；FE-13 的 63 个契约留档类型本轮不裁。

**D11 · DOC-3/DOC-4 文档漂移修正。**
AGENTS #45 改记「已收敛（2026-12-02 复核：spec 现文 = 实现 = 前端联合类型）」；#91「16 张」→「31 页（index.html 收录）」。DOC-1（#5 as any）与 DOC-2（#30 _no_edge_http）**本批不改**——其对应代码修复分别在 B2/B5 落地，先改文档会造成反向失真。

## Risks / Trade-offs

- **BE-02 单例的测试兼容**：既有用例 patch 的是各 api 模块的 `_ansible_service` 属性，绑定改为单例后 patch 语义不变；但任何「patch ansible_service 模块级实例变量」的用例（如有）需同步。回归面：`test_ansible_service.py`、`test_cluster_install.py`、节点任务/自启动/edge-env 相关定向。
- **BE-01 的流测试**：必须 patch `_run_ansible_stream`（#248），断言点取「事件循环回到流首帧时」；防止真实 ansible 执行。
- **BE-03 调用面遗漏**：校验器移除后若端点探测未覆盖全部创建/更新路径，algorithm 会缺省——靠调用面清单 + 定向回归兜住。
- **BE-08 的 422 收紧**：脚本/第三方若曾用 >500 的 page_size 会从 200 变 422；平台标准已文档化（#54），接受。
- **死代码误删**：已逐项核验零引用；删除后 vue-tsc + vitest 全量收口兜底。

## Open Questions

无阻塞性开放问题。契约候选五项（proposal What Changes 末条）逐项等用户批复，不阻塞 B1/B3 实施。
