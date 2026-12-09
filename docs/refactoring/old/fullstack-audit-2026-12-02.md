# 全平台重构 · 阶段 0 盘点与基线测量（fullstack-audit）

> 归属：`docs/refactoring/`（AGENTS 关键约定 #12）。主控提示词：`fullstack-refactoring-prompt-2026-12-01.md`。
> 盘点日期：2026-12-02。执行参数：`REFACTOR_SCOPE=全平台` ｜ `BEHAVIOR_POLICY=行为冻结` ｜ `BATCH_LIMIT=2`。
> 现场盘点：HEAD `6347e2a1`（before refractor），工作树干净、与 origin/main 同步，无并行会话在途。
> 只读声明：本阶段零代码改动；仓库内唯一新增文件即本文档。原始日志在 `/tmp/opencode/baseline/`（会话级临时目录，数字已抄录进本文）。

---

## 1. 基线测量（命令 + 退出码 + 结果）

| # | 命令 | 退出码 | 结果 |
|---|---|---|---|
| B1 | `cd backend && uv run pytest -q` | 0 | **3221 passed, 11 skipped, 36 warnings, 626.55s（10:26）** |
| B2 | `cd backend && PG_DSN=postgresql://postgres:postgres@localhost:5432/test_panshi TEST_DB_BACKEND=pg uv run pytest tests/test_pg_dialect_smoke.py -q` | 0 | **12 passed, 20 warnings, 29.44s** |
| B3 | `cd frontend && npx vue-tsc -b` | 0 | **0 error**（类型基线干净） |
| B4 | `cd frontend && npx vitest run --maxWorkers=4` | 1 | **3625 passed / 5 failed**（248 文件中 3 文件挂）；隔离复跑定性：**SslGenerateDialog.test.ts 3 用例稳定失败**（真问题），CentralList 1 + RelayGateways 1 隔离全绿（CPU 争抢型波动） | fe-vitest.log |
| B5 | `cd frontend && npm run build` | 0 | ✓ built in 4.63s（构建脚本含 vue-tsc -b 前置） |

### 1.1 基线附注

- **B1 首跑被执行器 600s 超时 SIGTERM**（当时 jscpd/knip/vulture/构建四路并发抢 CPU，跑到 93% 被杀）；空载重跑通过。全量耗时已从 2026-09-17 基线的 **3:19（1622 用例）涨至 10:26（3221 用例）**——阶段 2 每批验证成本约 10 分钟，排期须以定向回归为主、全量收口为辅。
- B2 不带 `PG_DSN` 时按设计拒绝运行（活动库非 PG，拒绝给出虚假「PG 已通过」信号），显式给 DSN 后绿。
- **B4 基线非全绿**：SslGenerateDialog.test.ts 3 用例隔离复跑仍挂——根因 `SslGenerateDialog.vue:412` `headerChips` computed 无守卫直调 `props.clusters.find(...)`，prop 声明 `clusters: any[]` 无默认值，而 ssl-ux-review-fixes 11.1 批用例（:328）挂载时不传该 prop → TypeError。属 modal-universal-redesign 新增 computed 假设 prop 恒在 + 旧测试最小挂载的漂移；生产消费方恒传 `:clusters` 无线上危害，prop 缺默认值是健壮性缺口。修法（行为冻结内）：`props.clusters?.find` 或 prop 补默认 `() => []`，测试补 `clusters: []`。见 FE-19。
- 开发常驻服务全程未动（backend 12344 / frontend 12345 健康检查 200）。

---

## 2. 规模复测与偏差（对照主控提示词 §3 基线）

### 2.1 后端（逐层 文件数/行数）

| 层 | 提示词基线 | 现场复测 | 偏差说明 |
|---|---|---|---|
| app/api/v1 | 41 / 14,554 | 41 / 14,554 | 一致 |
| app/services | 35 / 16,566 | 35 / 16,566 | 一致 |
| app/core | 11 / 2,456 | 11 / 2,456 | 一致 |
| app/schemas | 15 / 2,168 | 15 / 2,168 | 一致 |
| app/config | 3 / 1,327 | 5 / 1,555 | 口径差：现含 `script_upload.py`、`__init__.py`（提示词只计 YAML+plugin_definitions）；净增 ≈ +228 行（plugin_definitions 增长为主） |
| app/models | 12 / 740 | 12 / 740 | 一致 |
| app/utils | 3 / 128 | 3 / 128 | 一致 |

热点文件：提示词列的 15 个热点全部命中且行数一致（ansible_service 1949 / edge_import_service 1508 / node_task_service 1449 / plugin_definitions 1284 / node_tasks.py 1212 / metrics_service 1129 / db_backup_service 988 / database.py 859 / cert_generator 788 / cluster_ssl 781 / cluster_static_resources 754 / edge_client 751 / edge_sync 698 / config_diff 691 / publish_preview 642）。同量级新面孔：db_restore_service 701、api/v1/db_backup.py 691、cluster_nodes 666、api/v1/edge_client 654、cluster_stream_proxies 616、relay.py 597。

### 2.2 前端（目录 文件数/行数）

提示词 §3.2 表格把 `*.test.ts` 计入各目录行数；按「源码 / 测试分离」口径复测如下（总量吻合）：

