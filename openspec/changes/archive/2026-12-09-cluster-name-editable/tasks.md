# Tasks: cluster-name-editable

## 1. 表单（D1–D3）

- [x] 1.1 名称输入解除 `:disabled="!!editingCluster"`；编辑态 hint 改为技术标识说明
- [x] 1.2 `handleSubmit` 拆分：名称变化（仅编辑）→ 确认弹窗 → `doSubmit`；未变化直接提交
- [x] 1.3 校验链不变（NAME_PATTERN / 显示名称必填 / 后端重名 400 透出）

## 2. 测试（D4）

- [x] 2.1 编辑态可输入 + hint 新文案（替换原「不可修改」断言）
- [x] 2.2 改名 → 确认：取消不发 PUT；确认 → PUT 携带新名
- [x] 2.3 名称未变不弹确认；新建态无 hint
- [x] 2.4 非法名/重名拦截（前端校验 + 后端 detail 透出）

## 3. 真机验收与收口

- [x] 3.1 真机：编辑集群改各 → 确认 → 卡片标题条/下拉/⌘K 即时显示新名；只改显示名不弹确认
- [x] 3.2 `npx vue-tsc -b` EXIT 0 + 全量 vitest 零失败 + `openspec validate --all` 收口
