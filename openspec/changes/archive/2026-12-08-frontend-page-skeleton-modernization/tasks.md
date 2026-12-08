# Tasks: frontend-page-skeleton-modernization

## 1. G12 残余差异审计（D1，纯文档）

- [x] 1.1 三页复核证据 + 审计方法说明落 `docs/refactoring/g12-residual-audit-2026-12-08.md`
- [x] 1.2 深层组件逐元素量测（迁移进度抽屉 / 操作日志抽屉 / 安装指南块）→ 差异清单（编号，批准后另批修）

## 2. Login 重建（D2）

- [x] 2.1 TDD RED：Login.test.ts 表现层断言（无 Bearer 装饰 / 焦点光晕 / id 契约）
- [x] 2.2 Login.vue 表现层重写（背景/卡片/输入/按钮/品牌占位；认证流与 ForceChangePasswordDialog 零改动）
- [x] 2.3 GREEN + 登录流真机回归（含记住我）

## 3. Metrics 两页实装（D3）

- [x] 3.1 MetricsDashboard 实装（headline 动线 + 音阶排版 + .tnum 数字列）
- [x] 3.2 Metrics 页实装（同上，口径 #64 不动）
- [x] 3.3 proposal-c 基线回填（metrics-dashboard.html / metrics.html）+ mockupParity 两页断言

## 4. 验证与收口

- [x] 4.1 `npx vue-tsc -b` EXIT 0
- [x] 4.2 全量 vitest 零失败（负载预检 #58）
- [x] 4.3 真机验收：登录流全链（含记住我/强制改密路径）+ Metrics 两页亮暗截图 + G12 三页复核截图归档
- [x] 4.4 `openspec validate --all` 0 error 收口 + tasks 勾选