| 目录 | 提示词（含测试） | 现场源码（不含测试） | 测试文件 |
|---|---|---|---|
| src/views | 126 / 78,070 | 38 / 42,250 | 88 文件 / ≈35,820 行 |
| src/components | 173 / 53,902 | 85 / 33,246 | 88 文件 |
| src/composables | 56 / 11,171 | 33 / 6,268 | 23 文件 |
| src/utils | 70 / 7,281 | 43 / 4,313 | 27 文件 |
| src/api | 28 / 2,333 | 22 / 1,920 | — |
| src/stores | 10 / 1,748 | 5 / 804 | — |
| src/types | 7 / 1,185 | 5 / 1,004 | — |
| src/config | 7 / 1,103 | 4 / 705 | — |
| src/router | 5 / 836 | 3 / 464 | — |
| src/style.css | 1 / 4,478 | 1 / 4,478 | 一致 |
| 单测合计 | 247 / 66,980 | — | 247 / 66,980 一致 |
| e2e | 31 / 4,511 | 31 spec / 3,299 | 差额 ≈ helpers/ 子目录（口径差） |

前端热点文件：提示词 18 个全部命中且行数一致（RelayGateways 3190 / EdgeClient 3134 / NodeTaskCenter 2988 / DbBackupCard 2682 / NodeList 1918 / StreamProxyFormWizard 1873 / Tools 1855 / CentralList 1761 / DbBackupRestoreWizard 1649 / EdgeAutostart 1622 / UserList 1521 / useClusterUtils 1488 / AnsibleInventory 1477 / EdgeImport 1459 / PluginEditorDrawer 1427 / RouteList 1411 / DnsQueryList 1251 / UpstreamList 1247）。新增 ≥1100 行档：PluginMetadataList 1205、EdgeEnv 1205、VersionManagementModal 1143、RelayTopologyCard 1128、GlobalRuleList 1117、UpstreamFormModal 1110、PluginConfigList 1105。

### 2.3 粗粒度信号

| 信号 | 提示词基线 | 现场复测 | 说明 |
|---|---|---|---|
| `except Exception` | 134 | **134** | 一致；构成：吞掉 29 / 记日志 31 / 转 HTTP 11 / 转译上抛 7 / 兜底值 56 |
| bare `except:` | — | 0 | — |
| `asyncio.to_thread`/`run_in_executor` | 50 | **53**（调用点口径 61） | +3，含 run_in_executor |
| `.commit()` | 133 | **153** | +20 |
| 最长函数 | — | execute_import 431 行 / migrate_database_stream 286 / run_playbook 269 / event_generator 250 / preview_publish_diff 247 / _build_workbook 234 / import_backup 213 / preview_import 211 / _execute_node 202 / execute_restore 192 | 超 100 行函数 32 个，超 200 行 9 个（Python 全量 1312 函数） |

---

## 3. 静态工具结果（候选，未核验前不作为删除依据）

| 工具 | 覆盖 | 原始输出 | 结论 |
|---|---|---|---|
| vulture（min-confidence 60） | backend/app | /tmp/opencode/baseline/vulture.log（505 条候选） | 后端 lane 另行 grep 核验：未发现零引用模块；候选逐项核验留待 B1 |
| knip | frontend | /tmp/opencode/baseline/knip.log（116 行候选） | 前端 lane 按 AGENTS #46 误报模式过滤后：**真死 12 项**（见 FE-07~12）、误报实锤 4 类、63 个未用导出类型多为契约留档需逐项裁决 |
| jscpd（默认 min-tokens） | frontend/src + backend/app | /tmp/opencode/baseline/jscpd/ | 1662 克隆 / 19,667 重复行（7.63% / 257,642 行）。分布：TypeScript 14,007（大头为测试文件内部重复）、CSS 2,204、HTML 1,987、**Python 仅 1,469（健康）**、vue 0（.vue 克隆归入 ts/html 口径） |

jscpd 生产源码重复 Top（前前端 lane 逐对定性为「共享底座之上的结构性样板」，非同语义双实现）：
GlobalRuleList↔PluginConfigList 787、CentralList↔ClusterList 723、EdgeClient 内部 617、DnsUdpProxyList↔StreamProxyList 515、RouteList↔UpstreamList 396、CaCertList↔ServerCertList 388、GlobalRuleList↔PluginMetadataList 327、GlobalRuleList↔StaticResourceList 228、SslFormDrawer↔SslGenerateDialog 204、NodeList↔RouteList 200。
后端重复 Top：cluster_dns_proxies↔cluster_stream_proxies 161（双形态孪生资源域，预期形态）、ansible_service 内部 113、plugin_definitions 内部 70。

---

## 4. 审计执行方式与可信度

三条串行审计 lane（explorer 子代理，只读），覆盖提示词 §6 全部 28 维（后端 12 + 前端 12 + 跨层 4）。主会话对关键断言抽查复核：

