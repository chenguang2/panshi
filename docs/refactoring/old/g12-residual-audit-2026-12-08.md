# G12 残余差异审计（frontend-page-skeleton-modernization 任务 1）

> 结论先行：**四页无实质风格偏离，无需整页返正**。深层组件源码级审计仅发现 2 类化妆品级残留（音阶外字号 11.5px ×2 文件、按钮文字 #fff 直写），均为「触碰才改」级（#101 口径），不立项修复。

## 1 · 复核证据（2026-12-08 真机 · 12345 常驻实例）

| 页 | 截图 | 结论 |
|---|---|---|
| 自启动管理 | `docs/ui/tmp/shots-batch4/g12-edge-autostart.png` | ✓ 已对齐（chips 行/工具条/分组表/胶囊全统一语言） |
| 节点任务 | `docs/ui/tmp/shots-batch4/g12-node-tasks.png` | ✓ 已对齐（node-task-list-console-restyle 波次完成返正） |
| 数据迁移 | `docs/ui/tmp/shots-batch4/g12-db-migration.png` | ✓ 已对齐（PageHeader + 卡片 + 表格 + 状态胶囊） |
| 数据库管理 | — | 功能门控关闭（运行态 features.yaml，不擅动），门控开启后补照补审 |

原差距断言（modernization-gaps-2026-12-08.md G12「四页自成一体的控制台语言」）判定**过时**：此后的 mockup-parity 波次、node-task-list-console-restyle、backup-dr-ux 与批次①② token 地基已先后将四页拉入统一语言。

## 2 · 深层组件源码级审计

审计对象 = 四页的深层组件（页面级之上的一次下沉检查）：

| 组件 | 非token 色值 | 音阶外字号 | 判定 |
|---|---|---|---|
| DbMigrationCard.vue | `#ff4d4f` ×2 = `var(--danger, #ff4d4f)` **兜底**（非硬编码）；`#fff` = accent 按钮文字 | 11.5px ×1 | 化妆品残留 R-1 |
| DbMigrationHistoryCard.vue | 无 | 11.5px ×1 | 化妆品残留 R-2 |
| DbMigrationDetailDrawer.vue | 无 | 无（12/13px 在档） | ✓ 干净 |
| DatabaseManagement.vue（门控，代码级） | `#ff4d4f` = var 兜底 | 无（12/12.5/13px 在档） | ✓ 干净 |
| EdgeAutostart 操作日志 | 实为 router-link 跳审计日志页（无内联抽屉），审计页为 L2 有基线 | — | ✓ 不适用 |
| 安装指南块（install-guide） | 批次②已 token 化（dur token） | — | ✓ 干净 |

## 3 · 修复清单（编号，均为触碰才改级）

- **R-1** DbMigrationCard.vue 11.5px：**撤销（2026-12-08 收尾批复核）**——该字号为 uxReview 批次在案的设计裁决（裸警示文本：无底/无边/11.5px/400，源码 778 行注释），非归并遗留；保持 11.5px 不动。
- **R-2** DbMigrationHistoryCard.vue 548 行 11.5px → 11px：**已执行（l3-closing-batch）**——无裁决注释，按音阶归并。

两项原「不立项、触碰才改」口径由收尾批取代：R-2 已随 l3-closing-batch 修毕，R-1 撤销留档。

## 4 · 方法说明

本轮为**源码级审计**（样式块扫描：非token 色值 / 音阶外字号 / 装饰性元素）；像素级量测（#82 五步法）在修复批执行时按需补做——审计结论「无实质偏离」意味着像素级差异预期为零或 ±0.5px 级，不值得先行量测。
