# Proposal: regional-common-rewrite-section

## Why

「路局配置生成」的 23 条路由里，6 条 `-main` 路由内嵌的 `response_rewrite`（Location 6 + body 14）是**同一份数据的六次重复**（约 60 行 × 6）；`proxy_rewrite` 则是「同构模板 + 按服务取值」。整包 JSON 里看不出这个结构，交付核对时难以回答「这份规则是通用的还是这条路由独有的、都用在哪些路由上」。

## What Changes

生成结果与交付说明中把两类规则**单独呈现并标注使用范围**：

1. **通用 response_rewrite**：单独成块输出一次，标注「用于 6 条 `-main` 路由」（列出 name）；
2. **proxy_rewrite 模板**：占位符模板一块 + 按服务取值表，标注「用于除 `50003-to-index` 外的 22 条路由；Host 三件套随服务内网地址变化」。

各路由 JSON 保持完整内联（Edge 直配需要完整对象，不做引用式拆分）——本变更只改**呈现与导出**，不改生成数据。

## Impact

- `utils/tools/regionalConfig.ts`：新增 `buildCommonRewriteDocs()` 纯函数；
- `Tools.vue`：结果区顶部新增「通用改写规则」组（两个可复制块 + 使用范围标注）；
- Markdown 交付说明新增「## 通用改写规则」节；
- 设计页同步（保持 parity）。
