# table-toolbar-ux

## Purpose

优化集群管理 Tab 的工具栏布局和列配置持久化。

## Requirements

### Requirement: Search bar in toolbar

The search bar for routes, nodes, and upstreams SHALL be placed in the toolbar row, right-aligned.

#### Scenario: Search in toolbar
- **WHEN** viewing routes/nodes/upstreams tab
- **THEN** the search input SHALL be inside the `.node-actions` toolbar, in a `.toolbar-right` container

### Requirement: Column config persistence

The column selection, search visibility, and action button selection SHALL be saved to localStorage and restored on page load.

#### Scenario: Config persists
- **WHEN** a user changes column settings
- **THEN** after page refresh, the same settings SHALL be restored

### Requirement: Remove PluginMetadata search

The PluginMetadata component SHALL NOT have a search bar.

#### Scenario: No search in plugin metadata
- **WHEN** viewing the plugin metadata tab
- **THEN** there SHALL be no search input visible

### Requirement: 全站列配置弹窗单一实现

全站 8 个表格页（节点管理页面+统一管理面板双形态、上游管理、路由管理、Edge 自启动、用户管理、操作审计、节点任务中心、中继区域管理）的「列配置」弹窗 SHALL 为共享组件 `components/ColumnConfigPopover.vue` 的单一实现；页面 SHALL NOT 内联第二份弹层实现（antd a-popover 手写内容或自绘 popover 壳）。

弹窗基线解剖（节点管理形态，AGENTS #79）SHALL 为：标题「选择显示列」→「显示字段」勾选组（本页表格列）→（配置了行动作按钮集的页面）「操作按钮」勾选组 →「搜索」区的「显示搜索框」开关 → `.pop-hint-line` 图标提示行（`StrokeIcon` `resizeH` 13px + 文案「拖动表头右缘可调整列宽，拖动表头整格可调整列序」，横向 flex 排列、间距 7px、`var(--muted)`）→「重置列宽」按钮（`btn btn-primary btn-sm`，紧随提示行左对齐）。弹层 SHALL min-width 400px、placement bottomRight。8 页表格均支持拖宽与拖序（useColumnDragColumns），提示文案 SHALL 含列序半句、SHALL NOT 缺说。

「列配置」触发按钮（`btn btn-secondary btn-sm` + StrokeIcon `sliders` + 「列配置」+ CaretDownOutlined ▾）SHALL 由组件内建默认插槽承载；各页 SHALL NOT 复制触发按钮标记（EdgeAutostart 的 StrokeIcon `chevronDown` 变体退役）。

工具条 SHALL NOT 另设独立的「重置列宽」按钮（重置入口唯一存在于弹窗内）。

「列配置」触发按钮、刷新按钮与「分组 | 平铺」切换器、计数 SHALL 组成工具条右端统一簇，顺序与位置按本规格「独立列表页工具条右端统一」需求执行；SHALL NOT 再要求「列配置」靠左排布（2026-11-16 `list-pages-console-restyle` 评审裁决反转原「靠左」规则）。

列配置 SHALL 持久化到按页分立的 localStorage 键（`node_standalone` / `upstream_standalone` / `route_standalone` 等），刷新后保持，且与统一管理页各 Tab 的列配置互不影响。

序号列（`#`）SHALL NOT 出现在弹窗勾选项中，且 SHALL 恒展示——即使用户改动其它字段的显隐（antd CheckboxGroup 会剔除不在选项列表中的已选值）。

#### Scenario: 上游管理页打开列配置

- **WHEN** 用户在上游管理页点击工具条「列配置」
- **THEN** 弹窗显示「选择显示列」标题、「显示字段」勾选组（含名称/负载均衡/目标节点/协议/发布状态/操作，不含 `#`，不含「集群」——集群列已由分组呈现替代）、「显示搜索框」开关、图标拖宽提示行（含列序半句）与左对齐「重置列宽」按钮

#### Scenario: 路由管理页取消字段勾选