- ✅ 复核属实：cluster_install 4 条 SSE 流 `return StreamingResponse` 前确无 `await db.commit()`（同文件 install-openresty:354 有 #29 对照修复注释）；`_no_edge_http` 仅存在于 `tests/test_edge_client_api.py:5` 局部 fixture，conftest 无 autouse。
- ✅ 线索判定（跨层 lane 给出证实/证伪）：`in_inventory` 为 autostart records 专属字段（节点列表恒不返回）；EdgeImport 两处 `as any` 属陈旧冗余 cast（类型已补齐）；dns_config.hosts 类型宽松兼容、cast 因 safeParse 返回 unknown；EdgeClient 两处 `as any` 为纯前端泛型推断限制。
- 所有「负面结论」（如鉴权全覆盖、`<a-modal>` 0 处）均经 grep 全量确认。

---

## 5. 审计发现（合并编号，按严重度）

> 严重度：P0 正确性红线（本轮 **0 条**）> P1 硬规则违规/正确性缺陷 > P2 一致性/标准违规 > P3 可维护性/建议。
> 「本轮修?」= 建议纳入 BATCH_LIMIT=2 的实施预算；裁决权在阶段 1 提案。

### 5.0 汇总速览

| ID | P | 端 | 一句话 | 本轮修? |
|---|---|---|---|---|
| BE-01 | P1 | 后端 | cluster_install 4 条 SSE 流 + cancel 缺「IO 前 commit」，审计永不落库、并发写可 500/假 401 | ✅ |
| BE-02 | P1 | 后端 | AnsibleRunnerService 5 个实例各持信号量，全局并发上限 = 6×max_playbooks | ✅ |
| FE-01~05 | P1 | 前端 | `as any` ×7 处（#5 宣称清零，已回潮）；根因均为类型缺字段/推断限制，修法纯类型层 | ✅ |
| FE-06 | P2 | 前端 | ClickHouseConfig.vue scoped 重定义 `.link-btn`，与 style.css 单点已漂移（#88⑨ 漏网第三处） | 待批（视觉微调） |
| BE-03~05 | P2 | 后端 | openssl / openpyxl / 审计导出同步调用在事件循环内（3 处漏网 to_thread） | ✅ |
| BE-06 | P2 | 后端 | edge_read_env 每次读取把 playbook 跑两遍（流日志腿 + generic_run 腿） | 备选（先实测事件形态） |
| BE-07 | P2 | 测试 | AGENTS #30 所称 `_no_edge_http` autouse 不存在，全量 pytest 无 EdgeClient 网络兜底 | ✅（补 fixture） |
| BE-08 | P2 | 后端 | 5 端点 page_size 无 MAX_PAGE_SIZE 钳制 | ✅ |
| BE-09/10 | P2 | 后端 | 备份 created_at / 上传脚本 uploaded_at 本地时间混入 naive UTC 体系 | ✅ |
| BE-13 | P2 | 测试 | 安全守卫 UNAUTHENTICATED_SAMPLES 82 条对 326 端点有采样缺口（含 ssl 私钥下载、autostart POST） | ✅ |
| XL-01 | P2 | 双端 | `central_management` 权限键前端可授予、后端 0 门控（非 admin 授予后全 403） | 登记（需用户裁决） |
| XL-02 | P3 | 双端 | types/index.ts Route/Node 缺后端实发字段（类型双源，as any 温床） | ✅（类型层） |
| XL-04 | P3 | 前端 | dns_config→hosts 解析双实现（两页两种绕行姿势） | ✅（抽 parseDnsConfig） |
| XL-07 | P3 | 双端 | 空权限分支 status-counts 缺 upstream_count 键，前端类型必填 → 页头徽标 undefined | ✅ |
| XL-08 | P3 | 前端 | route/route_state/route_detail/relay_via 5+ 处内联重复声明，无单一类型源 | ✅（类型层） |
| BE-11/12/17/20 | P3 | 后端 | ROUTE_MAP 重复键 / ssl preview 误审计 / lifespan 静默 except / 1 条零价值用例 | ✅（零碎机械） |
| FE-19 | P2 | 前端 | vitest 基线稳定红：SslGenerateDialog headerChips 对未传 prop 无守卫（3 用例挂） | ✅（B5） |
| FE-07~12 | P3 | 前端 | 死代码 12 项（export.ts 整文件、6 个死 API 导出、死常量/死类型/e2e 死导出/仅内部使用的 export） | 待批（删除类） |
| XL-06 | P3 | 双端 | 28 处 `detail=str(e)` 英文裸异常直出用户界面 | 登记（冻结期不动文案） |
| BE-14/15/18/19、XL-09/10、FE-13~18 | P3 | 双端 | 分层卫生/镜像 diff/时间风格分裂/N+1、SSE 词表无单点/inventory 兜底语义、表单校验双模式/弹窗 a11y/测试内部重复等 | 登记或否 |

### 5.1 后端 lane（12 维结论 + 21 发现）

**维度结论**

