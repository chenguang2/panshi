# Tasks

## 1. 守卫收紧与节点装载收敛（P1-1，design D1/D2）

- [x] 1.1 RED：收紧 `src/views/__tests__/clusterNodesFullFetch.source.test.ts` 的 `INLINE_NODE_FETCH` 为「反引号定界完整列表 URL」模式（扫描面维持 views/components 的 .vue 不变）；跑 `npx vitest run src/views/__tests__/clusterNodesFullFetch.source.test.ts`，断言恰好红在 `ClusterDetailModal.vue`（实测：唯一 offender，动作端点零误伤）
- [x] 1.2 GREEN：`src/components/ClusterDetailModal.vue` 节点装载改调 `fetchAllClusterNodes<Node>(id)`（核对导出签名：`fetchAllClusterNodes<T>(clusterId): Promise<T[]>`，类型走 `@/types` 既有 `Node`；失败沿用 catch 清空兜底；移除失用的 `api` import）；守卫复跑 4/4 全绿，并把该文件补进守卫 CONSUMERS 清单钉住
- [x] 1.3 守卫反向自证：node -e 反向验证（旧链式绕过形态命中 true；POST 集合写 / 动作端点 / 修复后调用均 false）+ 终版正则（双判别点：闭合模板 + `.get(` 邻接，实施期修正——仅反引号闭合会误伤 NodeFormModal 建节点 POST）对 `src/views`+`src/components` 手工 grep 零命中；design.md D1 已回写修正记录

## 2. 孤儿组件与残留清理（P2-3/P2-4，design D3/D4）

- [x] 2.1 删除 `src/components/resource-cells/IndexCell.vue`、`RouteMethodsCell.vue`、`UpstreamTargetsCell.vue` 及 `__tests__/` 下各自专属测试文件；`cells.source.test.ts` 的 `CELL_FILES` 收窄为 `['NodeStatusCell.vue']` 并同步改写其头部注释（说明删因与符号去向）
- [x] 2.2 三个旧符号（`IndexCell` / `RouteMethodsCell` / `UpstreamTargetsCell`）追加进 `src/composables/__tests__/zeroConsumerCleanup.source.test.ts` 的「旧符号零出现」清单（沿用其单词边界匹配机制）；`src/views/NodeList.vue:189-191` 注释改写为描述性措辞，不再出现已删组件名（#93⑧）
- [x] 2.3 迁移 `ClusterTabSharedForms.source.test.ts` → `src/views/__tests__/`（实施期修正：`src()` helper **保留**——它是「不得回流」断言的读取机制，目录删除后 ENOENT 抛错即断言语义，已补注释；design D4 回写修正）并删空目录 `src/views/clusters/`；三文件复跑 28/28 全绿
- [x] 2.4 清理核验：三个旧符号仅剩守卫测试自身体内的钉死条目（cells 头注释 + zeroConsumerCleanup 断言）；`views/clusters` 引用均为各守卫的 expect-throw 读取断言（ENOENT 语义不受目录删除影响）

## 3. 色值 token 口径成文（P2-6，design D5）

- [x] 3.1 `AGENTS.md` 追加关键约定 #101：生产代码新增色值一律走 `style.css` CSS 变量 token（--accent/--border/--surface 等）；SVG 图标 fill 等静态字面量例外；存量 260 处 hex 不专项批量替换、触碰才改（同 #27 增量治理口径），并指向 `docs/refactoring/frontend-refactor-inventory-2026-12-04.md` P2-6 作证据源

## 4. 验证与收口

- [x] 4.1 `cd frontend && npx vue-tsc -b` EXIT 0（2026-12-04 实测）
- [x] 4.2 `npx vitest run --maxWorkers=4`：248 passed / 251 文件（= 254 − 3 个已删孤儿测试 ✓）；3 个失败文件（ClusterFormModal / CentralList / RelayGateways）均非本批触碰，隔离复跑 ClusterFormModal + RelayGateways 全绿、CentralList 文件内失败用例轮换（全量红「route=relay 经中继」→ 三文件跑红「静态提示」）、单文件两连绿 22/22 → 全部定性环境波动（#58 协议），无稳定回归（日志 /tmp/opencode/vitest-batcha.log）
- [x] 4.3 真机验收（http://localhost:12345，Playwright 脚本 /tmp/opencode/batcha-verify.mjs）：① 集群详情弹窗节点列表经收敛路径正常渲染（节点标签 192.168.100.235:80，截图 /tmp/opencode/batcha-detail-modal.png）；② 节点管理序号列前 5 值 [1,2,3,4,5] 正常（截图 /tmp/opencode/batcha-node-list.png）
- [x] 4.4 暂存范围复核 + 分两笔提交（docs 存档 / 批 A 实现，提交信息对照 `git diff --cached` 撰写）+ 提交后复验（lint-staged 重排风险，#316）

## Workflow follow-up

- 归档（`openspec archive` + push）按用户指令执行，不在本任务内
- 批 B（P1-2 发布循环收敛）、批 C（yaml 收敛）为后续独立变更，另立后另行批复
