# Proposal

## Why

全站弹窗/抽屉是常驻挂载（`:visible` prop 控制显隐），局部 UI 状态（activeTab、展开布尔等非表单状态）在两次打开之间天然保留。路由管理编辑弹窗曾有同类缺陷（`route-form-modal-state-reset` 两轮修复），2026-12-14 全站盘查确认表单类弹窗复位已完整，但仍有 2 处非表单状态残留：执行结果抽屉换任务后停留在上一次的 Tab（失败任务跳 stderr 后，打开成功任务仍停在 stderr 而非概要）；SSL 查看抽屉换证书后 mTLS 折叠块保持展开。

## What Changes

- `NodeExecutionResultDrawer.vue`：打开抽屉（visible false→true）时 `activeTab` 复位回「概要」；保留「结果 rc≠0 且有 stderr → 自动跳 stderr」的既有行为。
- `SslViewDrawer.vue`：换证书复位 `mtlsViewExpanded`（并入既有防串钥 watch，与 `showPrivateKey`/`showSignKey` 同待遇）。
- `AGENTS.md` 关键约定新增一条：常驻挂载弹窗/抽屉打开时必须复位**全部**局部 UI 状态（含 activeTab/展开布尔，不只表单字段）。
- 组件测试钉死两处行为（TDD：先红后绿）。

## Capabilities

### New Capabilities

- `modal-open-state-reset`: 常驻挂载弹窗/抽屉在每次打开或换记录时，局部 UI 状态（Tab 选中、折叠/展开态）必须复位，不显示上一次会话或上一次记录的残留状态。

### Modified Capabilities

<!-- 无既有 spec 级行为变更 -->
