# 磐石 Gateway 全站现代化重构 · 阶段 3 差距分析（2026-12-08）

> 输入：阶段 2 已确认归纳口径（10 趋势 / 8 反模式 / 5 原则，见 `modernization-research-2026-12-08.md` §3）。
> 本文档：现状 vs 目标形态的编号差距清单 G1..G15，按严重度排序（调性影响 × 跨页广度 × 可感知度）。
> 每条含「证据（真实代码/实测） / 对标 / 影响面 / 改动代价 S-M-L」。全部结论基于本仓库实测，非推断。
> **停等点**：待逐条批复；G11/G12 含裁决项。批次编排留待阶段 5 路线图。
> 代价口径：S = 单个 openspec 变更内顺带完成；M = 一个整变更；L = 多变更 / 跨域多批。

---

## 1. 差距清单（按严重度降序）

### G1 · 排版无成文音阶 + 字体栈无中文显式回退【配色与排版域 · 代价 M】

- **证据**：`style.css` 字号呈 15 个离散值无纪律分布——12px×40 处、11px×29、11.5px×15、12.5px×12、10.5px×7、9px×1；半像素值（10.5/11.5/12.5）大量存在说明尺寸是逐例目测而非刻度推导。`styles/theme.css` 的 `--font-body` 栈（-apple-system / SF Pro Text / Inter / Segoe UI / system-ui）**无 PingFang SC / Microsoft YaHei / Noto Sans CJK 显式回退**（grep 0 命中）——中文渲染质量完全取决于各运维机系统默认字体，跨平台观感不受控（内网 Windows 运维机与开发 Mac 呈现两套字形）。
- **对标**：TDesign「line-height = 字号 + 8、尺寸全刻度化」；Linear「同族双 cut（Inter Display 标题 + Inter 正文）」；Stripe「14 正文 / 13 表格 / 数字列收紧字距」。
- **影响面**：全站 37 视图 + style.css 全部字号/行高声明；字典号（9/10px）在中文语境下的可读性连带受影响。
- **建议方向**：定义 3–4 档正文字号音阶（如 11 mono 标签 / 12.5 正文 / 13 表格 / 15 卡片标题）+ 字体栈补中文回退；半像素值按新音阶归并。

### G2 · 主题 token 无双主题就绪层（D-1 已裁决本期做 token 层）【配色域 · 代价 M】

- **证据**：`styles/theme.css` 仅单一 `:root` 亮色主题 + accent 预设机制；无 `[data-theme='dark']` 变量集；语义色（--danger/--success 等）已 token 化但部分派生值（oklch 直写淡底）散在 style.css 规则里，未全部回到变量。
- **对标**：Linear「98 变量 → 3 输入（base/accent/contrast）生成」；Cloudflare「primitive/semantic 分层 + light-dark()」；Northstar「OKLCH 单文件明暗 + 6 accent 预设」（与本项目 accent 预设同构，路线已被验证）。
- **影响面**：theme.css + style.css 全部颜色声明；一期只做 token 结构与暗色值集，**不做全页暗色验证**（D-1 裁决）。
- **建议方向**：补 `[data-theme='dark']` 全 token 值集 + 派生色（淡底/描边）收进变量；antd 侧走 `theme.darkAlgorithm` 桥接。

### G3 · 语义 token 覆盖不全：z-index 阶梯/间距/存量 hex【配色域 · 代价 S-M（分批触碰）】

- **证据**：z-index 四档阶梯硬编码在 style.css（#94 白名单制但未 token 化）；`--space-*` token 存在（4/8/12/16…）但视图内 padding/margin 硬编码 px 普遍（如 `.lp-notice padding: 5px 8px`）；存量硬编码色值 src 内约 400 处（3–8 位十六进制口径；#101 记录 260 处为另一口径，均非小数）。
- **对标**：Geist「token 自带用法说明书」；Kong「Stylelint 自动拦截违规 token 用法」。
- **影响面**：style.css 单点 + 逐页触碰面。
- **建议方向**：z 阶梯/阴影/动效时长补 token；存量 hex 维持 #101「触碰才改」口径随批次顺带收敛，**不立全量专项**。

### G4 · 全局命令面板（⌘K）缺失【界面逻辑域 · 代价 M】

- **证据**：grep `CommandPalette|cmdk` 全站 0 命中；跨页导航只能走侧栏逐级点开（22 个特性门控页藏在多分组内）。
- **对标**：shadcn admin 生态（cmdk 命令面板成 admin 标配）；Linear 键盘优先。
- **影响面**：新增全局组件 + 路由/菜单数据源（既有 featureRouteMap/权限键可直接复用为索引源）。
- **建议方向**：⌘K 面板：搜页面（权限过滤）+ 搜集群/节点（既有 API）+ 常用动作（刷新/退出批量）。

### G5 · 「保存≠发布」缺全局待发布聚合视图【界面逻辑域 · 代价 M-L】

