# Design

## 现状与目标

实现功能面（已逐项核实）：DbBackupCard.vue（2436 行）= `.card` + a-tabs 三页签（备份位置 / 策略与保留 / 备份历史）+ 卡头动作（dirty 徽标 / 刷新 / 立即备份 primary / 恢复数据… danger-outline）；位置表自绘 `grid` 表（启用 toggle / 名称 / 地址 / 远端目录 / 最近推送 dot+相对时间 / 保留份数 / 文本按钮三枚）+ 行级测试条；策略表单散排；历史区 = 状态/触发两下拉 + a-table（内置分页、自绘 badge、`恢复此包` 文本按钮、expandedRowRender 失败原因 + 分目标结果）+ 清理自管弹窗（cleanupMode keep_last）；位置抽屉为自管 inline drawer（dbb-drawer-overlay + aside）；向导独立组件（a-modal 壳 + 步骤条）。目标 = 设计基线 `backup-dr.html`（用户 2026-11-27 批准）。

## 决策

- **D1 tab 条带替换 a-tabs**：页面私有 `.bk-tabs`（edge-client `.ec-tabs` 同款解剖：卡头行内 tab + 活动 tab 下缘 accent 短线 + 计数 `bk-tabn` mono + 失败红点）。三 pane 改 `v-show` 保活（原 a-tabs forceRender + 不销毁语义等价替换），Tab 状态仍不进 URL。动机：设计基线明示；a-tabs 的页签形态与全站工作台语言不一致。
- **D2 历史状态筛选改 chips（#85）**：`l5-chiprow` + `f-chip chip-status` + `f-count`；计数 = 筛选窗口（`FILTER_FETCH_LIMIT = 200`，既有）内真实分布——与列表展示同源，不冒充库内全量（窗口语义在 pane 内保留既有「仅筛选最近 200 条」披露）。触发保留下拉；「清理历史」移入筛选行右端。
- **D3 历史表解剖**：`grid-table` + chevron 展开列（52，与迁移历史表同款展开形态）+ `#` 45 + 列宽（150/76/170/316/104/88，合计 1007 → `:scroll x 1007` + fixed layout）；状态列 `statusBadgeClass/Text` 改产出语义胶囊（pill-run/pill-warn/pill-stop + dot），「N/M 目标」计数 meta 保留；`恢复此包` 文本按钮 → `op-pub`（行内主操作 accent 胶囊，r7 发布区原语）；内置分页 → 外置 `ListPager`（`:pagination="false"`）。展开区（失败原因 pre + 分目标结果）内容与行为不动、样式 token 化。
- **D4 位置表解剖**：a-table？现状为自绘 `<table class="grid dbb-target-table">`——改挂 antd a-table + `grid-table`（与连接表同构，获得表头解剖/悬停/密度），列 def 迁移（新增 `#` 45；启用列 bodyCell 渲染既有 toggle；操作列 op-btn 族），`:pagination="false"` 全量渲染，`:scroll x 1193` + fixed layout。行级测试结果条随行渲染保留（`.bk-target-testbar` token 化）。停用行淡化经 `rowClassName`。
- **D5 行为类名保留策略**：承载行为/断言的既有类（`dbb-drawer*`、`dbb-hist-*`、`dbb-target-testbar` 等）尽量保留，仅样式 token 化；解剖替换处（tabs/chips/pill/pager/op）在 tasks 中逐项列出预期反转的测试文件与量级（ux 1005 行为最大头）。
- **D6 向导解剖**：`DbBackupRestoreWizard` 弹窗壳换设计形态（720 卡 + `bk-wsteps` 三步条 + 来源单选卡 + 底部不可撤销 hint + footer），全部步骤逻辑/校验/「恢复此包」预选零改动。最终「执行恢复」保持 btn-danger 实心（入口描边递进既有裁决）。
- **D7 页头徽标**：`BackupManagement.vue` 接 `PageStatBadges`：首枚「N 个备份位置」accent（targets.length）；第二枚「K 个位置推送异常」bad（启用位置中最近推送失败的个数，healthDot 数据源同款），无异常不渲染。页头无动作（双侧一致，进 pageHeaderActions PAGES 守卫）。
- **D8 样式落点**：`bk-*` 为页面私有解剖 → DbBackupCard scoped 优先；跨组件（向导共用步条形态）仅向导 scoped 自持——`style.css` 预计零新增（与 `dbm-*`/`mig-*` 不同，本页无跨组件共享卡头）。
- **D9 零行为边界**：请求/状态机/权限/深链（`?wizard=1`）/Tab 不进 URL/清理口径/恢复校验全部不动；后端零改动。

## 测试与守卫

- RED：mockupParity 增「备份与容灾」段（bk-tabs 存在且禁 a-tabs、chips 状态行、grid-table + `#` 列、ListPager、`op-pub` 恢复此包、历史胶囊禁自绘 badge、页头徽标）；pageHeaderActions PAGES 加页对（双侧无页头动作 + 徽标一致）。
- 断言反转：DbBackupCard.ux/dr/multi/source 四文件（tabs 切换改点 bk-tab；状态筛选改点 chip；分页改 ListPager 交互；位置表 `#` 列；历史胶囊）；DbBackupRestoreWizard 四文件（步条/来源卡/底部 hint 解剖断言）。
- 真机 parity 五步法收口（1600×1000 双侧量测 + 截图存 verification/）。

## 风险

- 三 pane v-show 保活后，首屏会渲染全部 pane（原 a-tabs 懒挂载差异）→ 挂载期请求次数不变（数据在组件级拉取），仅 DOM 首屏变大；性能可忽略（位置≤10 行、历史分页 20 行）。
- 3.7k 行既有测试面反转量大——按文件分批转绿，禁止「删断言保绿」；语义不变仅选择器/交互方式反转的用例逐条更新。
- 历史表加 chevron 列后 `:scroll` 数值变化需复跑 1366 宽度扫描（#83）。
