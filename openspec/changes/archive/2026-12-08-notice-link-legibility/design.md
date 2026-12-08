# Design

## Context

实测（2026-12-08，四层代理 9970 卡 computed style + Range 行矩形）：链接 `.lp-notice .n-act` 600 / ghost 500 + opacity 0.75 + `color: inherit`（= danger 红，与 `.n-txt` 同色同 13px）；卡片标题 `.lp-name` 600、`.lp-hero` 700——字重档完全重叠。两个 `flex-shrink: 0; white-space: nowrap` 按钮把 `.n-txt` 列压到 178px；URL 段 437px 无断行点在 `overflow-wrap: normal` 下整行溢出（right=758，压过链接 x=509）。样式自 2026-11-19 未变，属设计缺陷。三方向对照稿（accent 蓝 / danger 明度分层 / 胶囊钮）已由用户裁决采纳 A1。

既有结构事实：`.n-act` 规则挂在 `.lp-notice` 后代选择器上；`ClusterCard` 离线警示（`.lp-notice.warn`）复用同一 `.n-act` 基础规则（单动作、inherit 语境色）；`mockupParity.source.test.ts` 断言 style.css 含字面 `.lp-notice .n-act.ghost`。

## Goals / Non-Goals

**Goals:**
- 链接与正文色相断开、动作恒独立成行、长文案框内收容——三病征一并消除
- style.css 单点实现，8 个消费文件零样式复制
- 单动作警示条（离线警示等）零波及
- 设计基线（proposal-c）同步，守卫断言跟上

**Non-Goals:**
- 不动 `.lp-notice` 几何（padding/margin/gap 维持 `.alert` 胜出级联的现状）
- 不动字重体系（卡片标题 600/700 保留）；不引入第五档浮层或新 token
- 不改后端、不改 PublishDiffButton / 发布状态胶囊

## Decisions

- **D1 断开手段 = accent 色相**：三方向对照后用户裁决 A1。理由：色相差是唯一不依赖字体渲染字重的确定性区分；accent 是平台链接既有语言。备选 A2（danger 明度分层）依赖明度+字重差、弱于色相；C（胶囊钮）偏离设计稿文字链接形态、需同步改基线且警示条内视觉权重偏重。
- **D2 动作恒独立成行（无条件分支）**：新增 `<span class="n-acts">` 包裹层 + `flex: 0 0 100%`。依据：双动作内联在 426px 卡宽数学上必折行（195+142 > ~191），「短文案内联 / 长文案下沉」的条件分支是永远走不到内联态的死复杂度。动作行左对齐缩进 23px（图标 13 + gap 10），与正文首字对齐。回退单「查看差异」同属该行（形态统一）。
- **D3 收容 = `.n-txt` 加 `overflow-wrap: anywhere`**：只作用于提示条正文；不动全局 word-break。
- **D4 作用域键在包裹层，基础规则不动**：新增选择器 `.lp-notice .n-acts .n-act`（accent 600 + 40% 色下划线）与 `.lp-notice .n-acts .n-act.ghost`（500 + accent 75%、去 opacity、去 margin-left）；基础 `.lp-notice .n-act` / `.n-act.ghost` 原样保留——`ClusterCard` 离线警示不受影响，且 mockupParity 的字面断言 `.lp-notice .n-act.ghost` 仍成立。
- **D5 ghost 明度用 color-mix 表达**：`color-mix(in oklch, var(--accent), transparent 25%)` 取代 opacity——同档弱化但不与淡底叠加降对比（对照稿 A1 实测形态）。
- **D6 设计基线同步**：proposal-c `theme.css` 增补 `.lp-notice .n-acts` 同名规则；`stream-proxies.html` partial 卡（spg-0102）警示条改 A1 双动作形态。central.html 等单动作设计页零改动（与 D4 对称）。

## Risks / Trade-offs

- 短文案时警示条比现状高一行（动作独占一行）——对照稿已呈现并获接受。
- 包裹层 span 可能影响按 `.n-act` 定位的组件测试——均为后代选择器（`find('.n-act...')`），预期零改动；实施时回归 `ServerCertRepublish` / `SslCertCard` 用例确认。
- `.n-acts` 内 ghost 的 `margin-left: 10px` 基础规则仍在——行内 gap 由 `.n-acts { gap }` 承担，需在 ghost 作用域规则显式归零，否则双倍间距。

## Open Questions

（无——三裁决点均已在对照稿阶段闭合：断开手段=A1、恒独立成行=采纳、动作行对齐=链接左对齐缩进。）
