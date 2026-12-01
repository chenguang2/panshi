# Tasks

- [x] 1. ColumnConfigPopover.vue 升级：`.pop-hint-line` 图标提示行（resizeH + 全文含列序）、重置按钮左对齐紧随提示行、触发按钮内建默认插槽、placement bottomRight、actions/search 模型改可选默认
- [x] 2. 迁移 NodeList.vue（含 allActions 操作按钮区）；3. 迁移 UpstreamList.vue / RouteList.vue；4. 迁移 EdgeAutostart.vue（删 `.as-pop-hint` scoped）
- [x] 5. 四个既有消费方（UserList/AuditLog/NodeTaskCenter/RelayGateways）删 slot 触发按钮
- [x] 6. 删 style.css 1548–1635 死 CSS 块
- [x] 7. mockupParity.source.test.ts 守卫更新（r6-③ 图标提示行、触发器 ▾ 改指共享组件）
- [x] 8. 新增 ColumnConfigPopover.source.test.ts（单一实现守卫：src 禁内联「选择显示列」弹层 + 基线解剖断言）+ ColumnConfigPopover.test.ts 行为测试
- [x] 9. NodeList/RouteList/UpstreamList/EdgeAutostart 相关测试适配
- [x] 10. 定向 vitest + `vue-tsc -b` 全绿
- [x] 11. 真机 Playwright 全 8 页弹窗截图对照（节点/上游/路由/自启动/用户/审计/节点任务/中继）
- [x] 12. `openspec validate --all` 0 error 收口