1. **分层与依赖方向**：总体健康——无 service 挂 APIRouter；utils 仅 3 文件非杂物间。两处 service→api 反向依赖：`batch_delete.py:75,89`（import `cluster_static_resources.BASE_STORAGE_DIR`）、`node_task_service.py:1184`（懒 import `cluster_install._ansible_service` 规避循环导入）。
2. **会话/事务/并发**：#29 范式已在 relay init/push/sshd、edge-env deploy、install-openresty、静态资源发布落地；**cluster_install 其余 4 条 POST 流 + cancel_install 漏网**（BE-01）。service 自建第二会话仅 node_task_service 短命读两处（用完即关，无害）。
3. **异步纯度**：ansible-runner / clickhouse / psycopg2 / httpx 全部经 to_thread；SSE 生成器内无阻塞。漏网 3 处：openssl（schema 校验器内 + edge 导入 convert）、openpyxl 集群导出、审计导出（BE-03~05）。
4. **错误处理**：134 处 except Exception 构成健康（吞掉点抽查均正当）；`get_current_user` 异常已留日志；文案中文可行动；假成功守卫与 AGENTS #21 一致。无需专项。
5. **方言可移植**：Dict→TEXT 序列化 2026-09 修复后全覆盖；审计 resource_id 显式转 int。时间列 naive utcnow 为主，混入 2 处本地时间例外（BE-09/10）+ 2 处 aware 风格分裂（BE-18）。
6. **单一事实源**：清单全部成立——8 资源 publish 全走 `edge_sync.publish_resource`（零内联载荷）、batch_delete KINDS 8 处消费、drift/preview 共用 `diff_edge_payload`。仅两处文档化镜像（BE-15）。
7. **规模与可定位性**：超长函数均属「单会话可读原子单位」，不满足拆分判据（execute_import 431 行是 7 类资源同构编排，拆了会复制胶水）——**不拆**；ansible_service 的真实痛点是 5 实例问题（BE-02）非行数。
8. **死代码与零消费**：grep 全量核验未发现零引用模块/配置项。唯一死重：ROUTE_MAP 重复键（BE-11）。
9. **安全**：326 个端点逐一核对鉴权全覆盖，无裸奔；采样缺口见 BE-13（纯测试网缺口）。命令面 sshpass -e 不进 argv；上传校验齐备；CORS 白名单；凭据不进日志。
10. **审计与可观测**：ROUTE_MAP 132 条无过期条目；X-Request-ID 贯通；噪音两处（BE-11/12）+ cluster_install 5 端点审计从未落库（BE-01 另一面）。
11. **性能**：指标查询带窗分桶；MAX_PAGE_SIZE 统一但 5 端点漏挂（BE-08）；N+1 一处（规模可忽略，BE-19）；审计导出 5 万行在 loop 内构建（BE-05）。
12. **测试质量**：零价值断言仅 1 处（BE-20）；ansible 流测试 patch 正确；test_dev_scripts 已按 #62 隔离；**AGENTS #30 的 `_no_edge_http` autouse 不存在**（BE-07）。

**发现明细**

