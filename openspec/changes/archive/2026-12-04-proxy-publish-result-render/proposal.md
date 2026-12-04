# Proposal

## Why

批 B 立项前核查修正了盘点 P1-2（勘误记录：`docs/refactoring/frontend-refactor-inventory-2026-12-04.md` 勘误节）：三页发布循环早已收敛共享 `executePublish`，真实残余是 `StreamProxyList.vue:771` 与 `DnsUdpProxyList.vue:596` 的 `handleResult` 结果渲染体**逐字相同**（45 行 ×2，diff 为空）——发布日志语义变更时须双处同步，是 #51 漂移风险的现存实体。用户裁决方案 A（2026-12-04）。

## What Changes

- 新建共享渲染器 `src/utils/publishResultRender.ts`：导出 `renderProxyPublishResult(data, addLog, progress)`，**逐字迁移**两页的 45 行渲染体（状态/消息/版本头行 + ════ 节点同步结果 ════ 块：逐节点 icon/节点/路由标注/状态/消息/错误/stdout 多行 + ok/partial/else 终态）
- `useClusterUtils.ts` 既有 `PublishResultData` / `PublishOptions` 接口加 `export`（渲染器参数类型的单一事实源，不复制结构类型；仅加关键字，不加逻辑行）
- `StreamProxyList.vue` / `DnsUdpProxyList.vue` 的 45 行内联 `handleResult` 替换为 `handleResult: renderProxyPublishResult`（import 接线，各约 −44/+2 行）
- 新增源码守卫：`══════ 节点同步结果 ══════` 标记全站只允许出现在共享渲染器文件；两页必须引用 `renderProxyPublishResult`
- 新增渲染器单测：五形态行为锁（ok / partial / fail 终态、节点带 message+error+stdout 多行、空 results「⚠️ 无节点同步结果」）

**不动的部分**：`StaticResourceList.vue:883` 的第三形态（静态资源合法定制）；其余走 `executePublish` 默认渲染的消费方；`executePublish` 本体零改动。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

（无——日志输出逐字不变，纯实现收敛；`.openspec.yaml` 设 `skip_specs: true`。）

## Impact

- 新文件：`src/utils/publishResultRender.ts`、`src/utils/__tests__/publishResultRender.test.ts`、`src/views/__tests__/publishResultRender.source.test.ts`
- 修改：`src/views/StreamProxyList.vue`、`src/views/DnsUdpProxyList.vue`（内联体换共享引用）、`src/composables/useClusterUtils.ts`（两个接口加 export）
- 验证面：渲染器单测 + 两页组件测试复跑 + `vue-tsc -b` + 全量 vitest（波动判定）+ 真机发布日志目检（四层代理页，demo 资源）
