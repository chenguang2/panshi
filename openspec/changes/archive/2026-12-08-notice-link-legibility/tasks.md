# Tasks

## 1. style.css 单点

- [x] 1.1 `.lp-notice .n-txt` 增 `overflow-wrap: anywhere`（长 URL 框内收容）
- [x] 1.2 新增 `.lp-notice .n-acts` 行规则：`flex: 0 0 100%`、`display: inline-flex`、`gap: 12px`、`padding-left: 23px`（与正文首字对齐）
- [x] 1.3 新增 `.lp-notice .n-acts .n-act`（`color: var(--accent)` + 下划线色 accent 40%，600 保留）与 `.lp-notice .n-acts .n-act.ghost`（500 + accent 75%、`opacity: 1`、`margin-left: 0`）；基础 `.lp-notice .n-act` / `.n-act.ghost` 规则与字面保留不动

## 2. 页面接线

- [x] 2.1 七张双动作卡片页包 `<span class="n-acts">`：StreamProxyList / DnsUdpProxyList / PluginMetadataList / PluginConfigList / DnsQueryList / GlobalRuleList / SslCertCard（v-if 回退单动作分支一并落在包裹层内）
- [x] 2.2 核查 StaticResourceList 单动作「重发失败节点」形态：属部分失败语义则纳入包裹层（同形态），否则记录豁免理由
- [x] 2.3 grep 复核无其他 `.lp-notice` 消费页遗漏（ClusterCard 离线警示确认为豁免，不包裹）

## 3. 设计基线同步

- [x] 3.1 `docs/ui/Live-Artifact-5/proposal-c/theme.css` 增补 `.lp-notice .n-acts` / `.n-acts .n-act` 同名规则（基础 `.n-act` 不动，central.html 单动作页零改动）
- [x] 3.2 `docs/ui/Live-Artifact-5/proposal-c/stream-proxies.html` partial 卡（spg-0102）警示条改 A1 双动作形态

## 4. 守卫与测试

- [x] 4.1 `mockupParity.source.test.ts` 扩展断言：style.css 含 `.lp-notice .n-acts` 行规则与 `.n-acts .n-act` accent 色；扫描七页 `.vue` 模板双动作已包 `n-acts`；核对既有 `.lp-notice .n-act.ghost` 字面断言不回退
- [x] 4.2 受影响组件测试回归：ServerCertRepublish / SslCertCard / 各卡片页既有 .n-act 用例（预期后代选择器零改动，红了再修）

## 5. 验证

- [x] 5.1 `npx vue-tsc -b` EXIT 0
- [x] 5.2 机器卫生（`cat /proc/loadavg`，>3 先清场）→ 定向 vitest（mockupParity + 受影响 view 测试）→ 全量 vitest（#58 基线：空载/满载零失败，波动按协议隔离复跑）
- [x] 5.3 真机验证（Playwright 连 12345，9970 卡）：链接 computed color=accent、正文行矩形与链接矩形零相交、动作独立成行；改前/改后卡片截图对照存档
- [x] 5.4 `openspec validate --all` 0 error 收口
