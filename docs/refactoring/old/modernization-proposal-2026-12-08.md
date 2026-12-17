# 磐石 Gateway 全站现代化重构 · 阶段 4 方案提案（2026-12-08）

> 输入：G1–G15 已批复（G11 维持不做），D-1~D-4 已裁决。
> 本文档：三方向对比与推荐、目标配色方案（精确 oklch 值）、排版音阶、界面逻辑改动清单（含受影响守卫）、批次编排预告。
> 配套示例页（`docs/ui/tmp/`，真实渲染）：
> ① `modernization-metrics-preview.html` —— 指标页新语言（G14 试点位 + Stripe 动线 + 音阶/数字三件套）
> ② `modernization-pending-changes.html` —— 待发布聚合页（G5，Traefik pending changes 形态）
> 两页均带 **亮/暗双主题切换**（演示 D-1 token 地基层成果），截图随提案回传。
> **停等点**：方向与方案获批后进阶段 5（实施路线图 → 首批 openspec 变更立项）。

---

## 1. 三方向对比与推荐

| 维度 | A · 保守打磨 | **B · 中度现代化（推荐）** | C · 激进重设计 |
|---|---|---|---|
| 范围 | 仅 G1/G3/G6/G8/G10（token/排版/反馈小件）；G4/G5/G12/G14/G15 全砍 | 全部已批 G1–G10、G12–G15，五层批次 | B + 壳重做 + 任务导向大区导航 + 暗色全页落地 + 卡片页表格化（G11 翻案） |
| 断裂程度 | 低（几乎无感知） | 中（视觉语言渐进换血：token 先行、页面结构后行；功能层纯增量） | 高（肌肉记忆全部重学） |
| 主要风险 | 「调性」提升有限——proposal-c 语言已好，只磨边收益递减 | 守卫面广（mockupParity/permissionGroups/pageHeaderActions 等逐批同步）；需要严格分批 | 推翻已验收 mockup-parity 体系；违背 D-1/D-2/G11 三项已裁决；CF 式迁移成本（2 年级） |
| 工作量档位 | 2–3 变更 | 8–10 变更（五层） | 15+ 变更 |
| 与裁决咬合 | 部分 | **完全咬合 D-1~D-4 + G11 维持** | 三处越界 |

**推荐 B，理由**：
1. **与全部既有裁决零冲突**——D-1（token 层暗色就绪）、D-2（中度导航）、D-3（基线可改）、D-4（四页返正）、G11（卡片页维持）全部内含。
2. **方法论有实证**——与 Grafana 2026 刷新同构：「视觉刷新 ≠ 重设计」，一期零交互变更、可整体回退、分阶段迁移（趋势 10）；每批走「示例页定稿 → 基线同步 → 守卫更新 → 实施验收」的既有流水线，proposal-c 验收设施**复用而非重建**。
3. **覆盖全部 ★★★ 差距**（G1/G2/G5）且功能层（G4/G5）纯增量零破坏——用户操作习惯只在「多了两个高效入口」层面变化。
4. C 的收益（壳重做/暗色全页）在 D-1/D-2 裁决下本就属下期，G11 翻案已被你否决——C 实际是「B + 违约」，无独立价值。

## 2. 目标配色方案（方向 B · token 地基层精确值）

**总原则**（源自五原则 #3 + 调研）：亮色主题**保持现值不动**（31 页 parity 验收过的资产，推翻是负收益）；本期新增暗色值集 + 中文字体回退 + 音阶/z-index/动效 token；派生档继续走 color-mix 挂变量（暗色自动跟随，Linear 透明度分层同构）。

### 2.1 新增 `[data-theme='dark']` 值集（D-1：本期只做 token 层，全页验证下期）

