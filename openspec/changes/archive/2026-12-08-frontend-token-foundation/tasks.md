# Tasks: frontend-token-foundation

## 1. TDD 守卫先行（RED）

- [x] 1.1 新增 `frontend/src/styles/__tests__/themeFoundation.source.test.ts`：断言 theme.css 含 `[data-theme='dark']` 五核心变量（--bg/--surface/--fg/--border/--accent）、--fs-* 五档、--dur-* 三档 + --ease、--z-* 四档、--font-body/display 含 PingFang SC + Microsoft YaHei + Noto Sans CJK SC；验证 RED（当前全缺）

## 2. theme.css token 层（GREEN）

- [x] 2.1 字体栈补中文回退（--font-body / --font-display）
- [x] 2.2 新增排版音阶 token（--fs-label 11 / --fs-body 12.5 / --fs-table 13 / --fs-title 15 / --fs-head 17）
- [x] 2.3 新增 z-index 四档 token（--z-modal 1000 / --z-antd-float 2000 / --z-antd-popup 2100 / --z-toast 3000）
- [x] 2.4 新增动效 token（--dur-fast 150ms / --dur-base 200ms / --dur-slow 300ms / --ease）
- [x] 2.5 新增 `[data-theme='dark']` 全值集（提案 §2.1 值表；派生档零新增，靠 color-mix 自动跟随）；验证 1.1 转 GREEN

## 3. style.css 归并与 var 化

- [x] 3.1 字号映射归并（9/10/10.5/11/11.5→11；12→12.5；14/15→15；16→17；13/12.5/22/36 保持；grep 复核无音阶外残留）
- [x] 3.2 z-index 阶梯块改挂 var(--z-*)（数值不变）
- [x] 3.3 transition 时长归并 --dur-*（就近归并：0.12/0.15→fast、0.2→base）+ 新增 prefers-reduced-motion 兜底块
- [x] 3.4 新增 `.tnum` 数字工具类（mono + tabular-nums；本批不接线列）

## 4. App.vue 桥接

- [x] 4.1 themeConfig 读取 `data-theme` 属性：dark → darkAlgorithm + token 映射；默认路径输出与现状逐字段一致（零行为变化）

## 5. 基线与守卫同步

- [x] 5.1 proposal-c/theme.css 同步音阶值（共享段单文件）
- [x] 5.2 mockupParity.source.test.ts：`.c-idx`/`.op-pub` 两断言 12→12.5（其余断言核对不受影响）
- [x] 5.3 toastOverlayZIndex.source.test.ts：z-index 提取改「字面量或 var(--z-*)」双形态解析（LADDER 语义不变）+ 反向验证（破坏 --z-toast 值确认转红后复原）

## 6. 验证与收口

- [x] 6.1 `npx vue-tsc -b` EXIT 0
- [x] 6.2 全量 vitest 零失败（空载跑，`cat /proc/loadavg` 预检，AGENTS #58）
- [x] 6.3 真机四页截图对照（列表页/卡片页/仪表盘/登录，localhost:12345 常驻实例，#386；字号微移逐例确认）
- [x] 6.4 `openspec validate --all` 0 error 收口