| ID | P | 文件:行 | 问题 | 建议修法 | 风险 | 本轮修? |
|---|---|---|---|---|---|---|
| BE-01 | P1 | cluster_install.py:455,508,530,545,361 | associate-new-openresty / edge-pack-add / edge-pack-rebase / install-edge 4 条 SSE 流 + cancel_install 在返回流/SSH 前未 `await db.commit()`：审计骨架写锁横跨分钟级 ansible 流，get_db finally 回滚 → 审计永不落库；并发写请求 busy_timeout 后 `database is locked`（可伪装 401/500）。同文件 install-openresty:354 已有 #29 修复注释 | 照 :354 原样补 commit（5 处） | 低（仅补齐已文档化行为） | ✅ |
| BE-02 | P1 | ansible_service.py:1310,1475；cluster_install.py:40；cluster_edge_env.py:40；cluster_nodes.py:72；edge_autostart.py:36；cluster_stream_proxies.py:35 | `AnsibleRunnerService` 5 个独立实例各持 `asyncio.Semaphore`；node_task_service:1176 注释声称「共享实例→进程级信号量」与实际不符（另 4 个 api 模块各建各的）→ 全局并发上限 = 6×max_playbooks | ansible_service 提供模块级单例 `get_ansible_runner_service()`，5 个 api 模块统一消费（顺带消 BE-14 一半）；注意测试 monkeypatch 点（patch 的是模块属性 `_ansible_service`） | 中低 | ✅ |
| BE-03 | P2 | schemas/ssl.py:64-70；services/edge_import_service.py:672-674 | `detect_cert_algorithm` 的 openssl 子进程（timeout 30s）在请求校验期/导入 convert 的 loop 线程同步执行 | 校验改端点内 to_thread 预检；导入对证书列表一次性 to_thread 批量探测 | 中低 | ✅ |
| BE-04 | P2 | api/v1/cluster_export.py:371 | `_build_workbook`（openpyxl）在 async def 内直接调用 | `await asyncio.to_thread(_build_workbook, data)` 一行 | 低 | ✅ |
| BE-05 | P2 | api/v1/system.py:392,439-447 | 审计导出（上限 5 万行）xlsx 构建与归档落盘在 loop 内 | 同款 to_thread 两处 | 低 | ✅ |
| BE-06 | P2 | api/v1/cluster_edge_env.py:344-370 | edge_read_env 把 playbook 执行两遍（流日志腿 + generic_run 腿取 stdout），读取耗时/节点负载翻倍 | 第二腿改从已捕获的 ansible_stdout 解析 | 中（需验证事件形态） | 备选 |
| BE-07 | P2 | tests/conftest.py（缺）；tests/test_edge_client_api.py:5 | AGENTS #30「`_no_edge_http` autouse」与代码不符：全仓仅 1 处局部 fixture；新测试漏 patch 即打真实内网 Edge | conftest 加会话级 autouse fixture 统一 mock EdgeClient 网络出口；收口后修 AGENTS #30 表述 | 中低（需全量回归） | ✅ |
| BE-08 | P2 | clusters.py:32,77；cluster_nodes.py:175；cluster_upstreams.py:63；upstreams.py:66 | 5 端点 page_size 裸 int 无上限（对照 cluster_routes.py:74 的 `Query(20, ge=1, le=MAX_PAGE_SIZE)`） | 统一补 `le=MAX_PAGE_SIZE` | 低（>500 请求从成功变 422） | ✅ |
| BE-09 | P2 | services/cluster_backup.py:144 | 备份 JSON `created_at` 用 `datetime.now()`（naive 本地），违背 #26 naive UTC；导出→导入往返偏移 8h | 改 `datetime.utcnow()` | 低 | ✅ |
| BE-10 | P2 | api/v1/node_tasks.py:164 | 上传脚本 `uploaded_at` 用文件 mtime 本地 naive isoformat → 前端按 UTC 解析显示偏移 +8h | mtime 先转 UTC 再 isoformat（:555 有先例） | 低 | ✅ |
| BE-11 | P3 | core/audit_hook.py:127,208 | ROUTE_MAP 字面量重复键（dns-proxies publish，值相同无行为影响） | 删一处 | 零 | ✅ |
| BE-12 | P3 | api/v1/cluster_ssl.py:274 + audit_hook SKIP_PATHS | `POST .../ssl/preview` 只读预览被词汇推断为 create 审计（同类 statistic/detect-ports 已 SKIP，此为漏网） | SKIP_PATHS 增补 | 低 | ✅ |
| BE-13 | P2 | tests/test_security_guard.py:19-115 | UNAUTHENTICATED_SAMPLES 82 条 vs 326 端点：缺 admin/users、clickhouse、autostart POST、edge-env deploy、export/backup、全局 DELETE /routes /global_rules、GET /ssl/{id}/key（私钥下载）等 | 按清单补采样（鉴权本身已核实存在） | 低 | ✅ |
| BE-14 | P3 | batch_delete.py:75,89；node_task_service.py:1184 | service→api 反向 import 两处 | BASE_STORAGE_DIR 迁 services 或保留（有注释）；node_task 随 BE-02 消除 | 低 | 部分 |
| BE-15 | P3 | publish_preview.py:345,369 | `_leaf_values`/`_diff_added` 是 `diff_edge_payload` 的文档化镜像（注释自认） | 给 diff_edge_payload 加开关收编，或维持注释契约 | 中低 | 备选 |
| BE-16 | P3 | cluster_edge_env.py:229-233 | 部署流内联 `no hosts matched` 检测与 run_playbook 出口守卫重复（合理兜底） | 保留 | 零 | 不动 |
| BE-17 | P3 | main.py:99-123 | lifespan 4 处 `except Exception: pass` 静默（启动期卫生操作失败不可见） | 改 logger.warning | 零 | ✅ |
| BE-18 | P3 | clusters.py:453；cluster_nodes.py:125 | `last_execution` 用 aware UTC isoformat，与全库 naive 风格分裂 | 二选一统一 | 低 | 备选 |
| BE-19 | P3 | api/v1/edge_client.py:115-117 | list_edge_nodes 每节点单查 Cluster（N+1；≤18 集群规模可忽略） | in_() 预载 map | 低 | 备选 |
| BE-20 | P3 | tests/test_code_review_p2.py:73-75 | `assert callable(...)` 零价值用例（行为已由同文件 :78 翻转测试覆盖） | 删除 | 零 | ✅ |
| BE-21 | P3 | tests/test_dns_proxy_publish_status.py 等 5 个成族文件 | 疑似同构逐资源状态用例（未逐文件比对） | 比对后再定 parametrize | 低 | 先比对 |

### 5.2 前端 lane（12 维结论 + 18 发现）

**维度结论**