| token | 亮色（现值，不动） | 暗色（新增） | 依据 |
|---|---|---|---|
| --bg | oklch(97% 0.005 250) | oklch(16% 0.01 250) | Supabase/Linear 深底惯例（16–18% 明度） |
| --surface | oklch(100% 0 0) | oklch(21% 0.012 250) | 层一提升 |
| --fg | oklch(20% 0.02 240) | oklch(88% 0.01 250) | 反转 |
| --muted | oklch(50% 0.018 240) | oklch(62% 0.015 250) | 暗底次级文本提亮 |
| --border | oklch(88% 0.008 240) | oklch(30% 0.01 250) | Geist 意图：400=默认描边 |
| --accent | oklch(56% 0.16 210) | oklch(68% 0.14 210) | 暗底品牌色提亮保对比（Linear contrast 精神） |
| --sidebar-* | 现深色值 | 同亮色（侧栏本就深色，双主题共用） | — |

- 语义色暗色档：`--success: oklch(65% 0.14 145)`、`--warning: oklch(72% 0.14 85)`、`--danger: oklch(65% 0.16 28)`、`--info: oklch(68% 0.1 240)`（暗底提亮约 10 个明度点，其余派生档 color-mix 自动跟随）。
- antd 侧桥接：`App.vue` 的 themeConfig 挂 `theme.darkAlgorithm` + token 同步函数（D3 预设机制保持）。
- 验收：本期只验「token 切换无 JS 错误 + 示例页双主题渲染正确」；全站页面暗色验收属下期。

### 2.2 中文字体回退（G1 半边）

```
--font-body:  -apple-system, BlinkMacSystemFont, 'SF Pro Text', 'Inter', 'Segoe UI',
              'PingFang SC', 'Microsoft YaHei', 'Noto Sans CJK SC', system-ui, sans-serif;
--font-display: 同上（Display cut 在前）;
```

内网 Windows 运维机当前回退到系统默认中文字体不受控；显式声明锁定跨平台一致（PingFang=Mac、YaHei=Windows、Noto=Linux，全平台覆盖且零网络依赖）。

### 2.3 新增 token（z-index / 动效 / 排版）

```css
--z-antd-float: 2000;      /* antd 基础浮层（现 style.css !important 块迁变量） */
--z-antd-popup: 2100;      /* antd 弹层 */
--z-modal: 1000;           /* 自绘 .modal-overlay 基础档 */
--z-toast: 3000;           /* toast 专档 */
--dur-fast: 150ms; --dur-base: 200ms; --dur-slow: 300ms;   /* Geist 分级 */
--ease: cubic-bezier(0.175, 0.885, 0.32, 1.1);
--fs-label: 11px; --fs-body: 12.5px; --fs-table: 13px; --fs-title: 15px; --fs-head: 17px;
```

### 2.4 排版音阶归并映射（G1 另半边 · 半像素值消灭）

| 现值 | 归并到 | 出现次数（实测） |
|---|---|---|
| 9px / 10px | --fs-label 11px（信息弱化改用色/字重，不再压字号） | 1 / 4 |
| 10.5px / 11px / 11.5px | --fs-label 11px（mono 标签/徽标/说明行） | 7 / 29 / 15 |
| 12px / 12.5px | --fs-body 12.5px（正文/卡片行） | 40 / 12 |
| 13px | --fs-table 13px（表格/工具条） | 21 |
| 14px / 15px | --fs-title 15px（卡片标题/强调） | 6 / 5 |
| 16px+ | --fs-head 17px（页头 h1）+ 保留 22/36 特例（登录/404） | 4 |

执行口径：**style.css 单点全局替换**（规则名不变，只换值）；视图 scoped 内的字号按「触碰才改」顺带（存量约数十处）。音阶落地后中文正文最小 12.5px（现状 11px 中文说明行偏小——这是可读性实收益）。

### 2.5 数字排版三件套（G6）

`table-anatomy` 规格新增：数字/时间/计数列 → `font-family: var(--font-mono)` + `font-variant-numeric: tabular-nums` + 右对齐；指标卡大数 → mono + tabular-nums + `letter-spacing: -0.01em`（Stripe 收紧）。

## 3. 界面逻辑改动清单（每条含影响页面与受影响守卫）

