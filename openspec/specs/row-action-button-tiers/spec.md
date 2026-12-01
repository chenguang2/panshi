# row-action-button-tiers Specification

## Purpose
TBD - created by archiving change row-action-ghost-outline. Update Purpose after archive.

## Requirements

### Requirement: 行内动作三档形态

表格行内动作 SHALL 按「写/入口类 = op-pub（accent 描边淡底 + accent 字）→ 工具/次要类 = btn-secondary（白底描边）→ 读/三级类 = ghost 文字钮（muted）」三档递进表达主次；三档形态 SHALL 全站一致，SHALL NOT 逐页自创第四种形态。

表格行内动作容器——实现侧 `.table-container.l5-card .action-cell` / `.table-container.l5-card .node-actions-wrap` / `.topo-card .th-actions`（拓扑卡脚，2026-11-30 已裁决与表格行内同解剖），设计稿侧 `.ops`——内的 ghost 文字钮 SHALL 静态带 `var(--border)` 淡描边（2026-12-01 用户裁决，修订 2026-11-21「⋯ 加框、其余行内无边框」的后半句）：三档层级保留（灰细边弱于 op-pub 的 accent 描边淡底），可发现性提升，SHALL NOT 回退为透明无边框。

非行内容器的 ghost/文字钮 SHALL 保持无边框（语义为轻动作/链接，加框误导）：表单内联增删行（如「+ 添加节点」、标签行「查看内容/删除」）、批量条文本命令（「全选筛选结果/清除选择/批量查询状态」等 `.l5-batchbar` 内按钮）、抽屉/弹窗关闭 ×（antd `type="text"`）、行内文本链接（`.link-btn`/`.link-action`）。

#### Scenario: 中继区域行「测试」可见描边

- **WHEN** 用户查看中继区域管理表格视图任一区域行（静态、未悬停）
- **THEN** 「测试」按钮带 `var(--border)` 细描边（muted 字、透明底不变），不再读作纯文字

#### Scenario: 节点行「启动/停止/状态」可见描边

- **WHEN** 用户查看节点管理表格任一行（静态）
- **THEN** 行内 ghost 动作钮（启动/停止/状态等）均带 `var(--border)` 细描边；hover 仍转 accent 淡底 + accent 描边

#### Scenario: 拓扑卡脚与表格行内同形态

- **WHEN** 用户查看中继区域管理拓扑视图卡片头部动作（静态）
- **THEN** 「测试」ghost 钮与表格行内同形态（`var(--border)` 细描边）

#### Scenario: 批量条与表单内联维持无边框

- **WHEN** 用户查看批量条（`.l5-batchbar`）按钮与表单内联增删行按钮（静态）
- **THEN** 这些轻动作/链接语义按钮仍为无边框形态，SHALL NOT 被行内描边规则误伤

#### Scenario: 设计稿基线同步

- **WHEN** 对照设计稿基线（proposal-c/theme.css）与实现
- **THEN** `.ops .op-btn`（表格行内文字钮）静态描边与实现一致；卡片页卡脚等非 `.ops` 场景的 `.op-btn` 仍无边框
