# Proposal

## Why

中继区域管理（RelayGateways.vue）是控制台语言改造批次中尚未改版的运维页面。现状差集：旧 viewbar 视图切换按钮 + 自绘指引大卡与动作对照卡（占首屏过半）；「区域列表」card-header 重复「新建区域」按钮（页头唯一主 CTA 违背 #90）；表格为 a-table 裸解剖（无列宽自适应/拖序/列配置）；行内动作为 btn-secondary/btn-primary 混排 + 「更多 ▾」文本触发器（r5-③ 已退场）；无页头徽标、无状态 chips（#85 要求 chips 形态）、无搜索。用户已批准设计稿 `docs/ui/Live-Artifact-5/proposal-c/relay-regions.html`（真实数据 1:1、双视图），按其改造真实页，向节点管理全面对齐。

## What Changes

- **页头徽标**（#92）：`N 挂接集群`（accent）+ `N 网关主机`（regions 派生：attached_cluster_count 求和 / http 腿主机去重）。
- **指引横幅一行化**：relay-banner 大卡 + install-guide 对照卡收进一行 accent 横幅（relay-guide），「查看首次装机流程 →」展开/收起原内容（学习内容保留，不再占首屏）。
- **工具条**（TableToolbar）：搜索 150（区域码/名称，前端过滤）→ seg 拓扑视图|表格视图（替代 viewbar）→ spacer → 刷新 → 列配置 popover（键 `relay_region_standalone`）；旧 viewbar 退役。
- **状态 chips 行**：全部/启用/禁用/清单缺组（前端聚合，全量页 #85-④），点击即客户端过滤；「清单缺组」= inventory_group_missing 专项子集。
- **表格 grid-table 解剖**：新增「挂接」列（attached_cluster_count mono）；useFitColumnWidths + useColumnDragColumns + 列显隐（ALL_COLUMN_KEYS 由 columns 派生含 index）；更新时间走 formatDateTime（dash 统一后形态）；行内动作家族化——「测试」btn-ghost（读执行）、「下发配置」op-pub（行主写动作，对齐发布按钮家族）、「更多 ▾」→ ⋯ 三圆横排 + l5-action-menu（8 项文案与解释不变，删除 danger 独占栏）。
- **静态分页条**：全量 5 区域不分页 → `共 N 个区域` 条数行（设计稿形态）。
- **拓扑视图**：RelayTopologyCard 组件内行内动作同步家族化（测试/下发配置 → btn-ghost、更多 ▾ → dots 菜单）；卡片五段流、装机 checklist、新建虚线卡全部保留不动。
- **零行为变化**：新建/编辑弹窗、挂接 popover、初始化/下发/跳板 SSE 流、配置预览、查看凭据、禁用/启用、删除守卫（挂接数 >0 禁删）、悬空区域码提示卡全部保留。

## Capabilities

### Modified Capabilities

- ADDED requirement「列表页控制台解剖」——工具条/chips/表格解剖/行内动作家族/页头徽标向节点管理标准对齐；chips 计数为前端聚合（全量页）。

## Impact

- `frontend/src/views/RelayGateways.vue`：工具条/chips/表格解剖/行内动作/徽标/横幅改造。
- `frontend/src/components/RelayTopologyCard.vue`：头部行内动作家族化。
- `frontend/src/views/__tests__/RelayGateways.test.ts`：68 例断言随改版反转；`frontend/src/views/__tests__/mockupParity.source.test.ts`：增「中继区域」段（rr-①…）。
- 验证：`vue-tsc -b` + 定向 vitest + 真机 Playwright 双视图截图对照设计稿。