| # | 改动 | 影响页面 | 受影响守卫（须同步） |
|---|---|---|---|
| L1 | ⌘K 命令面板（G4）：页面搜索（权限过滤复用 featureRouteMap+permissions）+ 集群/节点快跳 + 全局动作 | 全局新组件；App.vue 挂载 | 新增守卫（面板索引与路由表/权限键同源校验，仿 sidebarActiveGuard 范式） |
| L2 | 待发布聚合页（G5）：按集群 × 资源域分组列出 pending_publish 清单，逐条跳既有 diff 预览与发布流；数据=前端聚合既有列表端点（fetchAllPages），零后端改动 | 新页 `PendingChanges.vue`；侧栏入口（集群配置分组顶） | pageHeaderActions / permissionGroups（新权限键 `pending_changes` 双端注册）/ 状态计数与既有 status-counts 同口径守卫 |
| L3 | 长表单 TOC（G13）：字段集分组（≥2 屏表单挂右侧锚点导航，scroll-spy） | RouteFormModal、PluginEditorDrawer | 新增 FormTOC 组件测试；RouteFormModal 既有 B2/E 用例回归 |
| L4 | 四页返正（G12/D-4a）：EdgeAutostart / NodeTaskCenter / DatabaseManagement / DbMigration 视觉语言并入主线（token/音阶/页头规范；页型专属布局保留） | 4 页 | mockupParity / pageHeaderActions / modalShellUnification |
| L5 | L3 无基线页重建（G14）：指标页走 Stripe「headline → chart → table」动线定稿，反向补进 proposal-c | Dashboard 两页、Login、NodeTaskDetail、404、ExecuteLogs 等 7 页 | 新基线页入 index.html 清单（#91）；pageHeaderActions 设计页覆盖表扩展 |
| L6 | 侧栏 IA 中度重排（G15/D-2b）：分组归属与排序按任务流审视、图标语言统一、分组折叠 | AppSidebar | permissionGroups.source.test（组序/归属硬钉）、AppSidebar.test.ts、sidebarActiveGuard |
| L7 | 骨架屏（G7）：表格行骨架 + 指标卡骨架组件，首屏加载用 | 全部列表页 + 指标页 | 无破坏（纯新增形态）；a-table loading 态接线 |
| L8 | EmptyState 组件化（G9）：图标+标题+描述+CTA 三件套 | 37 视图空态 | #emptyText 槽保持，内容换组件 |
| L9 | 焦点环 token 化（G8）：全局 :focus-visible accent 环 + reduced-motion 兜底 | 全局 style.css | 无破坏（新增规则） |

## 4. 批次编排预告（阶段 5 细化，风险升序）

| 批 | 内容 | 对应差距 | 风险 |
|---|---|---|---|
| ① token 地基 | 音阶/字体回退/暗色值集/z/动效 token + 数字三件套规格 | G1/G2/G3/G6/G10 | 低（值替换+新增，守卫少） |
| ② 组件单点 | 骨架屏 / EmptyState / 焦点环 | G7/G8/G9 | 低-中 |
| ③ 功能层 | ⌘K 面板 / 待发布聚合页 / 长表单 TOC | G4/G5/G13 | 中（新页面+新守卫） |
| ④ 页面骨架 | 四页返正 / L3 页重建（含基线回填） | G12/G14 | 中-高（守卫面大） |
| ⑤ IA 收官 | 侧栏重排 | G15 | 中（守卫硬钉） |

每批一个 openspec 变更：示例页（如需）→ 基线同步 → 守卫更新 → 实施 → 真机截图 + 相关守卫全绿 + vue-tsc EXIT 0 + 全量 vitest 零失败 → 你放行下一批。

## 5. 验收标准（本提案的判据）

1. 两张示例页真实渲染（file:// 直开），亮暗双主题可切换，token 与产品现值同源；
2. 示例页数据为**演示注入**（形态与真实 API 同构；真机验收在实施批次的 12345 前端上做，遵守 #386）；
3. 排版音阶映射表、暗色值集、动效 token 均为精确值（可直接落 theme.css）；
4. 全程未改任何业务代码。

---

**停等点（阶段 4 门）**：请批复——① 方向 B 是否采纳；② 配色方案（暗色值集/音阶映射）是否照单；③ 功能层三件（⌘K/聚合页/TOC）取舍。批复后进入阶段 5：出实施路线图并立项首批变更（① token 地基层）。
