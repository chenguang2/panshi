# Design: frontend-page-skeleton-modernization

## D1 G12 残余差异审计（改判）

- **证据归档**：三页真机截图（设计页 shots-batch4/）+ 复核结论写入审计文档 `docs/refactoring/g12-residual-audit-<date>.md`。
- **审计对象**（深层组件，页面级已对齐）：`DbMigrationDetailDrawer`（迁移进度抽屉）、EdgeAutostart 操作日志抽屉、安装指南 `<details>` 块（批次②已 token 化的回归确认）、DatabaseManagement SQL 区块（门控后补）。
- **方法**：mockup-parity 五步法（#82）——同数据注入 → 逐元素量测 → 清单先行 → 批准后改。**本批只交清单**，修复按你批复另批执行（D-1）。

## D2 Login 重建（表现层）

- **布局**：居中卡片 380px；背景 = 纯净深底（亮色 24% oklch、暗色 13%）+ 顶部 accent 微光（radial 渐变 12% 透明度）；卡片 border 1px（弱化阴影）。
- **品牌**：44px 圆角 logo 占位（「磐」字，正式 logo 就位后替换）+ 名称 17px/700 + 副题 11px muted。
- **输入**：40px 高、radius-md、label 12px/500 上置；聚焦 = accent 边框 + 3px accent-bg 光晕（与全局焦点环同语义）。
- **删除项**：Bearer ●●●●● 装饰行、下划线忘记密码（改 accent 弱链接「忘记密码？」）。
- **按钮**：40px 全宽 accent solid 13.5px/600。
- **契约不动**（D-2）：`#username`/`#password` id（AGENTS #1）、记住我、强制改密弹窗（ForceChangePasswordDialog）、认证流。antd 依赖移除与否：登录页现用 a-input —— 重建改为原生 input + 自绘样式（表现层自由度），**功能行为等价**。
- **守卫**：新增 Login 表现层断言（无 Bearer 装饰 / 焦点环 class / id 契约存在）纳入既有 Login.test.ts。

## D3 Metrics 两页实装 + 基线回填

- **按已批示例**（modernization-metrics-preview.html）实装：headline 大数（mono + tabular-nums + 收字距）→ 折线 → 密表格动线；表格数字列右对齐（.tnum）。
- **口径红线**：#64——头部大数 = 窗口聚合（window_ratio/window_avg_ms），折线 = 逐桶趋势；MetricChartCard 的 headValue prop 机制不动。
- **基线回填**（D-3）：proposal-c 新增 `metrics-dashboard.html` / `metrics.html`（从已批示例定稿化），mockupParity 新增两页断言组。
- **回归面**：#64 既有测试 + metrics 相关单测全绿。

## D4 风险与回退

- Login：认证流零改动 → 回归面收敛在表现层；最坏回退 = git revert 单文件。
- Metrics：实装改动集中在两页模板 + 卡片头部样式；#64 测试兜底。
- G12 审计：纯文档产出，零代码风险。
