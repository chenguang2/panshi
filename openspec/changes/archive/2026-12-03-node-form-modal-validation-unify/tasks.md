# Tasks

- [x] 1. 组件：`NodeFormModal.vue` 模板改 `.form-group`/`.form-label`/`.form-error`，`<a-form>`/`<a-form-item>`/`<Rule>` 全退场
- [x] 2. 组件：新增 `formErrors` + `validateAll()`（文案与边界照旧），字段变更清错误；`handleSubmit` 改为同步校验
- [x] 3. 测试：按 D2 断言反转清单改 `NodeFormModal.test.ts`（标签/错误选择器、去 async-validator 等待），13 条用例意图逐条保留
- [x] 4. 回归：`NodeFormModal.test.ts` + `NodeList.source.test.ts` + `CentralList.source.test.ts` + NodeList 相关组件测试全绿
- [x] 5. `vue-tsc -b` + `eslint` 改动文件 + 全量 vitest + build
- [x] 6. 真机：节点管理「添加节点」空表提交逐字段报错；填全可创建（不提交真实节点则只测报错分支）
- [x] 7. `openspec validate node-form-modal-validation-unify` → 提交 → 归档 → push