- **证据**：`pending_publish` 在 9 个列表页各自渲染徽章（grep 9 文件）；`status-counts` 端点逐资源给出未发布计数；但**无任何跨资源聚合页面**回答「我这家集群/全平台现在有多少东西攒着没发」。
- **对标**：Traefik Hub「Pending changes 聚合 + diff + 提交流」（本领域标杆）；APISIX「表单内 Source/Changes 双 Tab」。
- **影响面**：新页面（纯前端聚合既有端点可先做）+ 后续可选后端聚合端点；与既有单资源 diff 预览（publish-diff-preview）天然衔接成「聚合 → 单资源 diff → 发布」链路。
- **建议方向**：聚合页按集群 × 资源域分组列出待发布清单，逐条可跳 diff 预览与发布。

### G6 · 数字排版纪律缺失（tabular figures / 对齐）【排版域 · 代价 S】

- **证据**：`font-variant-numeric: tabular-nums` 全 style.css 仅 1 处；时间戳/计数/指标列字体混用（mono 与 body 无规则）；数字列右对齐无约定。
- **对标**：Stripe「右对齐 + tabular figures + 小数点跨行对齐 + 货币符号缩小」——表格金标准。
- **影响面**：表格列定义 + 指标卡大数 + 时间列。
- **建议方向**：`--font-mono` 列 + tabular-nums + 右对齐三件套写入 table-anatomy 规格。

### G7 · 骨架屏体系缺失【状态与反馈域 · 代价 M】

- **证据**：grep `skeleton|Skeleton` 全站 0 命中；列表加载态为 loading 布尔 + 空白占位/文案，首次进入页面有可感知的「跳变」。
- **对标**：Stripe「逐组件独立骨架（表行/图表/统计卡各自 skeleton）」；antd Pro v6 路由级骨架。
- **影响面**：列表页首屏 + 指标卡 + 表格行。
- **建议方向**：列表页表格行骨架 + 指标卡骨架两类组件，首屏加载用，翻页/筛选用轻量 loading。

### G8 · 焦点环/键盘导航未系统化【状态与反馈域 · 代价 S-M】

- **证据**：`focus-visible` 全 style.css 仅 3 处；键盘 Tab 流基本依赖浏览器默认 outline（部分被全局 reset 压掉）；表格行级键盘操作（上下行选择/回车打开）无实现。弹窗 a11y 已有守卫与专项（modalA11yCoverage）。
- **对标**：Geist「焦点环 :focus-visible 全交互元素强制 + 永不无替代移除 outline」；Linear 键盘优先。
- **影响面**：全站交互元素 + 表格。
- **建议方向**：全局 :focus-visible 焦点环 token 化（accent 环）+ 表格行键盘导航（后续可扩展）。

### G9 · 空态范式未组件化【状态与反馈域 · 代价 S-M】

- **证据**：`#emptyText` 槽已统一（#57 修复），但各页手写空态文案；无共享 EmptyState 组件（「图标/插画 + 一句话 + CTA」三件套），无新建引导规范。
- **对标**：Stripe「小插图 + 一行解释 + CTA，无段落」；趋势文「空态即 onboarding」。
- **影响面**：37 视图空态。
- **建议方向**：`components/EmptyState.vue` 单点（图标 + 标题 + 描述 + 可选 CTA slot），列表/卡片页统一接线。

### G10 · 动效无分级规范【品牌个性域 · 代价 S】

- **证据**：transition 时长零散（0.12s/0.15s/0.2s 混用）；无 easing 体系；无 `prefers-reduced-motion` 处理。
- **对标**：Geist「150ms 状态 / 200ms 弹层 / 300ms 遮罩 + 指定 easing，多数交互 0ms 最干脆」。
- **影响面**：style.css 全部 transition。
- **建议方向**：`--duration-fast/base/slow` + `--ease` token 化，全局归并 + reduced-motion 媒体查询兜底。

### G11 · 卡片页 vs 表格页边界未裁决【界面逻辑域 · 裁决项】

- **证据**：13 个卡片页 + 21 个表格工具条页并存，多资源双形态（独立页 + Tab 面板 + 分组/平铺两态）；卡片页为逐项批准的定稿设计（mockup-parity r15–r29 验收记录），**非缺陷**。但趋势（Geist「卡片是例外」、Stripe/表格回归）与双形态维护成本（每资源两套渲染）构成张力。
- **对标**：趋势 = 表格为主、卡片只做概览/仪表盘；Linear 视图族（list/board/split）是「同一数据多视图」的正解形态。
- **影响面**：13 卡片页长期维护成本。
- **建议方向**：**维持卡片页现状**（已验收 + 用户明确偏好），仅在阶段 4 提案中把「分组/平铺」的卡片解剖继续收敛进共享组件；不倒向「表格化」。此条默认按「不做清单」处理，除非你在阶段 4 想翻案。

### G12 · 4 个先行改版控制台页语言未统一（D-4 倾向 a：吸收返正）【界面逻辑域 · 代价 M-L】

- **证据**：EdgeAutostart / NodeTaskCenter / DatabaseManagement / DbMigration 四页走自成一体的「控制台语言」（阶段 0 盘点发现），与 proposal-c 列表/卡片语言并存两套。
- **对标**：Supabase「同一脚手架学一次用 everywhere」；CF 导航统一案例（86% 不回退）。
- **影响面**：4 页 + style.css 相关段。
- **建议方向**：以调研结论支持 D-4 裁决 a：四页按统一 token/排版/页头规范返正（保留其页型专属布局，视觉语言并入主线），消除双语言。

