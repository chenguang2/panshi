# Tasks: regional-common-rewrite-section

- [x] 1.1 `regionalConfig.ts`：`buildCommonRewriteDocs(services, routes)`（通用 response_rewrite + 使用路由列表、proxy_rewrite 模板 + 按服务取值表 + 使用/不使用清单）
- [x] 1.2 Markdown 导出新增「## 通用改写规则」节（块 + 使用范围标注）
- [x] 2.1 `Tools.vue`：结果区顶部「通用改写规则」组（两块 JSON + used-by 标注 + 复制按钮）
- [x] 3.1 单测：6 条 main 共用同一份 response_rewrite；proxy_rewrite 22 条使用 / to-index 不用；模板占位符；markdown 含新节
- [x] 3.2 设计页同步 + 真机核验

as-built（2026-12-11）：
- `buildCommonRewriteDocs()`：通用 response_rewrite（6 条 -main 共用）+ proxy_rewrite 占位符模板 + 按服务 6 行取值 + 使用/不使用清单（22/1：仅 50003-to-index 的 redirect 不用）
- Tools.vue 结果区顶部「通用改写规则」组（两块 JSON + used-by 标注 + 复制）；markdown 交付说明在「路由清单」前新增「## 通用改写规则」节；设计页同步四处
- 验证：单测 13/13（共用一致性逐条断言、范围清单、模板占位符、md 新节）；全量 vitest 3914/3914；vue-tsc EXIT 0；真机 tools?tool=regional 与设计页 DOM 顺序核验（标题 → 两块 → 6 组）
