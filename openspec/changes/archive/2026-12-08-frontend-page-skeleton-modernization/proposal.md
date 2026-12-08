# Proposal: frontend-page-skeleton-modernization（批次④）

## Why

现代化差距分析（docs/refactoring/modernization-gaps-2026-12-08.md）★ 与 ★★ 梯队的页面骨架两项，**实施前复核（2026-12-08 真机）**：

- **G12 前提大半过时**：差距分析断言四页「自成一体的控制台语言」——真机复核自启动管理 / 节点任务 / 数据迁移三页已在此后的 parity 波次（node-task-list-console-restyle、backup-dr-ux、批次①② token 地基）中对齐统一语言（截图证据见设计页第一节）；数据库管理页被功能门控关闭（运行态配置不擅动）无法截图。整页返正需求已消失。
- **G14 成立**：Login 为 2024 年代观感（径向光晕黑底、antd 输入、Bearer 装饰点）；Metrics 两页无基线但已有获批的方向示例（阶段 4 modernization-metrics-preview.html）。

## What Changes（收窄后）

1. **G12 改判为残余差异审计**：三页对齐证据归档（设计页第一节截图）；对深层组件（迁移进度抽屉 / 操作日志抽屉 / 安装指南块）按 mockup-parity 五步法做逐元素量测，产出审计清单（`docs/refactoring/`），差异修复合入后批；DatabaseManagement 在功能门控开启后补照补审。
2. **Login 重建**（G14）：Login.vue 表现层重写——纯净深底 + accent 微光背景、统一 token 卡片、40px 输入 + accent 焦点环、删除 Bearer 装饰行、品牌 logo 化占位；**AGENTS #1 契约不动**（#username/#password id 保留）、认证逻辑零改动。
3. **Metrics 两页实装 + 基线回填**（G14）：按已批示例（Stripe 动线 headline→chart→table）实装 MetricsDashboard / Metrics，回填 proposal-c 两份基线页；#64 头部口径约束（窗口聚合）不动。
4. **其余 L3 四处**（NodeTaskDetail / NotFound / Tools / ClickHouseConfig）：不进本批（触碰才改），登记为后续小批候选。

## 决策记录

- D-1（本变更）：G12 由「四页返正」改判「残余差异审计」——复核证据（真机截图）优先于差距分析的旧断言；审计先行、修复另批（避免无清单的大改）。
- D-2（本变更）：Login 重建仅动表现层——认证流 / 密码强度守卫 / 强制改密弹窗（default-password-guard-switch）零改动。
- D-3（本变更）：Metrics 基线回填随实装同批（#91 一页一份；mockupParity 新增两页断言）。
- D-4（本变更）：批次④不触碰 NodeTaskDetail / NotFound / Tools / ClickHouseConfig（L3 触碰才改）。

## Capabilities

### 修改

- `page-skeleton-modernization`（新能力）：Login 表现层契约、Metrics 两页基线、G12 审计纪律。

## Impact

- Login.vue 表现层 + style.css 登录段；MetricsDashboard.vue / Metrics.vue + MetricChartCard 微调；proposal-c 新增两基线页 + mockupParity 断言；无后端、无 API 变更。
- 风险：Login 是唯一无壳页（回归面 = 登录流 + 强制改密弹窗 + 记住我）；Metrics 实装需对齐 #64 口径与既有 MetricChartCard。
