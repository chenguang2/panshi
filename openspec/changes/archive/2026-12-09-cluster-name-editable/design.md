# Design: cluster-name-editable

## D1 表单改动（ClusterFormModal.vue）

- 名称输入：删除 `:disabled="!!editingCluster"`；`@blur="validateName"` 保持。
- 编辑态 hint：`技术标识：日志、审计与脚本引用按此名称记录；仅调整对外展示请改『显示名称』`（新建态不显示 hint）。
- 快照 `formSnapshot()` 已含 `form.name` → 改名即被 `isDirty` 捕获（误关保护无需改）。

## D2 改名确认（仅编辑且值变化）

`handleSubmit` 拆为两段：

1. `handleSubmit()`：校验（名称必填 + NAME_PATTERN、显示名称必填）→
   - 若 `editingCluster && form.name !== editingCluster.name` → `showOverlayModal({ title: '确认修改集群名称？', content: … , okText: '确认修改', cancelText: '取消', onOk: () => void doSubmit() })`；
   - 否则 `void doSubmit()`。
2. `doSubmit()`：现有 POST/PUT 逻辑原样（含区域引导、错误透出）。

确认文案（D2 定稿）：

- 「集群名称是技术标识：审计日志与历史发布记录中已存在的旧名称不会回溯；按旧名称引用该集群的外部脚本、文档或书签将失效。」
- 「仅想调整展示名称时，改『显示名称』即可。」

## D3 校验与错误

- 不变：`validateName()`（必填 + NAME_PATTERN）、显示名称必填、后端 400 重名经 `catch` 的 `message.error(detail)` 透出。

## D4 测试（components/__tests__/ClusterFormModal.test.ts）

1. 编辑态名称输入 `disabled` 为 false（改原断言）
2. 编辑态 hint 文案 = 新技术标识说明（替换「创建后不可修改」断言）
3. 改名 + 保存 → 弹确认；点「取消」→ 不发 PUT
4. 改名 + 保存 → 确认 → PUT 载荷 `name` 为新值
5. 名称未变（只改显示名）→ 不弹确认，直接 PUT
6. 新建态无 hint、名称可输入（现状保持）
