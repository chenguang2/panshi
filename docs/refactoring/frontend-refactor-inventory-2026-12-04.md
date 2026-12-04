# 前台系统重构 · 阶段 1 盘点报告（2026-12-04）

> 执行依据：`docs/refactoring/frontend-refactor-prompt-2026-12-04.md`（前台重构执行提示词）。
> 阶段 1 为只读盘点：本报告产出前未改动任何代码。执行会话与提示词定稿同会话。

## 〇 基线

| 项 | 结果 |
|---|---|
| 现场 | main 与 origin 同步；工作树 3 项未提交（`docs/other/prompt-2.txt` 修改、提示词存档、`docs/ui/tmp/` 未跟踪）——并行会话常态，无冲突 |
| 服务 | 后端 12344 / 前端 12345 双 200（常驻，未启停） |
| 类型 | `npx vue-tsc -b` **EXIT 0** |
| 单测 run1 | 29 failed / 3637 passed（3666 例，与轻量扫描并发跑） |
| 单测 run2 | 2 failed / 3664 passed（干净环境串行） |
| 隔离复跑 | StaticResourceList 一红一绿；CaCertList + EdgeClientUx 全绿 |
| **判定** | **无稳定回归**：两轮失败集完全轮换（11 文件 → 2 文件，零重叠），隔离复跑全绿 → 全为时序型波动（#58 协议） |
| 规模 | 生产文件 242 / 测试文件 253 / e2e 32 spec / 源码守卫测试 48 个 |

日志留档（会话期）：`/tmp/opencode/vitest-run2.log`、`/tmp/opencode/srl-isolated.log`。

## 一 发现清单（按严重度）

### P1-1 节点全量守卫正则漏链式调用 → ClusterDetailModal 内联单页拉取漏网

