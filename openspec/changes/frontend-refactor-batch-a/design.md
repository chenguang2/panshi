# Design

## Context

见 proposal.md（动机与范围）。本批全部为低风险机械收敛，无跨服务、无新依赖、无数据模型变更；本设计只记录四个实现级决策与验证路径。

## Goals / Non-Goals

- Goals：守卫不再被链式换行绕过；三处零消费残留清零；色值 token 口径成文。
- Non-Goals：不动发布链路共享化（批 B）、不动依赖收敛（批 C）、不批量替换存量 260 处 hex 色值、不改任何用户可见行为（现网 ≤18×3 节点下 ClusterDetailModal 改造前后逐像素等价）。

## Decisions

### D1 守卫正则：双判别点（闭合模板字面量 + `.get(` 邻接）

收紧后的 `INLINE_NODE_FETCH`：`` /\.get\s*\(\s*`\/clusters\/\$\{[^}]+\}\/nodes`/ ``（`.get(` 与闭合反引号间的 `\s*` 跨换行）。

- 为什么不继续匹配 `api.get(` 前缀：`ClusterDetailModal.vue:143-144` 的链式换行（`api` 行尾 + 次行 `.get(`）证明前缀匹配可被排版绕过；`\.get\s*\(` 对连写与链式换行均命中。
- 为什么加 `.get(` 邻接（实施期修正）：仅匹配「反引号闭合于 /nodes」会把**集合写端点**误伤——`NodeFormModal.vue:315` 建节点 `api.post(\`/clusters/${…}/nodes\`)` 的模板同样闭合于 /nodes（RED 轮实测暴露）；`.get(` 邻接把写端点排除在守卫语义外（守卫只管「拉取」）。
- 反引号判别点排除动作端点：`/nodes/${id}/start` 等在 `/nodes` 后继续拼接、模板不闭合（NodeList/NodeTaskCenter 大量存在，实测零误伤）。
- 反向验证（node -e，已执行）：旧链式绕过形态命中 true；POST 集合写 / 动作端点 / 修复后调用均 false——守卫确实抓得住原违规且不误伤合法写。
- 扫描面维持「views/ + components/ 的 .vue」不变（对齐 AGENTS #364 守卫口径）：`src/api/*.ts` 与 `useClusterUtils.ts` 本就不在扫描面，无需排除逻辑；composables 里的批量动作端点配置（如 `useBatchNodeAction` 的 DELETE endpoint）也因此不进扫描面，避免假阳性。
- TDD 顺序（已执行）：收紧正则 → 在当前代码上跑守卫，恰好红在 `ClusterDetailModal`（RED 证据，task 1.1）→ 组件收敛（GREEN，task 1.2）。

### D2 ClusterDetailModal 收敛：沿用既有错误兜底语义

`watch([visible, id])` 内的 `api.get(...).then().catch()` 替换为 `fetchAllClusterNodes(id).then(list => ...).catch(() => nodes.value = [])`。

- `fetchAllClusterNodes` 是 all-or-nothing（任一页失败整体抛错，#216），失败落 catch 清空——与现状「失败清空」逐行为等价；成功路径在 ≤500 节点（现网上限远低）下返回同集。
- 实现时核对 `useClusterUtils.ts` 的导出签名与返回类型（`Node[]`），类型从 `@/types` 既有定义引用，禁 `any`。

### D3 孤儿组件删除：zeroConsumerCleanup 钉死回流

- 删 `IndexCell.vue` / `RouteMethodsCell.vue` / `UpstreamTargetsCell.vue` + 各自专属测试文件；`cells.source.test.ts` 的 `CELL_FILES` 收窄为 `['NodeStatusCell.vue']`（仍在用：NodeList / useClusterNodes），其头部注释同步改写。
- 三个旧符号追加进 `zeroConsumerCleanup.source.test.ts` 的「旧符号零出现」清单（沿用该守卫的单词边界匹配机制，含注释命中）。
- `NodeList.vue:191` 注释改写为描述性措辞（「序号 = 跨页偏移 + 渲染序（组标记行不占号）」），**不得再出现已删组件名**（#93⑧：注释点旧符号会被守卫反噬）。

### D4 测试文件迁移：先迁后删目录（实施期修正：`src()` helper 保留）

`ClusterTabSharedForms.source.test.ts` 从 `src/views/clusters/__tests__/` 迁至 `src/views/__tests__/`，随后删空目录 `src/views/clusters/`。**修正**：`src()` helper 并非死代码——它被「不得回流」断言使用（`ClusterUpstreams.vue` / `ClusterNodes.vue` 必须读取抛错），目录删除后 ENOENT 抛错恰是断言语义，故 helper 保留并补注释说明。同类 `views/clusters/...` 读取断言散布在 StaticResourceList.scoped / CentralList / GlobalRuleList 等守卫（均为 expect-throw，目录删除不破坏其语义）。collectVue 型守卫均排除 `__tests__`，迁移不影响任何守卫扫描面。

### D5 AGENTS.md 约定编号

追加为关键约定 **#101**（当前最大 #100），内容按提案口径：新增色值走 token、SVG fill 等字面量例外、存量触碰才改、不立专项批量替换。

## Risks / Trade-offs

- [收紧后的正则未来误伤合法列表调用] → 合法列表拉取在 .vue 层只应经共享工具（本就是 #96 红线），误伤即违规，属守卫本职；动作端点由反引号判别点排除。
- [fetchAllCloudNodes 失败语义差异（all-or-nothing vs 单页）] → 现网规模下两者不可区分；>500 节点时新语义更正确（不会静默截断续页）。
- [删除组件后有隐藏的动态引用（h()/:is）] → 盘点已做标识符级全仓检索（含模板/测试），生产引用仅 1 条陈旧注释；删除后 `vue-tsc -b` + 全量 vitest 双重验证兜底。
- [测试文件迁移破坏路径断言] → 迁移前 grep 路径引用 + 迁移后全量 vitest。

## Migration Plan

单提交可整体 revert；无数据/接口影响。实施顺序：D1（RED）→ D2（GREEN）→ D3 → D4 → D5 → 全量验证（`vue-tsc -b` + `vitest run --maxWorkers=4` 波动判定 + 真机验收 12345 集群详情弹窗/节点列表）→ 按用户指令提交与归档。
