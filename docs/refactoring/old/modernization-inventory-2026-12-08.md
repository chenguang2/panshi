# 磐石 Gateway 全站现代化重构 · 阶段 0 现状盘点（2026-12-08）

> 阶段门产出：页面矩阵 + 设计资产清单 + 重构影响面分级 + 裁决点清单。
> 数据来源：`frontend/src/router/index.ts`、`views/` 37 个 .vue 实测 grep（card-grid / TableToolbar 信号）、
> `styles/theme.css`、`docs/ui/Live-Artifact-5/proposal-c/`（31 基线页）、`**/__tests__/*.source.test.ts`（48 个源码守卫）。
> **本阶段未改任何业务代码。** 停等点：等你对 §5 裁决点批复后进入阶段 1（外部调研）。

---

## 1. 页面矩阵（37 个视图文件 = 34 个导航可达页 + 3 个非导航页）

### 1.1 静态核心路由（12 页，恒注册）

| # | 路由 | 页面 | 形态 | proposal-c 基线 | 守卫约束（摘） | 影响面 |
|---|---|---|---|---|---|---|
| P1 | /login | Login | 独立无壳页 | 无 | AGENTS #1（#username/#password） | 🟢 L3 |
| P2 | / | Dashboard | 概览：统计卡+集群卡+图表 | overview.html | clusterStats.source；#64 同口径约束 | 🟡 L2 |
| P3 | /users | UserList | 表格页（后端分页/关键字） | users.html | pageHeaderActions；#54 UserList 禁回内存切片 | 🟡 L2 |
| P4 | /central-management | CentralList | 分组卡片 + **7 Tab 面板壳**（scoped 内嵌七资源页） | central.html | CentralList.source；CardPagePanelContainment；ClusterCard.source；#93 scoped 契约 | 🔴 L1 |
| P5 | /clusters | ClusterList | 卡片页（集群卡/区域引导） | clusters.html | ClusterCard.source；ClusterDelete/ClusterEditRefresh；clusterStats | 🔴 L1 |
| P6 | /upstreams | UpstreamList | 表格页（列配置/分组/chips） | upstreams.html | UpstreamList.scoped；tableAnatomy；mockupParity r7；pageHeaderActions | 🔴 L1 |
| P7 | /routes | RouteList | 表格页（列配置/高级匹配） | routes.html | RouteList.scoped；tableAnatomy；pageHeaderActions | 🔴 L1 |
| P8 | /plugin-configs | PluginConfigList | 卡片页（引用计数/菜单） | plugin-groups.html | PluginConfigList.scoped；cardMenuBuilder；pageHeaderActions | 🔴 L1 |
| P9 | /global-rules | GlobalRuleList | 卡片页 | global-rules.html | cardMenuBuilder；pageHeaderActions | 🔴 L1 |
| P10 | /static-resources | StaticResourceList | 卡片页（上传/版本/差异） | static-resources.html | StaticResourceList.scoped；staticResourceSharedForms；cardMenuBuilder | 🔴 L1 |
| P11 | /plugin-metadata | PluginMetadataList | 卡片页（JSON 折叠块/目录） | plugin-metadata.html | PluginMetadataList.scoped；pluginMetadataPlugins；cardMenuBuilder | 🔴 L1 |
| P12 | /nodes | NodeList | 表格页（列拖宽/分组/chips） | nodes.html | NodeList.source/.scoped；tableAnatomy；mockupParity r7；pageHeaderActions | 🔴 L1 |

### 1.2 特性门控路由（22 页，features.yaml 注册）

