# Tasks: regional-sub-service-rewrites

- [x] 1.1 `regionalConfig.ts`：`RegionalSubService` 类型 + 4 项默认值 + menu-getRouters 生成（规则次序 82/83/path85/85/95）+ 留空跳过语义 + 校验扩展
- [x] 1.2 基线夹具扩为 24 条（含现网 menu-getRouters 逐字结构）；markdown 说明行更新
- [x] 2.1 `Tools.vue`：「附加子服务」输入组 + 计数 chips 更新；toolHelp 文案更新（范围外清单收敛）
- [x] 3.1 单测：24 条逐字比对（23 条 log-only + 50001-main 归一化）；子服务地址改动零残留；留空跳过；md 说明
- [x] 3.2 设计页同步 + 真机核验

as-built（2026-12-11）：
- 生成 24 条；menu-getRouters 与现网（库 id=24 v3）逐字一致（5 条规则次序 82/83/path85/85/95；path 规则替换值无闭合引号——与 -main 的 path 规则不同形态，现网如此、逐字保留，组件探针抓出）
- 附加子服务输入组 4 行（端口固定、地址可编辑、留空=未部署→规则跳过、全空→不生成本路由）；校验、markdown「附加子服务」表、toolHelp 范围外清单收敛（剩 50023/50085/50095）
- 验证：单测 17/17（逐字比对含转义形态、零残留改用规则内容断言——JSON 里点被转义，直接 includes 会假阴）；全量 vitest 3918/3918；vue-tsc EXIT 0；真机 tools?tool=regional 改子服务地址 menu 规则实时重算（tools-menu.png）
- 追加裁决（2026-12-11）：子服务对外端口也放开输入（原设计固定）；新增校验三态（范围/重复/与服务端口冲突），主 spec 已同步