- 位置：`src/components/ClusterDetailModal.vue:143-144`；守卫 `src/views/__tests__/clusterNodesFullFetch.source.test.ts`
- 证据：该文件以 `api` 换行 `.get(\`/clusters/${id}/nodes\`, { params: { page: 1, page_size: 500 } })` 拉节点——单页、无分页循环、无 total 校验；守卫正则 `api\.get\(\s*` 只匹配「api.get( 连写」，**链式换行整体绕过**（守卫自称「无白名单全量扫描」，实际漏 1 处）
- 风险：>500 节点静默截断（现网 ≤18×3 不触发，属模式红线违例）；关键是守卫失效后新代码可继续用链式姿势绕过（#96 修复前同型破口）
- 修法：① 改调 `fetchAllClusterNodes`；② 守卫正则改为匹配 URL 模板本体（不依赖 `api.get(` 前缀），排除 api/ 模块与 useClusterUtils
- 批次：小批（1 组件 + 1 守卫），低风险

### P1-2 #51 登记的 3 处内联发布循环仍未收敛

- 位置：`StaticResourceList.vue:874` / `StreamProxyList.vue:762` / `DnsUdpProxyList.vue:587`（各持 `onPublishConfirm` 逐节点发布循环 + addLog）
- 证据：共享 `executePublish` 之外仅存这 3 份同构「选节点 → 逐节点 HTTP 发布 → 日志」实现；useClusterStaticResources 的发布腿已删（2026-11-22，现仅上传日志）；PluginMetadata 删除循环随组件删除消失；DnsQueryList 等已走共享
- 风险：#51 教训的既存暴露面——改发布日志语义时漏改其中一页，用户在该页看不到
- 修法：「逐节点循环 + 日志」收敛为共享原语（executePublish 参数化或提取 publish-loop），三页接入；同步 #51 相关守卫 + 真机验收
- 批次：中批（行为语义涉及共享发布路径）

### P2-3 resource-cells 三个孤儿组件（零生产引用、被测试续命）

- `IndexCell.vue` / `RouteMethodsCell.vue` / `UpstreamTargetsCell.vue`：全仓标识符引用仅剩 `NodeList.vue:191` 一条陈旧注释；各带专属单测 + `cells.source.test.ts`「四个原语都存在」断言维持存活。NodeStatusCell 仍在用（NodeList/useClusterNodes）。成因：面板 scoped 化（2026-11-22 A 推广）后表格宿主退场
- 修法：删 3 组件 + 3 专属测试；CELL_FILES 收窄为 NodeStatusCell；NodeList:191 注释同步改写（措辞避开旧符号名，#93⑧）
- 批次：小批，低风险（zeroConsumerCleanup 同款范式）

### P2-4 views/clusters/ 残留目录（仅剩一个测试 + 死 helper）

- `src/views/clusters/` 只含 `__tests__/ClusterTabSharedForms.source.test.ts`，其 `src()` helper 指向已空的 views/clusters（断言对象 2026-11-21/22 已全部迁至 views/*.vue）
- 修法：测试迁至 `src/views/__tests__/`、删死 helper、删空目录。可与 P2-3 合并为「死代码/残留清理」一批

### P2-5 双 JSON 编辑器库 + 双 YAML 库并存

- `json-editor-vue` 与 `vanilla-jsoneditor` 均被 `PluginEditorDrawer.vue` 引用；YAML 侧全仓走 `yaml` 库、仅 `EdgeEnv.vue:326` 用 `js-yaml`
- 风险：包体与升级面翻倍
- 修法：yaml 收敛先行（EdgeEnv 改 `yaml` 的 load，核对锚点/多文档行为后删 js-yaml）；JSON 编辑器先评估（两库各自承担的模式、替换成本），评估后可能裁决保留双库

### P2-6 硬编码 hex 色值 260 处（40+ 文件）

- Top：PublishPreviewModal 45 / NodeTaskCenter 38 / ClusterDriftDrawer 25 / StaticResourceStateTag 14 / ConfigDiff 12；多为 diff 配色、antd 调色板值、状态色，与 token 体系并行
- 建议：**不立专项大批量替换**（全量回归 UI 的 ROI 为负，同 #27 口径）；立「新代码强制 token、存量触碰才改」口径回写 AGENTS.md（纯文档批）

### P2-7 page_size=500 单页当全量存余 2 处

- `SslGenerateDialog.vue:512`（证书列表）、`useMetricsFilter.ts:50`（集群列表）；现网规模（≤18 集群）不触发截断，属模式债——收敛 or 明示保留待用户裁决

### P2-8 测试波动幅度增长（观察项，不立项）

- run1（并发）29 例 → run2（干净）2 例 → 隔离全绿；#58 记录口径（2026-11-13、2701 例、0–3 例/轮）已不覆盖当前幅度（3666 例）。维持判定协议；若独立全量跑频繁遇 29 级波动再单独立项查 worker 数/超时预算

## 二 疑似行为 bug

**无稳定复现项。** 两轮波动用例（chips 空态、批量条计数、剪贴板 mock、查询触发）均为测试时序型断言，隔离复跑全绿，未指向产品行为缺陷。

## 三 对账：已裁决 9 项现状（提示词第五节口径）

- **4 项「已立项」→ 全部实施并归档**：unused-export-types-cleanup、publish-preview-diff-primitives（均 2026-12-02）、node-form-modal-validation-unify、modal-a11y-shell（均 2026-12-03）——提示词第五节已过时，存档文件须同步更新（维护点）
- **5 项「不做」→ 现场无违反**：useClusterUtils 1480 行（< 1500 触发线，只观察 ✓）；RelayGateways 3215 行等巨组件维持原状 ✓；NodeTaskCenter 巨测试文件维持 ✓；chunk 告警未动 ✓；edge_client N+1 属后端域不在本盘点

## 四 干净面（正面确认，避免后续重复排查）

1. 生产代码 `as any`/`@ts-ignore`/`@ts-expect-error` = **0**（仅 2 条注释提及该词）
2. `<a-modal>` = 0；手写 search-input-wrap = 0；scoped 内重复声明共享解剖类（card-grid/std-card/link-btn/l5-*/search-*）= 0
3. axios 直用（api/ 模块外）= 0；api/ 22 模块按资源拆分 ✓；stores 5 个小而聚焦
4. CentralList 7 Tab 全部直渲染独立页组件（scoped-cluster-id + @refresh，#93 ✓）
5. 两处生产 watchEffect 均为合法懒加载模式，无 #55 陷阱
6. v-html 21 处全部走单点 `escapeHtml`（5 实体强版本）或静态常量——无 XSS 缺口
7. 弹窗 a11y 覆盖守卫扫全站 .vue 按 useModalA11y 计数核对（modal-a11y-shell 已闭环）✓
8. 路由 36 处懒加载 ✓；featureRouteMap ↔ 侧边栏 feature 键一致，接线守卫在网 ✓
9. localStorage 键域收敛（auth 三键 + 列配置 `*_standalone/*_panel` 族）✓
10. 48 个源码守卫测试在网，覆盖本报告全部红线域

## 五 批复记录（2026-12-04）

用户批复：P1-1 / P1-2 / P2-3+P2-4 / P2-6 / P2-5-yaml 进提案；P2-5-json 先评估；P2-7 待裁决；P2-8 维持观察。
分批序：**批 A（P1-1 + P2-3/P2-4 + P2-6 口径回写，低风险机械）→ 批 B（P1-2 行为语义）→ 批 C（yaml 收敛）→ 评估项（json 编辑器、page_size 裁决）殿后**。

## 勘误（2026-12-04 · 批 B 立项前核查）

**P1-2 为误报**（成因：#51 的 2026-09 旧态描述 + 盘点时把「onPublishConfirm + addLog 存在」误判为内联循环）。核查证据：三页 `onPublishConfirm`（StaticResourceList:874 / StreamProxyList:762 / DnsUdpProxyList:587）**均已调用共享 `executePublish`**——发布循环 / 进度弹窗 / 日志基建本就是单点实现；`handleResult` 回调是 `PublishOptions` 的资源定制扩展点（static-resources-ux-close-loop 等批次完成收敛）。

**真实残余重复**（量级远小于 P1-2 原描述）：

- `StreamProxyList.vue:771` 与 `DnsUdpProxyList.vue:596` 的 `handleResult` 结果渲染体**逐字相同**（diff 空，各 45 行：════ 节点同步结果 ════ 头 + 逐节点 icon/状态/消息/错误/stdout + ok/partial/else 终态）——全站唯一真实复制对；
- `StaticResourceList.vue:883` 为第三形态（current_version 行 + 紧凑行渲染 + `data.success` 判定），与 executePublish 默认渲染近似但有静态资源特有差异，属合法定制；
- 全站 `handleResult` 自定义渲染仅上述 3 处，其余消费方全走默认渲染。

批 B 范围待用户重裁。

## 勘误二（2026-12-04 · 评估项完结后的修正）

- **P2-5-json「双 JSON 编辑器库并存」表述不成立**（评估结案，不立项）：`json-editor-vue` 的运行时依赖即 `vanilla-jsoneditor ^3.0.0`——「引擎 + 官方 Vue 封装」共生，bundle 中引擎仅加载一份，无重复负担；直接依赖声明仅为合法化 `Mode` 枚举 import（3 处类型用点）。微收敛（去直接依赖 + Mode 字面量化）ROI 极低，挂「触碰才改」；弃封装直用引擎已否决（真实成本零收益）。详见 `docs/refactoring/frontend-refactor-evaluations-2026-12-04.md` 评估一。
- **P2-7 两处均无收敛必要**（评估结案）：① `SslGenerateDialog.vue:512` 的 `page_size: 500` 是**无效参数**——集群作用域端点 `/clusters/{id}/ssl` 无分页（select 全量恒返回），零截断风险，残余仅一行误导性参数（挂「触碰才改」）；② `useMetricsFilter.ts:50` 为零现实风险模式债——集群 ≤18（#257 语境）距 500 上限差 28 倍，循环化属过度设计。两处保留。详见同文件评估二。