| # | 路由 | 页面 | 形态 | 基线 | 守卫约束（摘） | 影响面 |
|---|---|---|---|---|---|---|
| P13 | /edge-client | EdgeClient | 工作台（集群/节点下拉+直连操作） | edge-client.html | ClusterSelect.consumers | 🟡 L2 |
| P14 | /edge-import | EdgeImport | 工作台导入向导 | edge-import.html | clusterNodesFullFetch | 🟡 L2 |
| P15 | /tools | Tools | 工具聚合页 | tools.html | — | 🟢 L3 |
| P16 | /edge-autostart | EdgeAutostart | 列表页（**控制台改版已完成**） | edge-autostart.html | pageHeaderActions；#54 分页条钉位 | ⚠️ 双语言 |
| P17 | /ansible-inventory | AnsibleInventory | 主机清单表格（adminOnly） | ansible-inventory.html | #10 密码不脱敏 | 🟡 L2 |
| P18 | /plugin-switches | PluginSwitches | 卡片页 | plugin-switches.html | mockupParity r29 段 | 🔴 L1 |
| P19 | /stream-proxies | StreamProxyList | 卡片页（分组/批量/差异预览） | stream-proxies.html | mockupParity 多段；cardMenuBuilder；publishResultRender.source | 🔴 L1 |
| P20 | /dns-proxies | DnsUdpProxyList | 卡片页 | dns-udp-proxies.html | dnsPageTitles；dnsConfigParseSingleSource | 🔴 L1 |
| P21 | /dns-queries | DnsQueryList | 卡片页 | dns-http-proxies.html | dnsPageTitles | 🔴 L1 |
| P22 | /ssl/ca | CaCertList | 卡片页（CA 根证书） | ca-certs.html | pageHeaderActions | 🔴 L1 |
| P23 | /ssl/server | ServerCertList | 卡片页（SslCertCard 复用） | server-certs.html | ServerCertRepublish；PublishDiffButton.consumers | 🔴 L1 |
| P24 | /relay-gateways | RelayGateways | 拓扑+区域管理（巨页 ~3190 行） | relay-regions.html | relayActionGuide.source；relayRouteMetaSingleSource | 🟡 L2 |
| P25 | /edge-env | EdgeEnv | 配置编辑器页（集群切换契约） | edge-env.html | EdgeEnv.test（:value 契约守卫）；sse 目录相关 | 🟡 L2 |
| P26 | /metrics | Metrics | 指标图表页 | **无** | #64 头部口径约束（MetricChartCard） | 🟢 L3 |
| P27 | /metrics/dashboard | MetricsDashboard | 指标仪表盘 | **无** | #64 | 🟢 L3 |
| P28 | /node-tasks | NodeTaskCenter | 任务列表（**控制台改版已完成**） | node-tasks.html | #38 域规则；pageHeaderActions | ⚠️ 双语言 |
| P29 | /node-tasks/:id | NodeTaskDetail | 任务详情页 | **无** | #38 | 🟢 L3 |
| P30 | /database-management | DatabaseManagement | 数据库管理（**控制台改版已完成**） | database-management.html | #14 活动库语义 | ⚠️ 双语言 |
| P31 | /db-migration | DbMigrationPage | 迁移控制台（**控制台改版已完成**） | db-migration.html | DbMigrationDetailDrawer.source；#33 SSE 收尾 | ⚠️ 双语言 |
| P32 | /backup-management | BackupManagement | 备份/恢复（向导式，近轮 UX 优化） | backup-dr.html | DbBackupCard.source；DbBackupRestoreWizard.source | 🟡 L2 |
| P33 | /audit-log | AuditLog | 表格页（操作审计） | audit-logs.html | #37 审计机制；pageHeaderActions | 🟡 L2 |
| P34 | /clickhouse-config | ClickHouseConfig | 配置表单页 | clickhouse-config.html | #175 运行态配置文件 | 🟢 L3 |

### 1.3 非导航页（3 个）

| 视图 | 角色 | 影响面 |
|---|---|---|
| DefaultLayout | 应用壳：侧栏（AppSidebar）+ 顶栏 + 路由出口；detailCrumb 面包屑 | 🟡 L2（sidebarActiveGuard；改导航必触 #61 四层接线） |
| NotFoundView | 404 空态（bootstrap 占位路由） | 🟢 L3 |
| ConfigDiff | 发布差异预览视图（CentralList/NodeList 弹层内嵌） | 🟡 L2（modal.html 弹窗解剖基线） |

### 1.4 形态汇总（实测信号）

- **卡片页（card-grid）13 个**：StreamProxy/DnsUdp/DnsQuery/PluginConfig/GlobalRule/PluginMetadata/StaticResource/CaCert/ServerCert/PluginSwitches + ClusterList/CentralList/Dashboard
- **表格工具条页（TableToolbar/l5-toolbar）21 个**（与卡片页有重叠——同一页卡片态+表格态并存属本系统设计：分组/平铺双视图）
- **控制台语言页 4 个**（2026-11 一轮 console-restyle：EdgeAutostart/NodeTaskCenter/DatabaseManagement/DbMigrationPage）
- **自由度最高（无基线）6 处**：Login、Metrics、MetricsDashboard、NodeTaskDetail、ConfigDiff、NotFoundView + DefaultLayout 壳

## 2. 设计资产盘点

### 2.1 Token 体系（`styles/theme.css` :root，oklch 单主题）

| 组 | 变量 |
|---|---|
| 中性色 | --bg --surface --fg --muted --border |
| 强调色 | --accent --accent-hover --accent-active --accent-bg + **5 个 color-mix 派生档**（line/mid/strong/faint/whisper，挂在 --accent 上自动跟随） |
| **accent 预设机制** | 预设只需覆盖 --accent/-hover/-active 三变量，全套派生档自动跟随（accent-preset-theme 已交付） |
| 语义色 | --success(+bg/line) --warning(+bg) --danger(+bg/line) --info |
| 侧栏 | --sidebar-bg/fg/active/hover（深色侧栏 240px） |
| 间距 | --space-sm/md/lg/xl/2xl（8px 基准） |
| 字体 | --font-display / --font-body / --font-mono |
| 圆角/阴影 | radius-sm/md/lg（4/6/8）；shadow-sm/md/lg |
| 布局 | --sidebar-w 240px --header-h 56px |
| **缺位** | 无暗色主题集（单 :root）；无密度档（compact/comfortable）；无 z-index token（阶梯硬编码在 style.css #94） |

### 2.2 style.css 单点清单（重构不得另起炉灶的既有单点）

