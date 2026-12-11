# Tasks: regional-route-config-generator

- [x] 1.1 `utils/tools/regionalConfig.ts`：类型 + `BASE_SERVICES`（上海局现网 6 项，无备用字段）+ `parseAddress`
- [x] 1.2 `generateRegionalRoutes(input)`：23 条路由（name = `<端口>-<后缀>`），Location 6 + body 14 跨服务重建
- [x] 1.3 `validateRegionalInput`：地址格式 / 端口唯一 / 内网地址重复 / 与基线同值
- [x] 1.4 导出构造：逐条 JSON、整包 JSON、`<局名>-路由配置.md`（服务表 + 上游清单 + 23 小节）
- [x] 2.1 `Tools.vue`：rail 增「路局配置」+ 面板（3 列输入表 / 高级参数 / 汇总 chips / 分组折叠 / 导出）
- [x] 3.1 单测：以库内 23 条为夹具做逐条深比对（22 条全等 + `50001-main` 规则数归一化）；改地址后旧值零残留；校验与导出
- [x] 3.2 守卫：工具条目注册 + 生成器零 `api`/`fetch` 引用
- [x] 4.1 真机：默认输入显示「22 一致 / 1 归一化」；改成都局地址后 23 条同步；明暗两态截图

as-built（2026-12-11 实施）：
- 生成器单点 `utils/tools/regionalConfig.ts`（纯函数，零 api/fetch——守卫用例钉死）；基线夹具 = 库内 23 条（fixtures/shanghai-regional-routes.json，2026-12-11 修数后提取）
- Tools.vue 第 15 个工具「路局配置」（icon sliders）：3 列服务表 / 高级参数（权重+超时）/ chips / 校验 / 6 组折叠 / 单条复制下载 / 整包导出；重置=上海局基线
- 有意修正按裁决落地：每条路由 log_process:{}（按文档）、config-js 带 server_port（按文档）、50001-main body 归一化 14 条；toolHelp.ts 补 regional 六段文档，两处 14→15 守卫同步
- 验证：单测 10/10（22 条 log_process-only + 50001-main 归一化逐字断言、零残留、改端口联动、校验、导出、纯前端契约）；vue-tsc EXIT 0；全量 vitest 3911/3911；真机 tools?tool=regional 改地址实时重算（截图 tools-regional.png / tools-regional-dark.png）
