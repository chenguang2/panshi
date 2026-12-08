# Tasks: sidebar-ia-refresh

## 1. IA 审计文档（D2/D3）

- [x] 1.1 `docs/refactoring/sidebar-ia-audit-2026-12-08.md`：真机 IA 树 + G15 证据修正 + 逐组评估表 + 排序变更记录

## 2. 边缘网络排序（V-1 用户裁决：维持现状，零结构变更）

- [-] 2.1 ~~AppSidebar navSections 边缘网络组内排序调整~~ 决定不做：用户裁决 edge.env 为高频入口应置前，现状序已满足（原「排序倒置」判断基于错误频率假设）
- [-] 2.2 ~~真机核对排序变更~~ 决定不做：无变更；三守卫天然兼容（无任何结构改动）

## 3. 验证与收口

- [x] 3.1 `npx vue-tsc -b` EXIT 0 + 全量 vitest 零失败
- [x] 3.2 真机截图（重排后侧栏）+ `openspec validate --all` 收口 + tasks 勾选
