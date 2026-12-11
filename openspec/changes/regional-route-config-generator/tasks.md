# Tasks: regional-route-config-generator

- [ ] 1.1 `utils/tools/regionalConfig.ts`：类型 + `BASE_SERVICES`（上海局现网 6 项，无备用字段）+ `parseAddress`
- [ ] 1.2 `generateRegionalRoutes(input)`：23 条路由（name = `<端口>-<后缀>`），Location 6 + body 14 跨服务重建
- [ ] 1.3 `validateRegionalInput`：地址格式 / 端口唯一 / 内网地址重复 / 与基线同值
- [ ] 1.4 导出构造：逐条 JSON、整包 JSON、`<局名>-路由配置.md`（服务表 + 上游清单 + 23 小节）
- [ ] 2.1 `Tools.vue`：rail 增「路局配置」+ 面板（3 列输入表 / 高级参数 / 汇总 chips / 分组折叠 / 导出）
- [ ] 3.1 单测：以库内 23 条为夹具做逐条深比对（22 条全等 + `50001-main` 规则数归一化）；改地址后旧值零残留；校验与导出
- [ ] 3.2 守卫：工具条目注册 + 生成器零 `api`/`fetch` 引用
- [ ] 4.1 真机：默认输入显示「22 一致 / 1 归一化」；改成都局地址后 23 条同步；明暗两态截图
