## MODIFIED Requirements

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