`.card-grid`/`.std-card`（#78 卡片网格）· `.l5-panel/.lp-*/.l5-band/.l5-batchbar`（卡片页同构 #88）· `.lp-notice` 家族（警示条，**刚完成 A1 解剖**）· `.search-input-wrap`（#73 SearchInput）· `.modal-overlay > .modal`（#25 弹窗壳，全站禁 a-modal）· 浮层层级阶梯（#94 z-index 四档）· `.link-btn`（#88⑨）· `.op-pub/.diff-btn/.ps-tag`（发布区原语 #84）· `.f-chip.chip-status`（#85 状态 chips）· `.tg-chip`（目标芯片）· `.l5-action-menu`（#81 动作菜单）· 行内动作描边解剖块（#81③）· 表格解剖（#59/#83 列宽自适应）

### 2.3 守卫测试清单（48 个 source 守卫，262 测试文件）

对重构最具约束力的源码守卫（改版必须「改守卫随改」）：
`mockupParity.source`（多段 r* 规则 + 九子域 anatomy 断言）· `pageHeaderActions.source`（14 页主操作序/设计稿一一对应）· `pageHeaderStatBadges`（同文件第三段）· `modalShellUnification.source`（禁 a-modal 回流）· `modalA11yCoverage` · `tableAnatomy.source`（# 列 45px/公式）· `toastOverlayZIndex.source`（z 阶梯白名单）· `SearchInput.source`（三条红线）· `ClusterSelect.consumers.source` · `cardMenuBuilder.source`（四页菜单结构）· `publishResultRender.source`（════ 标记垄断）· `fullListFetch.source` / `clusterNodesFullFetch.source`（全量拉取）· `CentralList.source`（Tab v-if）· `*.scoped.source` 七件（面板 scoped 契约）· `CardPagePanelContainment` · `ClusterCard.source`（卡片解剖唯一实现）· `table-search`/`dnsPageTitles` 等

## 3. 重构影响面分级结论

- 🔴 **L1 强约束（14 页）**：基线页 + ≥2 个源码守卫双钉（P4–P12、P18–P23）。改这些页 = 必须同步改守卫与基线，工作量与审查面最大。
- 🟡 **L2 中（12 处）**：有基线、守卫少或壳/工作台类（P2/P3/P13/P14/P17/P24/P25/P32/P33 + DefaultLayout/ConfigDiff）。
- 🟢 **L3 自由（7 处）**：无基线页（Login/Metrics/MetricsDashboard/NodeTaskDetail/NotFound/Tools/ClickHouseConfig）——新视觉语言可先行试点，回传基线。
- ⚠️ **双语言并存现象**：4 个控制台改版页（P16/P28/P30/P31）已先行引入一轮「控制台语言」，与 proposal-c 的列表/卡片语言并存——新方向必须裁决吸收或返正，否则两套审美长期并存。

## 4. 已知薄弱区（盘点观察，不做定论，供差距分析阶段取证）

1. 双语言并存（见 ⚠️）。
2. 巨页集中：CentralList（7 Tab 壳）、RelayGateways（~3190 行）——视觉重构与文件拆分解耦处理（拆分受 #99⑤ 判据约束，不本期强行拆）。
3. 指标域（Metrics 两页）无设计基线，是唯一的「无锚点」区。
4. 侧栏/顶栏壳（DefaultLayout）自 proposal-c 以来未大动，导航信息架构未经过系统性对标。

## 5. 裁决点清单（每项含建议，请逐项批复）

| # | 裁决点 | 选项 | **建议** |
|---|---|---|---|
| D-1 | 暗色模式是否本期做 | a) 本期完整交付（双主题全页验证） b) 本期只把 token 层准备成双主题就绪（变量语义化收口），页面级验证下期 | **b**——token 已是 oklch 单点，收口语义成本低；全页双主题验证成本约等于再跑一轮全站回归，性价比低 |
| D-2 | 导航重构幅度 | a) 只做视觉（侧栏样式/图标/分组观感） b) 中度（视觉 + 信息架构排序/分组重组 + 面包屑/页头规范） c) 激进（改壳结构，如顶栏+侧栏混合） | **b**——API 后台调性的核心差距在信息架构与页头规范；动壳结构（c）波及 #61 四层接线与全部页面，风险/收益比差 |
| D-3 | proposal-c 基线页是否允许修改 | a) 基线不动（新方向无法落地，守卫会拦） b) 允许动：重构方向获批后按 #91「一页一份」替换基线 + 同步守卫 | **b**——重构的终点就是新基线；不换基线则 mockupParity 会把新形态当差异拦死 |
| D-4 | 4 个控制台改版页的语言归属 | a) 新方向吸收并返正这 4 页（回归与列表页同语言） b) 保留其控制台语言作为「重操作页」子类，新方向与之对齐 | **待调研后再定**（列入阶段 1/2 观察：对标系统的「重操作控制台页」如何与列表页统一语言），倾向 a——消除双语言是「调性统一」的最大单项 |

---

**停等点**：请批复 D-1~D-4（可「都按建议」）。批复后进入阶段 1 外部调研（≥9 系统 × 九维，带来源链接）。