1. **页面骨架重复**：五段结构已收敛共享底座（TableToolbar 20 页、SearchInput 21 页、卡片页六兄弟全走 useCardClusterGrouping）；动作菜单 6 页全走 `buildResourceActionMenu`。jscpd 大对定性为共享底座之上的结构性样板，非同语义双实现——无需新收敛。
2. **弹窗与表单**：三层制守住（Modal.confirm 生产 0、a-modal 0、48 文件手写壳均合规）。模式不一致：NodeFormModal 用 antd rules（3 处），其余 ~10 表单手写 validate+formErrors——历史形成，冻结期不动。
3. **巨组件可定位性**：Top 巨组件均单文件原子单位、分节注释清晰，未发现「连读 3+ 文件」反例；零共享代码新职责候选仅登记（NodeTaskCenter / RelayGateways / DbBackupCard），不满足硬判据，不裁拆。
4. **状态与数据流**：routeBadge 走单点；深链 11 处同构；7 Tab 显式 v-if + @refresh 全绑（#93①⑨ 合规）；emit('refresh') 收敛为 loadAfterWrite() 模式。
5. **类型安全**：`as any` 生产 7 处（根因见 FE-01~05 与 XL 判定）；`@ts-ignore`/`@ts-expect-error` 生产 0。
6. **样式单点**：ssl-page-shared.css 仅留宽度合规；**唯一违规 ClickHouseConfig.vue:814 scoped `.link-btn`**（FE-06）；z-index 无阶梯外浮层值。
7. **可访问性**：#emptyText 全对；提交防重普遍在位；内联壳普遍无 Esc/aria/初始焦点（仅登记）。
8. **死代码**：knip 过滤后真死 12 项（FE-07~12）；误报实锤 4 类；已删 Cluster*.vue 面板组件无残留。
9. **性能**：权威计数 4 端点已接；page_size=500 用点全落白名单；未见同页重复拉数据；虚拟滚动缺口仅理论存在。
10. **路由/权限/开关**：features.yaml 22 键接线完整，未发现「关闸后仍显示」新缺口；404 双兜底；permissionGroups 守卫在位。
11. **测试质量**：`mockResolvedValueOnce` 生产测试 0；aTableStub 12 文件；mock 形状抽查与后端响应逐键一致。
12. **设计与实现**：proposal-c 31 页无变体稿残留；有意新增控件已回写设计页；**AGENTS #91「16 张」过时**（实际 31）。

**发现明细**

| ID | P | 文件:行 | 问题 | 建议修法 | 本轮修? |
|---|---|---|---|---|---|
| FE-01 | P1 | views/EdgeClient.vue:1574-1575 | `as any` ×2：8 表列定义联合过不了 `resolveOrderedColumns<T>` 推断（XL-05 同源） | EC_TABLE_DEFS 声明处注宽类型；或保留（签名改动面大，见 XL-05） | 是 |
| FE-02 | P1 | views/EdgeAutostart.vue:998 | `as any`：节点行类型缺 `in_inventory`（该字段节点列表恒不返回，见 XL-10 语义问题） | 类型补可选字段 + 兜底语义另行裁决 | 是（类型层） |
| FE-03 | P1 | views/EdgeImport.vue:765-766 | `as any` ×2：陈旧冗余 cast——`ImportedCounts`/`skipped_counts?: Partial<>` 已含两键（XL 线索 B 判定） | 直接删 cast | 是 |
| FE-04 | P1 | components/SslGenerateDialog.vue:677 | `as any`：cluster_id 联合类型收窄失败 | form 声明显式 `number \| ''` | 是 |
| FE-05 | P1 | components/StreamProxyViewDrawer.vue:201 | `as any`：safeParse 返回 unknown 迫使 cast（与 DnsUdpProxyList 的 `p:any` 是同逻辑双实现，XL-04） | 抽共享 parseDnsConfig() 泛型化 | 是 |
| FE-06 | P2 | views/ClickHouseConfig.vue:814-825 | scoped 重定义 `.link-btn`，与 style.css:1820 单点已漂移（padding/hover 双双不同）——#88⑨ 漏网第三处 | 删 scoped 块回落单点（该页按钮观感向全站对齐，属视觉微调） | 待批 |
| FE-07 | P3 | src/utils/export.ts | 整文件死代码（全仓 0 引用） | 删文件 | 待批 |
| FE-08 | P3 | api/ssl.ts:20-32；api/streamProxy.ts:12-31 | 6 个死 API 导出（删除/发布/回滚实际走 useClusterResourceCore 通用链） | 删函数 | 待批 |
| FE-09 | P3 | useCardClusterGrouping.ts:136；useTopologyPopover.ts:19-20 | 死导出 needsCardPaging、RELAY_CODE_PATTERN/RELAY_CODE_ERROR_MSG | 删 | 待批 |
| FE-10 | P3 | types/index.ts:274,90 | StreamProxyTarget 死类型；UpstreamTarget 仅内部自引用 | 删 / 去 export | 待批 |
| FE-11 | P3 | e2e/helpers/destructiveFlow.ts:236 | 死导出 interceptBatchDelete | 删 | 待批 |
| FE-12 | P3 | knip.log 15-51 行「仅内部使用」组 | ACCENT_DEFAULT/clusterDisplayLabel/showNameConfirm 等导出仅同文件消费 | 去 export 关键字 | 待批 |
| FE-13 | P3 | knip.log 52-115 行 | 63 个未用导出类型，多为 api 契约留档 | 逐项按零引用规则裁决，勿批量删 | 否（另立） |
| FE-14 | P3 | AGENTS.md #91 | 「16 张定稿」与实际 31 页漂移 | 按元规则更新条目 | 待批（文档） |
| FE-15 | P3 | NodeFormModal.vue:182 等 | 表单校验双模式并存（antd rules ×3 vs 手写 formErrors ×~10） | 冻结期不迁移；新表单跟随多数派 | 否 |
| FE-16 | P3 | 48 个内联壳 | 弹窗无 Esc/aria/初始焦点 | 登记另立（交互变更超冻结） | 否 |
| FE-17 | P3 | RouteAdvancedMatch.test.ts（内部重复 992 行）、NodeTaskCenter.test.ts（813） | 测试文件内部大块重复 | 另立测试治理 | 否 |
| FE-18 | P3 | 卡片页 scoped CSS 对 | 结构性相似样式块（#78 允许的语义类局部覆盖） | 不动 | 否 |
| FE-19 | P2 | components/SslGenerateDialog.vue:412 + __tests__/SslGenerateDialog.test.ts:328 | **基线稳定失败**（隔离复跑复现）：`headerChips` computed 无守卫直调 `props.clusters.find`，prop `clusters: any[]` 无默认值；11.1 批用例挂载不传该 prop → TypeError 全挂 3 例 | `props.clusters?.find`（或 prop 补默认 `() => []`）+ 测试补 `clusters: []`；纯健壮性，无行为变化 | ✅（B5） |

