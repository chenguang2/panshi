## Purpose

资源列表页按分组预过滤：服务端通过 group 参数过滤，卡片网格展示每个资源的分组归属。

## Requirements

### Requirement: Resource list pages support group pre-filtering
The system SHALL provide a group filter dropdown on all resource list pages (nodes, upstreams, routes, plugin configs, plugin metadata, stream proxies, DNS UDP proxies, DNS queries, global rules, static resources, server certificates, CA certificates, 自启动管理, 节点任务中心), positioned before the cluster filter dropdown. The cluster filter SHALL be the shared cluster select control (searchable, grouped presentation, explicit 「全部集群」 option) defined by the `cluster-select-component` capability.

#### Scenario: Group filter appears on each page
<!-- 裁决来源：cluster-select-unification 2026-11-11。页面清单修正为现行资源页；edge.env 配置页移出本能力（其集群选择器为分组 optGroup + 搜索的必选模式、无组筛选下拉，归属 edge-env-remote-editing 规格）。2026-11-12 node-group-filter-alignment 增补自启动管理与节点任务中心。 -->
- **WHEN** user navigates to any resource management page (节点管理, 上游管理, 路由管理, 插件配置, 插件元数据, 四层代理, DNS 代理, DNS 查询, 全局规则, 静态资源, 服务器证书, CA 根证书, 自启动管理, 节点任务中心)
- **THEN** a group filter dropdown SHALL appear before the cluster filter, with default option "全部分组"

#### Scenario: Group filter options are derived from clusters
- **WHEN** the page loads the cluster list
- **THEN** the group filter dropdown SHALL populate with unique `group_name` values from all clusters
- **AND** a "未分组" option SHALL exist for clusters with empty `group_name`

#### Scenario: Selecting a group filters the cluster dropdown
- **WHEN** user selects a specific group from the group filter
- **THEN** the cluster filter dropdown SHALL only show clusters belonging to that group
- **AND** the cluster filter SHALL reset to "全部集群" when group selection changes
- **AND** on RouteList, the upstream filter SHALL also reset and upstreams SHALL reload

#### Scenario: Selecting a group filters the node list on 自启动管理
- **WHEN** user selects a specific group from the group filter on the 自启动管理 page
- **THEN** the node list SHALL reload filtered server-side by `group_name` (only nodes of clusters in that group)
- **AND** selecting "全部分组" or "未分组" SHALL reload with the corresponding `group_name` value (`__all__` / `__ung__`)
- **AND** the cluster filter SHALL reset to "全部集群" when group selection changes

#### Scenario: Selecting a group filters the task list on 节点任务中心
- **WHEN** user selects a specific group from the group filter on the 节点任务中心 page
- **THEN** the task list SHALL reload filtered server-side by `group_name` (only tasks of clusters in that group)
- **AND** the group SHALL participate in the「有生效筛选」空态判定
- **AND** the group selection SHALL be preserved across detail-page round-trips via the URL query (same mechanism as the cluster deep-link)

#### Scenario: Selecting "全部分组" shows all clusters
- **WHEN** user selects "全部分组"
- **THEN** the cluster filter dropdown SHALL show all clusters (original behavior)

#### Scenario: Selecting "未分组" shows ungrouped clusters
- **WHEN** user selects "未分组"
- **THEN** the cluster filter dropdown SHALL only show clusters with empty `group_name`

#### Scenario: EdgeEnv filter bar is restructured
<!-- 裁决来源：cluster-select-unification 2026-11-11，按现行实现与 edge-env-remote-editing 主规格修正。EdgeEnv 无组筛选下拉：集群选择器为必选模式（分组 optGroup + 搜索、无「全部集群」项），本能力不再约束其内部形态。 -->
- **WHEN** user navigates to the edge.env configuration page
- **THEN** the page SHALL present: search-free filter row with the shared cluster selector (mandatory mode) and the node dropdown
- **AND** no group filter dropdown SHALL appear on this page
- **AND** the cluster selector's grouping, search, and URL deep-link behavior SHALL follow the `edge-env-remote-editing` capability

