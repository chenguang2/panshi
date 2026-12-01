# Proposal

## Why

全站按钮是「主（实底）→ 次（白底描边）→ 三级（ghost 文字钮）」三档体系，其中三级 ghost 在**表格行内动作**场景静态无边框、hover 才显形——用户两次在此驻足（2026-11-21 ⋯ 触发器「被读成没有按钮外框」、2026-12-01「有的看起来像文字」），行内动作的可发现性弱是真实痛点。设计稿基线（proposal-c/theme.css `.op-btn` 静态 border: transparent）与 2026-11-21 裁决（「其余行内操作仍为无边框 ghost」）是无框的成因，现按用户裁决修订该半句：**表格行内的 ghost 升级为静态淡描边**，其余无框场景（表单内联增删行、批量条文本命令、关闭 ×、link-btn）语义本轻、维持不动。

## What Changes

- **实现侧（style.css 共享层单点）**：表格行内动作容器内的 ghost 文字钮静态 `border-color: var(--border)`——三个选择器合并一条规则：`.table-container.l5-card .action-cell .btn-ghost`（中继「测试」、节点任务「详情」等）、`.table-container.l5-card .node-actions-wrap .btn-ghost`（节点「启动/停止/状态」）、`.topo-card .th-actions .btn-ghost`（拓扑卡脚「测试」，2026-11-30 已裁决与表格行内同解剖）。
- **设计稿同步（proposal-c/theme.css）**：`.ops .op-btn` 静态描边（**限定 `.ops` 行内容器**——`.op-btn` 在卡片页卡脚/更多菜单等非行内场景大量复用，不能一刀切）；修订 2324 行裁决注释。
- **AGENTS.md**：关键约定 #81-③ 追加 2026-12-01 修订记录。
- **守卫**：mockupParity 新增双侧断言（style.css 规则存在 + theme.css `.ops .op-btn` 描边），防回潮。
- **不动**：三档层级保留（ghost 灰细边弱于 op-pub accent 描边淡底）；表单内联/批量条/关闭 ×/link-btn 维持无边框。

## Capabilities

### Added Capabilities

- `row-action-button-tiers`——行内动作三档形态体系（op-pub / secondary / ghost 淡描边）+ 容器范围边界，首次成文钉防漂移。

## Impact

- `frontend/src/style.css`：新增一条 3 选择器规则（行内 ghost 静态描边）。
- `docs/ui/Live-Artifact-5/proposal-c/theme.css`：`.ops .op-btn` 规则 + 注释修订。
- `AGENTS.md`：#81-③ 追加裁决修订。
- `frontend/src/views/__tests__/mockupParity.source.test.ts`：新增守卫断言。
- 验证：定向 vitest + 真机 Playwright 截图（节点行内/中继行内/拓扑卡脚描边生效；批量条仍无边框对照）。
