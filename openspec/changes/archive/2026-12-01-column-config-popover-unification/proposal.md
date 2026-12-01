# Proposal

## Why

全站 8 个「列配置」弹窗存在两条实现路径 × 三种解剖形态（用户实测发现显示不一致）：

| 维度 | 节点/上游/路由（页面内联 a-popover） | Edge 自启动（页面内联 a-popover） | 用户/审计/节点任务/中继（共享 ColumnConfigPopover） |
|---|---|---|---|
| 宽度 | min-width 400px | **320px** | 400px |
| 提示行形态 | `.pop-hint-line` 图标+文字横排 | **`.as-pop-hint` 灰底虚线框、无图标**（旧手写弹层时代残留） | **纯灰字一行、无图标** |
| 提示文案 | 含「拖动表头整格可调整列序」 | 含列序半句 | **缺列序半句**（8 页全部支持拖序，已逐一核实 useColumnDragColumns，属漏说） |
| 重置列宽按钮 | 提示行下方左对齐 | **页脚右对齐** | 左对齐 |
| 触发按钮 caret | CaretDownOutlined | **StrokeIcon chevronDown**（视觉同、实现异） | CaretDownOutlined |

根因：三条演化线并行——① 三主列表页的内联弹层在 mockup parity 轮次（r6-③）按设计稿做了图标提示行，钉在页面里（守卫只扫这三页）；② 共享 ColumnConfigPopover.vue 是后来为简单表格页建的，做了简化解剖（无图标、短文案），未回头对齐节点管理基线（AGENTS #79）；③ Edge 自启动是更早「手写弹层时代」（灰底虚线框 `.pop-hint`）的产物，壳迁 antd a-popover 时只迁壳、内容保留旧解剖。附带发现：style.css 1548–1635 整块旧手写弹层 CSS（`.pop-anchor`/`.l5-popover`/`.pop-title`/`.pop-note`/`.l5-pop-label`/`.l5-checks`/`.l5-check`/`.pop-sep`/`.pop-hint`/`.pop-foot`）已零消费方 = 死代码。

## What Changes

- **共享组件升级为节点管理基线解剖**（`components/ColumnConfigPopover.vue`，单一实现）：
  1. 提示行升级为 `.pop-hint-line`（StrokeIcon `resizeH` 13px + 全文「拖动表头右缘可调整列宽，拖动表头整格可调整列序」），替代 text-muted 灰字短文案；
  2. 「重置列宽」按钮（`btn btn-primary btn-sm`）紧随提示行左对齐（节点管理基线，#79）；
  3. 触发按钮（`btn btn-secondary btn-sm` + StrokeIcon sliders + 「列配置」+ CaretDownOutlined）收进组件默认插槽，8 页删各自复制的触发按钮；
  4. placement 统一 bottomRight；`actions`/`search` 模型改可选默认值（无行动作按钮集的页面免传 actions）。
- **迁移 4 个内联页面**（NodeList/UpstreamList/RouteList/EdgeAutostart）到共享组件：NodeList 传 `allActions`（操作按钮区），其余传空数组；EdgeAutostart 删除 scoped `.as-pop-hint`。
- **删除死 CSS**：style.css 1548–1635 整块（13 条规则，零消费方）。
- **守卫更新与新增**：mockupParity r6-③（图标提示行）与「触发器带 ▾」改指共享组件；新增 `ColumnConfigPopover.source.test.ts` 单一实现守卫（src 内禁内联「选择显示列」弹层回流）。
- 纯呈现层：不动任何存储键、列语义、行为逻辑；8 页（含页面+面板双形态）一处改全局生效。

## Capabilities

### Modified Capabilities

- `table-toolbar-ux`「独立列表页列配置弹窗统一」**更名为**「全站列配置弹窗单一实现」：范围从三页扩至全站 8 页、单一实现 = 共享组件、提示行升级为图标+全文形态。

## Impact

- `frontend/src/components/ColumnConfigPopover.vue`：解剖升级 + 内建触发器。
- `frontend/src/views/NodeList.vue`、`UpstreamList.vue`、`RouteList.vue`、`EdgeAutostart.vue`：内联弹层 → 共享组件。
- `frontend/src/views/UserList.vue`、`AuditLog.vue`、`NodeTaskCenter.vue`、`RelayGateways.vue`：删 slot 触发按钮。
- `frontend/src/style.css`：删死代码块。
- 测试：`mockupParity.source.test.ts` 更新；新增 `components/__tests__/ColumnConfigPopover.source.test.ts` 与 `.test.ts`；NodeList/RouteList/UpstreamList/EdgeAutostart 相关用例适配。
- 验证：`vue-tsc -b` + 定向 vitest + 真机 Playwright 逐页截图对照。
