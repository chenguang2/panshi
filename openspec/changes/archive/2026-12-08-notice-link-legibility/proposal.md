# Proposal

## Why

部分失败卡片警示条（`.lp-notice`）内的「重发失败节点 / 查看差异」动作链接不可读（用户实测报告，四层代理 9970 卡）：实测三重根因——① 链接字重 600 与卡片标题 600/700 同档，字重失去「这是链接」的信号；② 链接 `color: inherit` 与警示正文同为 danger 红、同 13px；③ 两个不换行按钮把正文列压到 178px，URL 段（`http://…routes/` 整段 437px 无断行点、真机 overflow-wrap=normal）横向溢出，字面直接压过链接（Range 行矩形 right=758 vs 链接起点 x=509）。样式自 republish-failed-nodes（2026-11-19）落地后未变，属设计缺陷非回归；随 partial 卡片出现而显形。

用户已从三方向对照稿（`docs/ui/tmp/notice-link-legibility-mockups.html`）裁决采纳 **A1**：链接改 accent 蓝 + 动作恒独立成行 + `overflow-wrap` 收容。

## What Changes

- style.css 单点新增 `.lp-notice .n-acts` 动作行规则（`flex: 0 0 100%`，双动作恒独立成行、缩进与正文首字对齐）；`.n-txt` 增 `overflow-wrap: anywhere` 收容长 URL。
- `.n-acts` 作用域内动作链接改 accent（主 600 + 40% 色下划线；次 500 + accent 75%、去 opacity——避免与淡红底叠加降对比）；正文保持 danger 400 不变。
- 基础 `.lp-notice .n-act` / `.n-act.ghost` 规则保留 `color: inherit` 不动——单动作警示条（集群卡离线警示「连接测试」等）形态与配色零变化。
- 七张双动作卡片页 + `SslCertCard` 的两个动作按钮包进 `<span class="n-acts">`（回退单「查看差异」形态同属该行，形态统一）。
- 设计基线同步：`proposal-c/theme.css` 增补同名规则、`proposal-c/stream-proxies.html` partial 卡警示条改 A1 双动作形态（#82⑤ 设计页是活验收基准）。
- 守卫扩展：mockupParity 源码守卫增断言（.n-acts 行规则、accent 色、包裹层扫描）。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

- `partial-publish-recovery`: 新增「提示条动作链接解剖」需求——双动作链接与正文色相断开、动作恒独立成行、长文案在框内收容；单动作警示条（离线警示等）明确不受影响。

## Impact

- 前端：`frontend/src/style.css`（.lp-notice 家族单点）；`StreamProxyList.vue`、`DnsUdpProxyList.vue`、`PluginMetadataList.vue`、`PluginConfigList.vue`、`DnsQueryList.vue`、`GlobalRuleList.vue`、`SslCertCard.vue`（+ 静态资源页单动作形态核查）；`docs/ui/Live-Artifact-5/proposal-c/theme.css`、`stream-proxies.html`。
- 测试：`mockupParity.source.test.ts`（断言扩展 + 既有断言核对）、`ServerCertRepublish.test.ts` / `SslCertCard.test.ts` 等 .n-act 消费用例回归（后代选择器不受包裹层影响，预期零改动）。
- 无后端、无 API、无 schema 变更。
