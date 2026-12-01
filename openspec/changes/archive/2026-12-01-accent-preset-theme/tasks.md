# Tasks

- [x] 1. theme.css：派生档 5 变量（color-mix 挂 --accent）+ 预设根类块（cyan-deep/cyan-mist 覆盖 3 变量）
- [x] 2. config/appearance.ts（新）：ACCENT_PRESETS 单一事实源（vars + antdHex，cyan/cyan-deep/cyan-mist，hex 经 canvas 取样）
- [x] 3. 替换清扫：style.css + views + components 按映射表替换全部品牌色字面量（10/12→accent-bg、50%→hover、30/28→line、20/22/25→mid、40/45/34/35→strong、8/6→faint、4/5→whisper、裸值→accent）；danger/success 同法；替换后 src（除 theme.css）品牌色字面量清零
- [x] 4. App.vue：themeConfig 改响应式 computed，colorPrimary 来自 ACCENT_PRESETS[accent].antdHex
- [x] 5. 后端：appearance.accent 键（枚举 cyan/cyan-deep/cyan-mist，默认 cyan）+ features.yaml + test_features.py 用例
- [x] 6. mockupParity 守卫：字面量清零扫描（防回流）+ 派生档定义 + 预设映射接线
- [x] 7. 定向 vitest + backend pytest + vue-tsc
- [x] 8. 后端重启 + 真机三预设切换截图（默认 cyan 与现状逐像素等价性抽查）
- [x] 9. `openspec validate --all` 收口