### 5.3 跨层契约 lane（4 维结论 + 10 发现 + 线索判定）

**维度结论**

1. **API 契约同步**：近期域（edge_env limits、relay route/route_state/route_detail、publish results、batch delete、status-counts）双端均已登记且键名一致；分页口径对齐（{total,page,page_size,items} ↔ usePagination）；**types/index.ts Route/Node 缺后端实发字段 → 类型双源是系统性状态**（页面全部以本地类型绕行）。
2. **权限与开关**：features.yaml 22 键主链路对齐、无「关闸仍显示」新缺口；**实锤缝隙 = `central_management`**（前端可授予、后端 0 门控）；前端-only 特性闸（tools/clickhouse_config/dns_proxy_http）无专属端点，可接受。
3. **错误与文案**：结构化 code 仅 `default_password_change_required` 且前端拦截器精确接住（构造上穷尽）；**28 处 `detail=str(e)` 英文裸异常直出**（冻结期登记）；中文可行动性抽查通过。
4. **长任务流**：逐流词表核对无错配（结构化 type 流 ×3 + 裸 line 流 ×5）；断连恢复语义一致；中继两腿标注逐字段一致；**AGENTS #45 所记 SSE 规格分歧已收敛**（spec 现文=实现=前端联合类型三方一致），#45 条目本身过时。残余：SSE 词表无单点登记（XL-09）。

**发现明细**

| ID | P | 文件:行 | 问题 | 建议修法 | 本轮修? |
|---|---|---|---|---|---|
| XL-01 | P2 | permissionGroups.ts:36 ↔ 后端全仓 0 引用 | `central_management` 权限键前端可授予、后端零门控：仅授该键的非 admin 菜单可达但 API 恒 403「需要: clusters」 | 二选一：后端统一管理面挂 `require_any_permission('clusters','central_management')`（行为变化，超冻结）或前端删该键并入 clusters | 登记，需用户裁决 |
| XL-02 | P3 | schemas/route.py:19,48,55,61-62 ↔ types/index.ts:112-136；Node 同 | Route 缺 upstream_name/last_publish_detail/cluster_name/cluster_group_name/plugin_config_ids；Node 缺 cluster_name/autostart_*/in_inventory——types/ 已不是操作类型，as any 温床 | 类型层补登记（无行为变化） | ✅ |
| XL-03 | P3 | EdgeImport.vue:765-766 ↔ api/edgeImport.ts:103-104,113 | cast 冗余（=FE-03 根因判定） | 删 cast | ✅ |
| XL-04 | P3 | StreamProxyViewDrawer.vue:189-201 ↔ DnsUdpProxyList.vue:430-439 | dns_config→hosts 解析双实现两种绕行姿势 | 抽共享 parseDnsConfig()（utils）safeParse 泛型化 | ✅ |
| XL-05 | P3 | useColumnConfig.ts:22-24,35 ↔ EdgeClient.vue:1555-1575 | 泛型推断限制导致 cast（=FE-01 根因）；改签名波及全部消费方 | 加只读联合重载或保留 cast | 否（签名面大） |
| XL-06 | P3 | cluster_ssl.py:115,663、database.py:365,673,683、node_tasks.py:100,721、metrics.py:95 等 28 处 + main.py:235 | `detail=str(e)` 英文裸异常/技术串直出用户 | 逐点中文转译（文案改动，冻结期后） | 否，登记 |
| XL-07 | P3 | routes.py:256 ↔ RouteList.vue:577,585 | 空权限分支 status-counts 只回 4 键，前端类型把 upstream_count 声明必填 → 页头徽标 undefined | 前端类型改可选 + 渲染容错 | ✅ |
| XL-08 | P3 | useClusterUtils.ts:14-16,865-867、edgeEnv.ts:35-37、edgeImport.ts:50-52、EdgeEnv.vue:749、EdgeClient.vue:1612 ↔ edge_sync.py:428-438 | route/route_state/route_detail/relay_via 5+ 处内联重复声明，无单一类型源 | 抽 RelayRouteMeta 共享类型 | ✅ |
| XL-09 | P3 | cluster_edge_env.py:90 等裸 line 事件 ↔ useInstallStream.ts:68-71 | SSE 双形态词表无单点登记；嗅探器误接结构化流会 stringify 裸 JSON | 词表登记进 spec/共享 types；冻结期只登记 | 否，登记 |
| XL-10 | P3 | EdgeAutostart.vue:998 ↔ cluster_nodes.py:218 | 节点列表对象读不存在的 in_inventory 恒 `?? false`——竞态窗口内把「未知」当「不在清单」禁用操作 | 兜底改 true（未知不禁用）或重取 records；触发概率极低 | 否（行为冻结） |