### G13 · 长表单无分组 TOC 导航【表单域 · 代价 M】

- **证据**：路由编辑（RouteFormModal）、插件编辑器（PluginEditorDrawer 双模式）字段多且纵向长，无分组锚点导航；Monaco 已有（JSON 模式）。
- **对标**：APISIX 新版「FormSection 字段集 + sticky TOC + scroll-spy」——同领域直接可抄的形态。
- **影响面**：RouteFormModal / PluginEditorDrawer / 大型创建弹窗。
- **建议方向**：长表单（阈值 ≥8 个分组或 ≥2 屏）挂右侧锚点 TOC，字段集分组语义先行。

### G14 · 无基线页视觉重建（Metrics 两页 / Login 等 L3 试点位）【界面设计域 · 代价 S-M】

- **证据**：阶段 0 影响面分级中 7 页无 proposal-c 基线（Dashboard 指标两页、Login、NodeTaskDetail、404、ExecuteLogs 等已列 L3）——它们游离在 parity 守卫体系外，观感停留在各自建成年代。
- **对标**：五原则之「同一脚手架」；Stripe「headline → chart → table」动线（指标页直接适用）。
- **影响面**：7 页。
- **建议方向**：以 L3 页为**新语言试点位**（阶段 4 示例页优先覆盖指标页），定稿后反向补进 proposal-c 基线。

### G15 · 侧栏导航信息架构中度重排（D-2 已裁决 b）【信息架构域 · 代价 M】

- **证据**：侧栏 navSections 分组沿袭历史累积（阶段 0 已列 22 特性门控页跨 7+ 分组）；分组排序/图标语言未按「任务导向」审视过；无分组折叠。
- **对标**：CF「8 产品名项 → 5 任务导向区」重排；Grafana 消灭二级横栏；Kong 侧导航 L1/L2 层级研究。
- **影响面**：AppSidebar + 权限分组守卫（permissionGroups.source.test 需同步）。
- **建议方向**：维持壳结构（D-2 b），重排分组归属与排序、统一图标语言、加分组折叠。

## 2. 不做清单（既有裁决，本campaign不重报）

| 项 | 出处 |
|---|---|
| 巨文件/巨组件拆分（ansible_service / useClusterUtils 1479 行 / RelayGateways 等） | AGENTS #99⑤、#11 |
| 构建 chunk 告警、Monaco ts.worker 体积 | AGENTS #99③ |
| 模板层 ~474 处 any warn 专项清理 | AGENTS #27 |
| 存量 hex 全量批量替换专项 | AGENTS #101（G3 内按「触碰才改」顺带） |
| 卡片页「表格化」改造 | 本文档 G11 默认维持现状（除非阶段 4 翻案） |
| 后端 API/数据流/业务语义变更 | 启动提示词硬约束 3（G5 先纯前端聚合） |
| 技术栈更换/新组件库引入 | 启动提示词硬约束 2 |

## 3. 汇总表

| # | 差距 | 域 | 严重度 | 代价 | 批次归属建议（供阶段 5） |
|---|---|---|---|---|---|
| G1 | 排版音阶 + 中文字体回退 | 排版 | ★★★ | M | ① token 地基层 |
| G2 | 双主题 token 就绪 | 配色 | ★★★ | M | ① token 地基层 |
| G3 | z/间距/存量 hex 收口 | 配色 | ★★ | S-M | ①（顺带各批） |
| G6 | 数字排版三件套 | 排版 | ★★ | S | ①/② |
| G10 | 动效分级 token | 品牌 | ★★ | S | ① token 地基层 |
| G5 | 待发布聚合视图 | 逻辑 | ★★★ | M-L | ③ 功能层 |
| G4 | ⌘K 命令面板 | 逻辑 | ★★ | M | ③ 功能层 |
| G7 | 骨架屏体系 | 反馈 | ★★ | M | ② 组件层 |
| G9 | EmptyState 组件化 | 反馈 | ★ | S-M | ② 组件层 |
| G8 | 焦点环/键盘 | 反馈 | ★ | S-M | ② 组件层 |
| G13 | 长表单 TOC | 表单 | ★ | M | ③ 功能层 |
| G12 | 四页返正统一 | 逻辑 | ★★ | M-L | ④ 页面骨架层 |
| G14 | L3 无基线页重建 | 设计 | ★★ | S-M | ④ 页面骨架层（试点位） |
| G15 | 侧栏 IA 中度重排 | IA | ★ | M | ⑤ 收官层 |
| G11 | 卡片/表格边界 | 逻辑 | 裁决项 | — | 默认不做（见 §2） |

---

**停等点（阶段 3 门）**：请逐条批复 G1–G15（如「G1-G10、G12-G15 批准，G11 维持不做」或逐条改判）；批复后进入阶段 4 重构方案提案（2–3 方向 + 明确推荐 + 配色方案 + 示例页）。
