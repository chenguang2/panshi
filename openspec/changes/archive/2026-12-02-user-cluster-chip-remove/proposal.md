# Proposal

## Why

用户管理「添加/编辑用户」弹窗的集群权限区，已选集群以标签形式展示（`.selected-cluster-tag`），每个标签右侧有 `×`。**点 `×` 不能移除该集群**，必须重新打开「选择集群」弹窗取消勾选再确认。

用户 2026-12-02 实测报告。根因（`views/UserList.vue`）：

- 标签渲染 `v-for="cid in selectedClusterIds"`，但 `×` 绑的是 `toggleCluster(cid)`（`UserList.vue:316`）；
- `toggleCluster` 只操作**选择弹窗的草稿** `pickerDraft`（`:936-940`），而 `selectedClusterIds` 只在 `confirmPicker()` 时由草稿整体覆盖（`:904-906`）；
- 于是点标签 `×` 时：弹窗关着 → 草稿被改、已选集不变 → 标签纹丝不动；若草稿里恰好没有该 id，`toggleCluster` 还会把它**加进草稿**（隐藏状态污染，下次开弹窗虽被重置，但当下「已选 N 个集群」计数会错）。

## What Changes

- 新增 `removeSelectedCluster(id)`：直接从 `selectedClusterIds` 移除（并同步清掉草稿中的同 id，保持两条列表一致）；
- 标签 `×` 改绑 `removeSelectedCluster(cid)`；
- 选择弹窗内的勾选 / 分组反选继续走 `toggleCluster` / `toggleGroup`（草稿语义不变，`取消` 仍还原快照）。

## Capabilities

### New Capabilities

（无——`skip_specs: true`，纯缺陷修复）

### Modified Capabilities

（无）

## Impact

- 仅 `frontend/src/views/UserList.vue`（新增函数 + 一处事件绑定）。
- 新增用例：`UserList.test.ts`「标签 × 直接移除集群」——先 RED（现状标签仍在）后 GREEN。
- 不改选择弹窗的暂存/取消语义（既有「集群 picker 取消还原」用例必须继续绿）。
