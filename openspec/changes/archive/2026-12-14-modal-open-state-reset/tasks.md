# Tasks

## 1. 前置核查

- [x] 1.1 确认 `NodeExecutionResultDrawer` 三个消费方（NodeList/EdgeAutostart/RelayGateways）的 visible 均为每任务翻转，复位触发点成立（已完成于盘查，实现前复核）
- [x] 1.2 确认 `SslViewDrawer` 防串钥 watch（ssl-ux-review-fixes）现状与 `mtlsViewExpanded` 声明点

## 2. TDD 红灯

- [x] 2.1 `NodeExecutionResultDrawer.test.ts` 新增：失败任务自动跳 stderr 后，重开显示成功任务应回到「概要」Tab（先验证失败）
- [x] 2.2 `SslViewDrawer.test.ts` 新增：查看证书 A 展开 mTLS 后换证书 B，折叠态复位为收起（先验证失败）

## 3. 实现（绿灯）

- [x] 3.1 `NodeExecutionResultDrawer.vue`：新增 `watch(() => props.visible)`，打开即 `activeTab.value = 'summary'`
- [x] 3.2 `SslViewDrawer.vue`：防串钥 watch 内补 `mtlsViewExpanded.value = false`
- [x] 3.3 `AGENTS.md` 关键约定新增条目（常驻弹窗/抽屉打开复位全部局部 UI 状态；不预建无消费方的 composable）

## 4. 验证

- [x] 4.1 两个组件测试文件全绿
- [x] 4.2 相关域回归：`npx vitest run src/components/__tests__/NodeExecutionResultDrawer.test.ts src/components/__tests__/SslViewDrawer.test.ts` 及消费方相关测试（AppSidebar/EdgeAutostart/RelayGateways 若有挂载用例）
- [x] 4.3 `npx vue-tsc -b` 通过
