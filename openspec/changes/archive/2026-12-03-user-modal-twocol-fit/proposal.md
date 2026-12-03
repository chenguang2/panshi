# Proposal: user-modal-twocol-fit（modal-scroll-redesign ④-F）

## Why

用户新建/编辑弹窗是全站弹窗纵向滚动最严重的一处（普查实测 body 1045px：1366×768 溢出 562px、1600×900 仍溢 457px）——权限 6 组 27 键 + 集群权限全平铺。用户经两轮方案对比后裁决采用 **④-F：m-xl 左右双栏**（左=账号+集群权限，右=资源权限卡片），并已用真实数据详版示例页逐态确认（`docs/ui/tmp/user-modal-xl-twocol.html`，可交互、四状态+现网对照）。

## What Changes

- **UserList.vue 用户表单弹窗** 宽度 `modal-wide`(800) → `m-xl`(1000，既有档)；body 双栏：左栏 320px = 账号（用户名/密码·重置密码/角色/状态）+ 集群权限（虚线分隔）；右栏 = 资源权限（现网 `.perm-group` 卡片选择方式原样保留：组头全选框+组名+计数，卡体多列勾选）
- **状态控件**：勾选框「启用」→「启用│禁用」分段选择（与 ① 节点弹窗对齐；`formState.status` 布尔语义与提交转换不变）
- **权限组密度微调三处**（结构/类名/交互零改动，页面 CSS 注释标注现网值→新值）：组头内距 9px→4px 12px、卡间距 10px→5px、body 列宽 minmax(150px)→minmax(130px)（右栏 608px 下 3 列→4 列）；「SSL 证书（CA / 服务器）」长标签跨两列不折行
- **组头计数语义**：未选时「9 项」（与现网一致）；有勾选变「9 项 · 已选 9/9」
- **管理员分支**：权限两节照现网隐藏；双栏下账号回落单列 + 「管理员 = 全部资源与全部集群」说明面板（避免空洞右栏）
- **验收**：1366×768 弹窗总高 ≤85vh 零纵向滚动（实测详版页 625px/653px）；e2e modal-fit 增补用户弹窗用例（含管理员切换后再断言）

## Capabilities

**Modified Capabilities**:

- `modal-shell` — 「内容满高收纳」需求扩围：用户弹窗（④）纳入零滚动断言；新增 m-xl 双栏形态、状态分段选择、管理员说明面板三个场景。

**New Capabilities**: 无。

## Impact

- `frontend/src/views/UserList.vue` — 弹窗模板重排 + scoped CSS（um-cols 双栏、密度微调、admin 面板、状态 seg）
- `frontend/e2e/modal-fit.spec.ts` — 增补 ④ 用例
- 测试同步：UserList.test.ts（`.modal-wide` 选择器 → `.m-xl`；勾选计数断言随状态分段反转）
- 不触及后端；权限数据源 `permissionGroups.ts` 不动
