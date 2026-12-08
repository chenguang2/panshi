# Design: frontend-token-foundation

## Context

方向 B 第一批。输入：提案 §2（配色/音阶/token 精确值已批准）、差距 G1/G2/G3/G6/G10。
现状事实（实测）：theme.css 单亮色主题 + accent 3 输入派生机制；App.vue 只有 accent 预设桥（无 dark）；style.css 字号 15 离散值、z-index 字面量、transition 时长散值（0.12/0.15/0.2s）；字体栈无中文回退。
守卫现状：mockupParity 钉 4 处具体字号（其中 `.c-idx`/`.op-pub` 12px 将随映射变 12.5px）+ `not.toContain('16px !important')`（不受影响）；toastOverlayZIndex 用正则 `z-index:\s*(\d+)\s*!important` 提取字面量并钉 LADDER {1000,2000,2100,3000}——var() 化会击穿正则。

## Goals / Non-Goals

- Goals：token 层一次到位（音阶/暗色集/z/动效/字体回退）；style.css 值归并；守卫与基线同步；零页面结构改动。
- Non-Goals：暗色 UI 开关与全页暗色验收（下期，D-1）；视图 scoped 字号批量替换（触碰才改）；卡片页/表格解剖改动（G11 维持）；任何后端改动。

## Decisions

### D1. 亮色现值不动，暗色为纯新增 `[data-theme='dark']` 值集
亮色是 31 页 parity 验收资产，推翻为负收益。暗色值集按提案 §2.1（bg 16%/surface 21%/fg 88%/muted 62%/border 30%/accent 68% 提亮、语义色 +10 明度点）。派生档（accent-line/mid/strong/faint/whisper、danger-line/success-bg 等）全部是 color-mix 挂变量，暗色自动跟随，**不新增派生规则**。

### D2. 音阶映射与守卫同步面
映射（提案 §2.4 批准版）：9/10/10.5/11/11.5→11；12/12.5→12.5；13→13；14/15→15；16→17；22/36 保留为页型特例。
受影响断言：mockupParity `.c-idx`（12→12.5）、`.op-pub`（12→12.5）两处改值；`.ant-dropdown-menu-item`/`.menu-item-stack span` 13px 保持不变；`not.toContain('16px !important')` 不受影响。
基线同步（D-3 授权）：proposal-c/theme.css 共享段同步音阶值（单文件，31 页自动继承）；受 12→12.5 影响的设计页若有同值内联，同批核对。

### D3. z-index var 化 + toastOverlayZIndex 守卫同步
style.css 阶梯块改为 `z-index: var(--z-toast) !important` 等；守卫的提取正则改为接受「字面量数字或 `var(--z-<name>)`」两种形态（var 名 → LADDER 值映射断言语义不变）；.vue 内联字面量的白名单扫描机制不动（内联不改）。
**反向验证**：守卫改完后人为破坏一处阶梯值（如把 --z-toast 改 2500）确认转红，再复原。

### D4. App.vue 桥接（最小面）
`themeConfig` computed 读取 `document.documentElement.dataset.theme`：`'dark'` 时返回 `{ algorithm: theme.darkAlgorithm, token: { …暗色 token 映射 } }`，否则维持现形。无 UI 开关、无 localStorage 持久化（D-1：本期机制就绪）。桥接对现有测试零影响（默认路径输出与现状一致）。

### D5. 动效归并 + reduced-motion
style.css 现有 transition 时长字面量归并为 var(--dur-*)（快速态/悬停类→fast，弹层/抽屉→base，遮罩/大面板→slow；逐条按现值就近归并，0.12s→fast、0.15s→fast、0.2s→base）。新增全局 `@media (prefers-reduced-motion: reduce)` 块：`* { transition-duration: 0.01ms !important; animation-duration: 0.01ms !important }`。

### D6. `.tnum` 工具类（G6 规格半边）
style.css 新增 `.tnum { font-family: var(--font-mono); font-variant-numeric: tabular-nums; }`；本批不接线任何列（逐列接线随触碰批次）；table-anatomy delta 已钉规格。

## Risks / Trade-offs

- **12→12.5 的 40 处微移**（行高/折行/胶囊宽 ±0.5px 级）：验收 = 真机四页（列表/卡片/仪表盘/登录）截图对照 + 全量 vitest。风险可接受（值差 4%，中文可读性净收益）。
- **11.5→11 的 15 处缩小**：说明行/标签字变小——部分是从 10.5/9px 上调的净收益；个别紧凑徽标若溢出，逐例处理（触碰才改口径的例外，当批修）。
- 暗色集本期无消费方（示例页/下期页面才用）：属 D-1 明确裁决的「就绪层」，接受。

## Migration Plan

1. TDD：新增 `themeFoundation.source.test.ts`（token 存在性：dark 五核心变量/fs 五档/dur 三档/z 四档/字体回退三族）先红；
2. theme.css 落 token → 测试绿；
3. style.css 映射归并 + var 化（含守卫同步两文件）→ mockupParity/toastOverlayZIndex 绿；
4. App.vue 桥接 → 全量回归；
5. proposal-c theme.css 同步 + validate 收口；
6. 真机四页截图验收。

## Open Questions

无——全部裁决点已在阶段 0–4 关闭（D-1/D-2/D-3/G11 + 提案 §2 照单）。
