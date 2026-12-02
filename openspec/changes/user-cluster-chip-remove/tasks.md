# Tasks

- [x] 1. RED：`UserList.test.ts` 增「标签 × 直接移除集群」——编辑 qcg（已选集群A）→ 点 `.selected-cluster-tag .remove` → 断言标签数为 0 且「暂未选择集群」出现；现状必失败
- [x] 2. GREEN：`UserList.vue` 增 `removeSelectedCluster(id)`（同时清 `selectedClusterIds` 与 `pickerDraft`），标签 × 改绑它
- [x] 3. 回归：`UserList.test.ts` + `UserList.pagination.test.ts` 全绿（尤其「集群 picker 取消还原」不得回归）
- [x] 4. 真机验证：localhost:12345 → 用户管理 → 编辑非 admin 用户 → 点标签 × 立即移除；再开弹窗确认勾选态一致
- [x] 5. `vue-tsc -b` + `eslint` 改动文件；`openspec validate user-cluster-chip-remove` → 提交 → 归档 → push