#### Scenario: RouteList group change triggers upstream reload
- **WHEN** user changes the group filter on the route list page
- **THEN** the upstream filter SHALL reset to "全部上游"
- **AND** upstream list SHALL reload via `loadUpstreams(undefined)`
- **AND** routes SHALL reload via `loadRoutes()`

#### Scenario: No groups exist
- **WHEN** no clusters have a `group_name` set
- **THEN** the group filter dropdown SHALL show only "全部分组" and "未分组"
- **AND** selecting "全部分组" behaves identically to having no group filter

### Requirement: Group filter is server-side via API parameter
The system SHALL implement group filtering by passing the selected `group_name` as a backend API query parameter. The frontend SHALL include `group_name` in API requests when a specific group is selected. The backend SHALL perform server-side filtering via Cluster JOIN.

#### Scenario: Group filter triggers API request with group_name
- **WHEN** user selects a specific group from the group filter
- **THEN** the list page SHALL send an API request with `group_name=<selected_group>` parameter
- **AND** the response SHALL return only resources belonging to that group
- **AND** pagination SHALL behave normally (server-side, not client-side)

#### Scenario: Selecting "__all__" sends explicit all-groups value
- **WHEN** user selects "全部分组"
- **THEN** the API request SHALL include `group_name=__all__`
- **AND** the backend SHALL return resources from all clusters (no group filtering)

#### Scenario: Selecting "__ung__" sends special value
- **WHEN** user selects "未分组"
- **THEN** the API request SHALL include `group_name=__ung__`
- **AND** the backend SHALL interpret this as filtering for clusters with `group_name IS NULL OR group_name = ""`

#### Scenario: No groups exist
- **WHEN** no clusters have a `group_name` set
- **THEN** the group filter dropdown SHALL show only "全部分组" and "未分组"
- **AND** selecting "全部分组" SHALL omit `group_name` from the API call

### Requirement: Card grid pages display group affiliation on each card

卡片网格布局的页面（插件组、全局规则、插件元数据、静态资源、四层代理）SHALL 在每张卡片的顶栏同时显示集群名称和分组名称，以帮助用户快速识别资源所属的组。

#### Scenario: Card topbar shows cluster name with group badge
- **WHEN** 卡片网格页面渲染卡片
- **THEN** 顶栏左侧 SHALL 显示集群名
- **AND** 右侧 SHALL 显示分组名作为小圆角标签（pill badge）
- **AND** 顶栏背景色 SHALL 根据分组名分配确定性颜色（8色调色板，通过字符串哈希映射）
- **AND** 无分组时 SHALL 不显示 badge，顶栏保持默认样式

#### Scenario: 分组颜色一致性
- **WHEN** 同一分组出现在不同卡片上
- **THEN** 它们的顶栏颜色 SHALL 相同（基于分组名字符串的确定性哈希映射）

#### Scenario: API 响应包含 cluster_group_name
- **WHEN** 前端请求任意全局列表 API
- **THEN** 响应中的每个 item SHALL 包含 `cluster_group_name` 字段（字符串，无分组时为 `""`），供前端顶栏渲染使用

### Requirement: 卡片网格全量加载

卡片网格布局的页面（插件组、全局规则、插件元数据、静态资源、四层代理，以及 CA / 服务器证书卡片页）SHALL 不进行服务端分页呈现，改为加载全部匹配数据。全量取数 SHALL 经共享分页循环工具（`utils/fetchAllPages`）逐页拉取并合并，单页批量 SHALL 取「后端当前单页上限」；SHALL NOT 以单页 `page_size=500` 充当全量（资源超过上限时该写法会静默丢数据，2026-12-04 实测集群 1 路由 1406 条时表单路由下拉只给 500 条）。

