# Tasks: user-modal-twocol-fit（④-F）

## 1. RED：守卫先行

- [x] 1.1 modal-fit.spec.ts 增 ④ 用例：打开新建用户弹窗断言零纵向滚动 → 角色切管理员再断言；实现前跑确认红（溢出 562px）

## 2. UserList.vue 弹窗重排

- [x] 2.1 宽度 modal-wide → m-xl；body 双栏 um-cols（左=账号+集群权限，右=资源权限卡片）；admin 回落单列 + 说明面板
- [x] 2.2 状态勾选框 → 「启用│禁用」分段（setStatus，formState.status 布尔不变）；用户名/密码/角色绑定与校验不动
- [x] 2.3 权限组密度微调三处（header 4px 12px / 卡距 5px / minmax 130px）+ SSL 项 perm-span2 + 组头计数语义（未选「N 项」、有选「N 项 · 已选 n/N」）
- [x] 2.4 集群权限块迁左栏（虚线分隔、已选 n 标题、chips+选择集群 picker 不动）

## 3. 测试同步与收口

- [x] 3.1 UserList.test.ts：`.modal-wide` → `.m-xl` 选择器；勾选计数断言 ≥2 → ≥1（启用勾选框退役）
- [x] 3.2 GREEN：modal-fit 全绿；UserList.test / UserList.pagination.test 绿；`npx vue-tsc -b` 零错误
- [x] 3.3 截图四态（创建/勾选三态/编辑/管理员）存 verification/
- [x] 3.4 `openspec validate user-modal-twocol-fit` 0 error
- [x] 3.5 管理员态 v2 修订（2026-12-03 用户裁决：初版回落单列致控件错位）：双栏保持、右栏=说明面板；e2e 增面板可见断言 + 截图更新
