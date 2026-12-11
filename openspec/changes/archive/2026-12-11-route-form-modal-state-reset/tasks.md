# Tasks: route-form-modal-state-reset

- [x] 1.1 `RouteFormModal.vue`：`formSession` 计数器（visible=true 自增）+ `RouteAdvancedMatch` 加 `:key`
- [x] 1.2 `RouteFormModal.vue`：visible watch 新建分支补 `pluginConfigIds.value = []`
- [x] 2.1 新测试 `routeFormModalStateReset.test.ts`：T1 高级匹配跨路由清零（先红后绿）
- [x] 2.2 同文件：T2 新建路由 plugin_config_ids 不残留（先红后绿）
- [x] 3.1 收口：`vue-tsc -b` + 全量 vitest + 既有 RouteFormModal.test.ts 全绿（同域回归）
  as-built 补充：实现中发现仅 `:key` 重挂载不够——visible watch 是 async（`await loadPlugins()` 在表单回填之前），
  重挂载的新实例会在 await 间隙用**上一路由的旧 form.advancedMatch** 跑 immediate 解析，随后被防误清守卫吞掉
  （组件测试 T1 抓出）。因此把整个表单回填（编辑/新建两分支的同步字段赋值）前移到 `await loadPlugins()` 之前，
  API 依赖的加载（路由插件/上游/插件组）留在 await 之后。真机复验用户操作序列：
  50001-static(2 条) → 50001-config-js(**0 条**，修复前 2 条) → 50001-static(2 条) 全部符合预期。
