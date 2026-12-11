# 变更影响：regional-common-rewrite-section

## ADDED Requirements

### Requirement: 通用改写规则单独呈现并标注使用范围

工具 SHALL 把 `response_rewrite`（全部 `-main` 路由共用的一份）与 `proxy_rewrite`（同构模板 + 按服务取值）单独呈现：通用 `response_rewrite` 输出一次并列出使用的路由 name；`proxy_rewrite` 给出占位符模板与按服务取值表，并标注使用/不使用的路由。各路由 JSON SHALL 保持完整内联（Edge 直配需要完整对象），呈现拆分 SHALL NOT 改变生成数据。

#### Scenario: 通用 response_rewrite 块与使用范围

- **WHEN** 以上海局基线生成并查看「通用改写规则」区
- **THEN** `response_rewrite` 只输出一份（Location 6 + body 14），标注用于 `50001-main`～`50008-main` 共 6 条路由

#### Scenario: proxy_rewrite 模板与范围

- **WHEN** 查看 proxy_rewrite 块
- **THEN** 给出含 `<内网 ip:port>` 等占位符的模板、按服务取值表，并标注「除 `50003-to-index` 外的 22 条路由使用」

#### Scenario: 交付说明含同一节

- **WHEN** 下载 `<局名>-路由配置.md`
- **THEN** 「## 通用改写规则」节存在且与界面呈现一致