页面计数 SHALL 取后端返回的真实 `total`（SHALL NOT 以返回数组长度冒充总数）。当 `total` 达到渲染提示阈值（`RENDER_HINT_THRESHOLD = 800`）时，页面 SHALL 显示「已全部加载（共 N 条），建议用搜索或分组收窄」类提示；SHALL NOT 显示「仅显示前 N 个」这类在取全量后不再成立的文案。

#### Scenario: 全量加载

- **WHEN** 用户进入卡片网格页面或切换筛选条件
- **THEN** 页面 SHALL 经 `fetchAllPages` 分页循环拉取全部匹配项（单页批量 = 后端单页上限），多页结果合并后完整展示
- **AND** 页面 SHALL 展示全部返回的卡片（不限制每页数量）
- **AND** 顶部计数 SHALL 显示后端返回的 `total`

#### Scenario: 超过单页上限的资源仍完整

- **WHEN** 某资源类型的匹配条数超过后端单页上限（如集群路由 1406 条 > 500）
- **THEN** 依赖该资源的下拉/选择器与卡片页 SHALL 提供全部条目
- **AND** SHALL NOT 出现「界面无提示但少数据」的静默截断

#### Scenario: 数据量大时的收窄提示

- **WHEN** 全量加载完成且 `total >= RENDER_HINT_THRESHOLD`
- **THEN** 页面 SHALL 提示「已全部加载（共 N 条），建议用搜索或分组收窄」

### Requirement: 分页大小使用全局常量

项目 SHALL 使用统一的全局常量定义分页大小，集中在 `frontend/src/constants.ts`。

常量语义 SHALL 区分「传输批次大小」与「渲染提示阈值」：`PAGE_SIZE_TABLE` 是表格默认每页条数；`PAGE_SIZE_CARD_GRID` / `PAGE_SIZE_DROPDOWN` 是**全量取数循环的单次请求批量**（不等于数据全集），且 SHALL 取后端当前单页上限（`features.yaml limits.page_size_max`，缺省 500）；`RENDER_HINT_THRESHOLD` 是渲染提示阈值，与分页上限解耦。

#### Scenario: 三个分页常量

- **WHEN** 代码中涉及分页大小
- **THEN** 表格页面默认值 SHALL 使用 `PAGE_SIZE_TABLE = 20`
- **AND** 全量取数循环的单次批量 SHALL 使用后端当前单页上限（`PAGE_SIZE_CARD_GRID` / `PAGE_SIZE_DROPDOWN` 作为缺省兜底）
- **AND** 渲染收窄提示 SHALL 使用独立的 `RENDER_HINT_THRESHOLD`，SHALL NOT 复用分页上限

### Requirement: Resource page cluster filter is the shared cluster select control
The cluster filter on resource list pages SHALL be rendered by the shared cluster select control per the `cluster-select-component` capability: keyword search over the current scope, grouped option presentation with 「未分组」 at the end, and an explicit 「全部集群」 first option. The group filter dropdown, its option values (`__all__` / group name / `__ung__`), and the cascade behavior SHALL remain unchanged.

#### Scenario: Cluster filter supports keyword search
- **WHEN** user types a keyword into the cluster filter on any resource list page
- **THEN** options SHALL narrow to clusters whose display name or name contains the keyword (case-insensitive) within the current group-filtered scope
- **AND** a keyword matching no cluster SHALL show an empty result state

#### Scenario: Cluster filter presents grouped options
- **WHEN** the cluster filter dropdown opens with 「全部分组」 selected
- **THEN** clusters SHALL be presented under 分组 opt-group headers sorted by name
- **AND** ungrouped clusters SHALL appear under a 「未分组」 header at the end

#### Scenario: Cluster filter offers 全部集群
- **WHEN** the cluster filter dropdown opens
- **THEN** the first option SHALL be 「全部集群」 representing "no specific cluster selected"
- **AND** selecting it SHALL keep the current group filter in effect and show resources across all clusters in scope