- **WHEN** 用户在路由管理页的列配置中取消勾选「方法」
- **THEN** 「方法」列从表格中消失（「请求匹配」合并列不再渲染方法 chips，仅呈现 URI 部分）、「#」列仍在
- **AND** 刷新页面后「方法」列仍隐藏

#### Scenario: 搜索框显隐开关

- **WHEN** 用户取消勾选「显示搜索框」
- **THEN** 该页工具条中的搜索输入框隐藏；重新勾选后恢复显示

#### Scenario: 弹窗内重置列宽

- **WHEN** 用户拖宽某列后在列配置弹窗内点击「重置列宽」
- **THEN** 全部列恢复默认宽度档，持久化的宽度记录清空，弹窗自动关闭

#### Scenario: 列配置按钮靠左

<!-- 2026-11-16 list-pages-console-restyle 裁决反转：原「紧邻筛选控件靠左排布」改为右端统一簇；场景标题为稳定标识符故保留原名，正文按新行为改写 -->

- **WHEN** 用户在任一独立列表中查看工具条
- **THEN** 「列配置」按钮位于工具条右端统一簇内（顺序见「独立列表页工具条右端统一」），不再紧邻筛选控件

#### Scenario: 三页配置互不影响

- **WHEN** 用户在路由管理页隐藏「方法」列
- **THEN** 节点管理页与统一管理页三张 Tab 的列集合保持不变

#### Scenario: 单一实现守卫

- **WHEN** 扫描 `frontend/src` 全部 `.vue` 文件
- **THEN** 「选择显示列」标题只存在于 `ColumnConfigPopover.vue` 一处，无页面内联弹层实现（源码守卫钉死）

#### Scenario: Edge 自启动页弹窗归一

- **WHEN** 用户在 Edge 自启动页打开「列配置」
- **THEN** 弹窗与节点管理页同解剖（图标提示行、400px、左对齐重置列宽）；旧 320px 宽度、灰底虚线框提示、页脚右对齐按钮形态退役

#### Scenario: 共享组件消费方文案补全

- **WHEN** 用户在用户管理/操作审计/节点任务中心/中继区域管理打开「列配置」
- **THEN** 提示行为图标 + 全文（含「拖动表头整格可调整列序」半句），与三张独立列表页完全一致

### Requirement: 独立列表页工具条右端统一

三个独立列表页的工具条右端 SHALL 采用统一簇顺序：`…筛选控件 → 计数 → 刷新 → 「列配置」 → 「分组 | 平铺」切换器（最右）`。上游管理页与路由管理页 SHALL 新增工具条「刷新」按钮，语义与节点页一致——重新加载当前数据集的列表（复用各页既有加载函数），SHALL NOT 附加其他动作（不触发状态检测、不重置筛选与排序键）。路由管理页此前规格已承诺「计数与刷新按钮右置同组」，本需求为该承诺的落地。

路由管理页的计数文案（「共 N 条路由」）SHALL 位于方法 chips 附属行的右端（V2 双行结构，工具条右端簇不含计数）；节点页与上游页计数位于工具条右端簇首位。

#### Scenario: 上游管理页刷新

- **WHEN** 用户在上游管理页点击「刷新」
- **THEN** 列表重新加载（当前筛选与数据集范围不变），发布状态等展示反映最新数据
- **THEN** 筛选条件、排序键、视图模式（分组/平铺）均不变

#### Scenario: 路由管理页刷新

- **WHEN** 用户在路由管理页点击「刷新」
- **THEN** 列表重新加载（当前筛选与数据集范围不变）
- **THEN** 筛选条件、排序键、视图模式均不变

#### Scenario: 右端顺序一致

- **WHEN** 用户分别在节点、上游、路由三个独立列表页查看工具条右端
- **THEN** 三页均为「刷新 → 列配置 → 分组|平铺切换器」从左到右排列，切换器位于工具条最右端

#### Scenario: 路由页计数位置

- **WHEN** 用户查看路由管理页
- **THEN** 「共 N 条路由」位于方法 chips 附属行右端，工具条右端簇不含计数
