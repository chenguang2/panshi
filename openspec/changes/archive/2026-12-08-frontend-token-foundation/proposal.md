# Change: frontend-token-foundation（现代化批次① · token 地基层）

## Why

调研与差距分析（`docs/refactoring/modernization-research-2026-12-08.md` / `modernization-gaps-2026-12-08.md`）确认四项 token 层缺陷：
字号 15 个离散值无音阶（半像素值流行）、字体栈无中文显式回退（跨平台字形不可控）、无暗色主题 token 集（theme-system 主 spec 的 dark 需求为漂移遗留——产品从未实现）、z-index/动效时长硬编码散在 style.css。
方向 B（中度现代化）已批准，本变更是五批次的第一批：只动 token 层与 style.css 值归并，不触碰页面结构、业务语义与组件 API（对标 Grafana「视觉刷新 ≠ 重设计」一期零交互变更纪律）。

## What Changes

- **theme.css**：字体栈补中文回退（PingFang SC / Microsoft YaHei / Noto CJK）；新增排版音阶 token（--fs-label/body/table/title/head 五档）；新增 z-index 四档 token（--z-antd-float/antd-popup/modal/toast）；新增动效分级 token（--dur-fast/base/slow + --ease）；新增 `[data-theme='dark']` 全值集（亮色主题现值一律不动）。
- **style.css**：字号按音阶映射归并（15 值→5 档：9/10→11、10.5/11/11.5→11、12/12.5→12.5、13→13、14/15→15、16→17）；z-index 规则改挂 --z-* 变量（语义值不变）；transition 时长归并 --dur-* + `prefers-reduced-motion` 兜底；新增 `.tnum` 数字工具类（mono + tabular-nums）。
- **App.vue**：antd 主题桥接读取 `data-theme` 属性——dark 时切 `theme.darkAlgorithm`（无 UI 开关，D-1 裁决：本期 token 层就绪，全页验证与可见切换下期）。
- **proposal-c 基线同步**（D-3 授权）：theme.css 共享段同步音阶值。
- **守卫同步**：mockupParity 两处字号断言随映射改值（.c-idx / .op-pub 12→12.5）；toastOverlayZIndex 的 z-index 数值提取改为「字面量或 var(--z-*)」解析（阶梯语义不变）。
- **spec**：theme-system 主 spec 修正漂移的 dark 需求为 token 层现实 + 新增音阶/动效/z 三项 token 需求；table-anatomy 新增数字列排版三件套需求。

## Impact

- Specs：`theme-system`（MODIFIED Dark mode toggle + ADDED 三需求）、`table-anatomy`（ADDED 一需求）
- 代码：`frontend/src/styles/theme.css`、`frontend/src/style.css`、`frontend/src/App.vue`（桥接约 10 行）；**不动任何视图/组件文件**
- 测试：`mockupParity.source.test.ts`（2 断言改值）、`toastOverlayZIndex.source.test.ts`（var 解析）、新增 `themeFoundation.source.test.ts`（token 存在性守卫）
- 风险面：12px→12.5px 影响 40 处规则（行高/折行微移）——验收含真机四页截图对照