**线索判定（供 FE-02/03/05 修法依据）**

- A `in_inventory`：部分证实——后端 autostart records 确返回该键且前端 api 类型已登记；漂移真相是 EdgeAutostart:998 读的是**节点列表对象**（恒无此键）+ types/index.ts Node 接口未登记运行时附加字段。
- B skipped_counts：**关键证伪**——后端确实下发两键，但前端类型早已补齐（`Partial<ImportedCounts>` 完全覆盖），`as any` 属陈旧冗余 cast，无契约漂移。
- C dns_config.hosts：证实结构、证伪漂移——类型 `Record<string,any>` 已兼容；cast 成因是 safeParse 返回 unknown，同逻辑另一处用 `p:any` 绕行（双实现）。
- D EdgeClient 列定义：证实纯前端类型层——`(A|B|...)[]` 无法匹配 `T[]` 泛型推断，运行时零影响。

---

## 6. 文档与现状漂移（AGENTS.md 元规则：以代码为准，须修文档）

| # | 条目 | 文档说 | 实际 |
|---|---|---|---|
| DOC-1 | #5 | 生产代码 `as any` 已清零 | 现存 7 处（FE-01~05），属回潮而非文档错 |
| DOC-2 | #30 | 「`_no_edge_http` 模式（autouse mock EdgeClient 网络）」 | 仅 test_edge_client_api.py:5 局部 fixture，无 autouse（BE-07） |
| DOC-3 | #45 | 「SSE 事件格式规格与实现待收敛」 | 已收敛：migration-progress-stream spec 现文与实现、前端联合类型三方一致（XL-4 判定） |
| DOC-4 | #91 | proposal-c「16 张定稿」 | 实际 31 页（index.html 收录 31） |

---

## 7. 分批建议（BATCH_LIMIT=2 的预算分配建议）

| 批次 | 提示词定义 | 阶段 0 结论 |
|---|---|---|
| B0 | 基线与守卫体检 | **已由本阶段完成**（§1-§3 + BE-13/20 登记） |
| B1 | 机械一致性：重复常量收敛、ROUTE_MAP 过期条目、零消费链路清理 | 建议纳入：BE-11/12/17、FE-07~12（死代码 12 项）、DOC-2/3/4 文档修正、BE-20 |
| B2 | 单点收敛：散落实现并入既有单点 + 守卫 | 建议纳入：FE-01~05 + XL-02/04/07/08（全部纯类型层/共享小函数，零行为变更）、FE-06（视觉微调待批） |
| B3 | 正确性缺陷（最小复现用例先行） | **建议优先纳入**：BE-01/02（两条 P1）+ BE-03~05/08/09/10（正确性/标准类） |
| B4 | 巨文件治理 | **两条 lane 均判「不满足拆分判据」→ 本批预计为空**（无需实施，阶段 1 写明论证即可） |
| B5 | 测试治理 | BE-07（autouse 兜底）+ BE-13（安全采样）+ BE-21（先比对）+ FE-17（登记另立） |

预算取舍（2 批）：推荐 **B1 + B3**——B3 含仅有的两条 P1（审计丢失/并发锁、ansible 并发超预算），价值最高；B1 全是零风险机械项可与 B3 并行验收。B2 类型层收敛排下一轮。替代方案：按提示词原始低风险顺序 B1+B2，把 BE-01/02 推迟——不推荐（P1 缺陷每多存在一天多一天审计盲区）。

---

## 8. 决策点（供批准阶段 0 → 阶段 1 时一并表态）

- D1（主门）：是否批准进入阶段 1（产出 openspec 变更 `fullstack-refactor-fullplatform/`：proposal + design + tasks，只出方案不写实现）。
- D2（可捎带）：批次预算采纳推荐（B1+B3）还是原始顺序（B1+B2）。
- D3（可捎带）：XL-01 `central_management` 权限键、BE-06 双跑、FE-06 `.link-btn` 视觉对齐三个「登记/待批」项的倾向（也可留到阶段 1 逐项裁决）。

---

## 9. 证据清单

- 基线日志：`/tmp/opencode/baseline/{py-pytest,py-pg-smoke,fe-tsc,fe-vitest,fe-build}.log`
- B4 波动定性：3 失败文件隔离复跑 `npx vitest run src/components/__tests__/SslGenerateDialog.test.ts src/views/__tests__/CentralList.test.ts src/views/__tests__/RelayGateways.test.ts` → 1 failed | 2 passed（SslGenerateDialog 稳定、其余波动）
- 静态工具：`/tmp/opencode/baseline/vulture.log`、`knip.log`、`jscpd/jscpd-report.json`
- 抽查复核：cluster_install.py:342-560（commit 对照）、`grep -rn '_no_edge_http' tests/`、EdgeAutostart/EdgeImport/StreamProxyViewDrawer/EdgeClient cast 现场、`grep -rn '<a-modal|console.log|mockResolvedValueOnce'` 全量 0 命中
- 服务健康：backend :12344 与 frontend :12345 全程 200，未启停
