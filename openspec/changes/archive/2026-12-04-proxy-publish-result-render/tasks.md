# Tasks

## 1. 共享渲染器 + 单元行为锁（TDD）

- [x] 1.1 RED：新建 `src/utils/__tests__/publishResultRender.test.ts`，按 design D3 五形态断言；跑测红（`Failed to resolve import "../publishResultRender"`，模块不存在，RED 证据）
- [x] 1.2 GREEN：`useClusterUtils.ts` 的 `PublishResultData` / `PublishOptions` 加 `export`（仅关键字）；新建 `src/utils/publishResultRender.ts` 逐字迁移 45 行渲染体；1.1 复跑 **5/5 全绿**

## 2. 源码守卫（TDD 红先行，design D4）

- [x] 2.1 新建守卫 `src/views/__tests__/publishResultRender.source.test.ts`（标记垄断 + 消费方接线双断言）；在**未接线**的当前代码上跑，**双红**（两页内联标记命中 + 无 renderProxyPublishResult 引用，RED 证据）
- [x] 2.2 StaticResourceList 不受波及核验：接线后 `grep '══════ 节点同步结果' src/views/StaticResourceList.vue` 零命中（紧凑形态天然不命中，无误伤）

## 3. 两页接线（GREEN）

- [x] 3.1 两页接线（45 行内联体 → `handleResult: renderProxyPublishResult`；import 区换装并移除失用的 routeLabel 导入）；守卫+单测+两页组件测试四文件复跑 **63/63 全绿**
- [x] 3.2 迁移保真复核：git HEAD 删除体 vs 渲染器函数体，归一化（剥缩进/空行）后 **34 行实质代码逐行一致**（diff 仅剥离回调闭合后的无关行）；两页 diff 各约 −39/+2

## 4. 验证与收口

- [x] 4.1 `cd frontend && npx vue-tsc -b` EXIT 0
- [x] 4.2 `npx vitest run --maxWorkers=4`：246 passed / 253 文件（= 251 + 2 新测试 ✓）；7 个失败文件（含本批触碰的 DnsUdpProxyList「退出批量管理」）隔离复跑 **7/7 全绿**（241/241；该文件另在四文件复跑亦绿）→ 全部定性环境波动（#58 协议），无稳定回归（日志 /tmp/opencode/vitest-batchb.log）
- [x] 4.3 真机验收（http://localhost:12345，Playwright 脚本 /tmp/opencode/batchb-verify.mjs）：四层代理「9970」发布 → 节点 192.168.100.42 Edge 不可达走 error 失败路径，日志完整呈现共享渲染器输出（════ 标记/状态头行/❌ 节点行带「（直连）」/错误明细/❌ 终态/重新发布按钮），**5 项检查全 PASS**（截图 /tmp/opencode/batchb-publish-log.png）
- [x] 4.4 提交：范围复核 + `git diff --cached` 对照撰写 + 提交后复验（lint-staged 重排风险，#316）；push 按用户指令

## Workflow follow-up

- 归档（openspec archive + push）按用户指令执行，不在本任务内
- 后续队列：批 C（yaml 收敛）、评估项（json 编辑器合并评估、P2-7 两处 page_size 裁决）
