# sidebar-ia-refresh Specification

## Purpose

侧栏任务导向排序纪律与 IA 审计登记（现代化战役批次⑤ / 末批）。G15 复核结论：折叠/收起已实现、六组已任务导向、边缘网络排序经用户裁决维持现状（edge.env 高频前置）——本能力交付「排序调整先登记后动 navSections」的审计纪律与裁决记录。

## Requirements

### Requirement: 侧栏任务导向排序纪律与审计登记

侧栏 navSections 的组内排序 SHALL 遵循任务导向（高频主任务前置）；排序的频率判断 SHALL 以用户实际使用为准（2026-12-08 用户裁决：edge.env 配置为高频入口，边缘网络组维持其首位——现状序 edge.env 配置 → 四层代理 → DNS代理[UDP] → DNS代理[HTTP] 即为终态，不做调整）。后续任何组内排序调整 SHALL 先在 IA 审计文档（`docs/refactoring/sidebar-ia-audit-<date>.md`）登记再动 navSections（清单先行）。

#### Scenario: 边缘网络排序维持现状

- **WHEN** 查看侧栏边缘网络组
- **THEN** 顺序为 edge.env 配置 / 四层代理 / DNS代理[UDP] / DNS代理[HTTP]（用户裁决的高频前置终态）

#### Scenario: 守卫天然兼容

- **WHEN** sidebarActiveGuard 与 permissionGroups 守卫运行
- **THEN** 全绿（无任何结构变更）

#### Scenario: 审计纪律

- **WHEN** 后续调整任何组内排序
- **THEN** IA 审计文档先行登记变更与理由（含使用频率依据）
