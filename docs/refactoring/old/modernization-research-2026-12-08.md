# 磐石 Gateway 全站现代化重构 · 阶段 1 外部调研 + 阶段 2 归纳（2026-12-08）

> 调研对象 13 个系统：A 类 API/网关控制台 4 + B 类现代 admin 框架 4 + C 类设计标杆 5（含 Grafana 附加样本）。
> 每系统按统一九维评估，结论均带来源链接；§4 为归纳（趋势/反模式/五原则）。
> **停等点**：归纳口径待确认，确认后进入阶段 3 差距分析。本阶段未改任何业务代码。

---

## 1. 逐系统卡片

### A 类 · API / 网关管理控制台

#### A1. Kong Konnect（Vue SPA + Kongponents 设计系统）

一句话定位：**微前端 + 独立 token/组件/图标三库**的网关 SaaS，靠 Style Dictionary + lint 强制 token 纪律完成整体换肤。

- 优点：① 专门的侧导航重设计课题（L1/L2 层级、可折叠、面包屑路径清晰）② 设计 token 用 Style Dictionary 单库管理，Stylelint/ESLint 插件**自动拦截**违规 token 用法 ③ 组件/图标/token 分库，换肤无停机 ④ Figma 与代码组件 1:1 对齐
- 缺点：① 曾因无统一愿景出现「同页两个下拉两种长相」的碎片化（v8 组件库 Frankenstein 教训）② 纯英文无中文本地化 ③ 设计系统重建耗时数年（组织成本高）
- 来源：https://konghq.com/blog/engineering/lessons-learned-implementing-a-design-system · https://www.jackie-jiang.com/side-navigation-redesign

#### A2. APISIX Dashboard（2026-12 全量重建版）

一句话定位：从「臃肿的 Ant Design Pro 2.x」回归轻量，2026-12 以 **antd（表格/布局）+ Mantine（弹窗/表单）双库分工 + zod + Monaco** 重建，长表单带 TOC 侧栏。

- 优点：① 长表单解剖 = FormSection 分组字段集 + **右侧 sticky TOC 导航**（scroll-spy 定位，字段集嵌套深度标记）② 表单「Source / Changes」双 Tab：**边填表边看生成文件与 diff** ③ react-hook-form + zod schema 校验 ④ 定位收窄（单集群、不做用户体系、不做内置监控），砍掉 2.x 的包袱 ⑤ i18next 中文可用
- 缺点：① antd + Mantine 双 UI 库并存（有分工纪律但认知成本仍在）② 视觉个性弱（接近 antd 默认观感）③ 刚重建（2026-12），生态与文档尚薄
- 来源：https://apisix.apache.org/docs/apisix/dashboard/ · https://github.com/apache/apisix-dashboard/pull/3516 · https://deepwiki.com/apache/apisix-dashboard/3-ui-components · https://github.com/apache/apisix-dashboard/issues/2981

#### A3. Traefik Hub Administration UI（GitOps 优先的网关控制台）

一句话定位：**UI 只做「提议变更」不做直写**——每处编辑走 pending changes → diff 审阅 → GitHub PR，资源带所有权只读标记。

- 优点：① 变更管理 UX 标杆：Pending changes 页聚合全部改动、Source/Changes 双 Tab、提交即开 PR 草稿 ② GitOps 创建的资源在 UI 中**只读并带所有权标识**，防止「下次 reconcile 冲掉 UI 改动」 ③ Overview 页一屏看清路由/入口点/特性开关 ④ Analytics 未启用时每页有明确空态文案而非空白
- 缺点：① 无 GitOps 时只读（强观点：写入全走代码审查，运维不友好）② 英文 only ③ 视觉语言普通（文档向，无独立设计系统资产公开）
- 来源：https://doc.traefik.io/traefik-hub/ai-gateway/administration-ui · https://doc.traefik.io/traefik-hub/ai-gateway/administration-ui/gitops · https://doc.traefik.io/traefik-hub/dashboard

#### A4. Cloudflare Dashboard（Kumo 设计系统）

一句话定位：**语义 token + light-dark() CSS 函数**驱动的一体化控制台，2023–2026 完成导航统一与「面向对象（OOUX）」重构，表格全站统一组件。

- 优点：① token 架构标杆：primitive 值与 semantic 角色（text/surface/action）分离，每主题只覆写差异值；Figma variables 版本化导出 CSS custom properties ② Kumo 库用 CSS `light-dark()` 映射语义 token，**组件内零硬编码色值**，主题切换在底层生效 ③ 安全控制台信息架构重整：8 个产品名导航项 → 5 个任务导向区（Overview/Analytics/Assets/Rules/Settings），86% 切换用户不回退 ④ 「dense but not crowded」的侧栏准则：小字号+清晰分组+简单分隔线，激活行靠填充/描边/对比而非大声颜色 ⑤ 表格全站同一组件（「Tables are table stakes」）
- 缺点：① 迁移期双文档（新旧 Tab 并存）成本高 ② 强绑定自有 Kumo 库（React），不可移植 ③ 英文 only
- 来源：https://jennydee.design/?study=design-systems · https://blog.cloudflare.com/zero-trust-navigation/ · https://www.nickreeddesigns.net/work/zero-trust-redesign · https://danielbportfolio.com/case-study-1 · https://developers.cloudflare.com/changelog/post/2026-10-12-unified-dashboard-navigation/

### B 类 · 现代 admin 框架 / 模板

#### B1. Ant Design Pro v6（2026-04 发布）

一句话定位：antd 6 + React 19 + **Tailwind v4 + antd-style + CSS 变量主题**，ProLayout（side/top/mix）+ ProTable（内建搜索表单/列配置持久化）+ PageContainer 页头规范。

- 优点：① ProTable 把「搜索表单 + 表格 + 列配置持久化（persistenceKey localStorage）+ 分页」收进一个组件契约 ② PageContainer 统一「页标题 + 描述 + 内容」页头 ③ v6 样式层现代化：CSS 变量主题 + 三种样式方案共存纪律（Tailwind 布局 / CSS Modules 组件 / antd-style 消费 token）④ SettingDrawer 实时换肤 ⑤ 中文母语级
- 缺点：① React 技术栈（与本项目不同构）② umi 学习曲线与构建速度历史包袱 ③ 组件抽象层厚（ProComponents 黑盒），深度定制要绕
- 来源：https://github.com/ant-design/ant-design-pro/releases/tag/v6.0.0 · https://deepwiki.com/ant-design/ant-design-pro/1.3-technology-stack

#### B2. Arco Design Pro（Vue3 + TS + Pinia）

一句话定位：字节系 Vue3 中后台方案，**DesignLab 主题平台 + 一键暗色**，16+ 页面模板。

- 优点：① 主题市场/配置平台（DesignLab）——主题作为可分发资产 ② 一键暗色切换 ③ 路由级权限模型（requiredPermissions + oneOfPerm）④ Vue3 + Pinia 与本项目同栈参照价值高
- 缺点：① 中文文档维护弱于 antd 系 ② 模板语言仍是 2022 世代的中规中矩观感，个性弱 ③ 社区活跃度下降
- 来源：https://pro.arco.design/ · https://github.com/arco-design/arco-design-pro-vue

#### B3. TDesign Starter（腾讯）

一句话定位：把「尺寸/行高/阴影」全部刻度化的 token 纪律样本——**line-height = 字号 + 8**、组件尺寸六级、阴影按组件类别分三档。

- 优点：① token 刻度系统完整成文（size-1..16、comp-size-xxx 系列）② 阴影按「组件 hover / 下拉 / 警示弹窗」三档语义分配 ③ 暗黑模式 + 主题色自定义 + 多布局 ④ 轻量、上手快
- 缺点：① 视觉保守、品牌感弱（「简洁」与「平淡」一线之隔）② 星数/社区规模小（800+）③ 表格模板较基础
- 来源：https://tdesign.tencent.com/starter/react/ · https://github.com/Tencent/tdesign-vue-next-starter

#### B4. shadcn/ui admin 生态（shadcn-admin / Circle / Kivo / Northstar）

一句话定位：Tailwind v4 + **OKLCH CSS 变量单文件主题**（明/暗 + 多品牌 accent 预设）+ cmdk ⌘K 命令面板 + TanStack Table 的「安静 Linear 风」admin 生态。

- 优点：① 主题 = 一个 globals.css（OKLCH），明暗 + 6 品牌预设即换即用——与本项目 accent 预设机制同构，验证了路线正确性 ② 「quiet Linear-like」准则成文：stone 画布 + 白瓷片 + **单一 accent** + ink 按钮 ③ cmdk 全局命令面板 / ⌘K 搜索成为 admin 标配 ④ 设计 token 文档化在单一 design-system 文件 ⑤ 全端响应式逐页双主题验证
- 缺点：① React 栈 ② 多为商用模板（设计资产不可直接引用）③ 「Linear 风」同质化，品牌区分度趋同
- 来源：https://shadcnadmin.com/nextjs-project-management-dashboard-kivo · https://shadcn.io/template/ln-dev7-circle · https://shiptemplates.com/templates/northstar-nextjs-saas-dashboard-ui-kit

### C 类 · 设计标杆 SaaS 控制台

#### C1. Linear（2024 全量重设计）

一句话定位：**3 个输入生成整套主题**（base/accent/contrast，LCH 空间）+ 透明度做层级 + 「密度即特性」的效率工具美学天花板。

- 优点：① 主题变量从 98 个手调收敛为 3 输入自动生成（LCH 感知均匀 → 任意基色出和谐主题，contrast 变量直接服务无障碍高对比）② elevation/hover 全部用黑白透明度叠加，任意主题通用 ③ 双字重排版：Inter Display 标题 + Inter 正文（同一族两 cut）④ 「interaction density, not visual density」——视觉克制但每个元素对 hover/焦点/键盘全响应 ⑤ 动效安静且短，不阻塞下一次按键
- 缺点：① 深色优先观感对运维后台的「房间亮度」适应成本 ② 观点极强（少配置），与平台型产品的可配置需求冲突 ③ 无中文
- 来源：https://linear.app/now/how-we-redesigned-the-linear-ui · https://mantlr.com/blog/stripe-linear-vercel-premium-ui · https://frontenddesignbasics.vercel.app/examples?view=systems

#### C2. Vercel（Geist 设计系统）

一句话定位：**单色设计（color only for meaning）+ 意图编码的 10 级色阶**（100 默认底 → 1000 主文本，每级绑定用途）的极简控制台。

- 优点：① 色阶每级绑定意图（100 默认底/200 hover 底/400 默认描边/900 次要文本/1000 主文本）——token 自带用法说明书 ② 「surface 是挣来的」：默认一张画布，**间距/对齐/字重优先于描边和卡片；禁止嵌套面板、禁止万物包卡片** ③ 动效分级 150/200/300ms，多数交互 0ms 最干脆 ④ gray-alpha 半透明 token 分层叠任何底 ⑤ hard-reject 清单：装饰渐变/玻璃/彩色侧栏/假深度
- 缺点：① 极简单色对运维产品的状态密度场景偏冷（状态色要自己补语义系统）② 英文 only ③ Geist 组件是 React 私有库
- 来源：https://vercel.com/geist/introduction · https://vercel.com/geist/colors · https://vercel.com/design · https://dev.to/tene/vercel-designmd-4nbl

#### C3. Stripe Dashboard（商户控制台）

一句话定位：**信息层级解决「密数字」**——headline 数字 → 图表 → 密表格的三段视线动线 + tabular figures + 状态胶囊的数据表格金标准。

- 优点：① 「headline → chart → table」固定动线，密表格永不首屏 ② 数字排版纪律：右对齐 + tabular figures + 小数点跨行对齐 + 货币符号缩小 ③ 状态用**胶囊**（色底 + 深色字）而非圆点/裸文本，长列表可扫读 ④ 新行「淡入渐隐 1.5s」的 arrival 提示；逐组件骨架屏；空态 = 小插图 + 一句话 + CTA ⑤ 暗色模式靠完整 token/主题架构 + WCAG 对比度自动生成色 token——theming 是架构不是事后反色
- 缺点：① 迁移历时 2 年（设计系统升级 100% 迁移的工程量实证）② 历史上不响应式/不可主题化即是「不迁移的债」的活教材 ③ 英文 only
- 来源：https://mattstromawn.com/projects/stripe-dashboard/ · https://github.com/Stranglehold/Exocortex/blob/main/docs/ui_references/beyond_css/application_sites.md · https://adminlte.io/blog/saas-dashboard-design-examples/

#### C4. Supabase Studio（开发者控制台）

一句话定位：**深色优先 + 单一品牌绿只用于 CTA** + 「同一页面脚手架学一次到处用」的复杂异构工具整合样本。

- 优点：① wayfinding 标杆：异构工具（库表/认证/存储/SQL）统一为同一页脚手架（header/tabs/table），学一页会全站 ② 品牌色纪律成文：「use brand green only for CTA」，近年持续减绿 ③ 美学原则成文：timelessness（反潮流）/ less is more ④ 设计系统文档分级 Table / Data Table / Data Grid 三档表格模式（按虚拟化/列宽/编辑需求选型）⑤ 深浅双主题 + system 跟随
- 缺点：① 深色默认对国内企业内网运维习惯偏门 ② 设计系统文档公开但组件库与 Studio 耦合 ③ 英文 only
- 来源：https://supabase.com/blog/how-design-works-at-supabase · https://supabase.com/design-system/docs/ui-patterns/tables · https://supabase.com/design-system/docs/theming

#### C5.（附加）Grafana 2026-10 视觉刷新

一句话定位：**「视觉刷新 ≠ 重设计」的分阶段方法论样本**——一期只换色板/排版/圆角/描边，不改组件 API、不改 UX 流、插件自动继承；同期收敛双横栏导航为「单顶栏 + 页内侧工具栏」。

- 优点：① phase 1 明确不做交互流变更（零破坏），可整体回退 ② 新色系：更深更有态度的灰阶 + 品牌橙**克制使用**；暗色模式下主按钮用实心白（反常规但可读性优先）③ 排版从「只用字号分层」改为字重+字号混合音阶 ④ 圆角加大 + 浮层细描边做层级分离 ⑤ 导航收敛方向与趋势一致（消灭二级横栏）
- 缺点：① 长期双主题并存过渡期 ② 视觉个性（橙）与数据可视化语义冲突需纪律 ③ 英文 only
- 来源：https://grafana.com/whats-new/2026-10-26-grafana-visual-ui-refresh/ · https://github.com/grafana/grafana/issues/113993

## 2. 九维对比矩阵

评级：● 强 / ◐ 中 / ○ 弱或缺失；「标杆」= 该维度最值得抄的 1–2 家。

| 维度 | Kong | APISIX | Traefik | CF | antdPro | Arco | TDesign | shadcn | Linear | Geist | Stripe | Supabase | Grafana | 标杆 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ①信息架构与导航 | ● | ◐ | ◐ | ● | ● | ◐ | ◐ | ● | ● | ◐ | ◐ | ● | ● | CF（任务导向导航收敛）/ Supabase（脚手架统一） |
| ②配色与主题 | ● | ◐ | ◐ | ● | ● | ● | ● | ● | ●● | ●● | ● | ● | ● | Linear（3 输入生成）/ Geist（意图色阶）/ CF（light-dark 语义 token） |
| ③密度与排版 | ◐ | ◐ | ◐ | ● | ◐ | ◐ | ● | ● | ●● | ● | ●● | ● | ● | Stripe（数字排版）/ Linear（密度即特性） |
| ④列表与表格交互 | ◐ | ◐ | ◐ | ● | ●● | ◐ | ◐ | ● | ● | ◐ | ●● | ●● | ◐ | Stripe/Supabase（表格金标准）/ antd（列配置持久化契约） |
| ⑤表单与编辑器 | ◐ | ●● | ● | ◐ | ● | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | ● | ● | APISIX（FormTOC + Source/Changes 双 Tab + zod）/ Traefik（变更审阅流） |
| ⑥状态与反馈 | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | ● | ● | ●● | ● | ◐ | Stripe（胶囊/骨架/淡入）/ Geist（动效分级） |
| ⑦卡片vs表格与分组 | ◐ | ◐ | ◐ | ● | ● | ◐ | ◐ | ● | ● | ◐ | ● | ● | ◐ | 趋势 = 表格回归主角、卡片只做概览；Linear（list/board/split 视图族） |
| ⑧品牌个性 | ◐ | ◐ | ◐ | ● | ◐ | ◐ | ◐ | ◐ | ●● | ● | ● | ● | ● | Linear/Geist/Stripe（克制而一致）；antd 系（通用脸） |
| ⑨中文本地化 | ○ | ● | ○ | ○ | ●● | ●● | ●● | ○ | ○ | ○ | ○ | ○ | ○ | antd/Arco/TDesign（母语级）——**全部海外标杆均无中文**，本地化必须自持 |

## 3. 阶段 2 归纳

### 3.1 共性趋势（10 条）

1. **单色基底 + 单一品牌色，色只表达状态与意义**——Geist「design in monochrome」、Linear 单 lavender 仅用于焦点环与主 CTA、Supabase「brand green only for CTA」、Grafana 品牌橙克制化、Cloudflare 中性侧栏「激活行靠填充/对比而非大声颜色」。
2. **主题 = 少输入生成，token 意图化**——Linear 98 变量 → 3 输入（base/accent/contrast）LCH 自动生成；Geist 10 级色阶每级绑定用途；Cloudflare primitive/semantic 分层 + `light-dark()`；Northstar OKLCH 单文件多预设；Kong Style Dictionary + lint 自动拦截违规。
3. **密度是交互密度，不是视觉密度**——视觉上更安静（描边/阴影/装饰退场），交互上全响应（hover/焦点/键盘/上下文）；「quiet chrome, high density」是 2026 公认趋势（Linear/Mantlr/趋势文）。
4. **卡片是例外不是默认**——Geist「surface 是挣来的：先间距/对齐/字重，后描边；禁万物包卡片、禁嵌套面板」；趋势文「chart-heavy dashboard 时代退场」。
5. **表格回归主角**——Stripe「table is the truth」、Supabase 三档表格模式、Cloudflare 全站统一表格组件、trend 文「tables reclaim the throne」；状态一律**胶囊**（色底+深字）可扫读。
6. **数字排版纪律**——Stripe：右对齐 + tabular figures + 小数点对齐 + 货币符号缩小 + headline 数字收紧字距；表格 13px/正文 14px。
7. **变更审阅是一等公民**（对「保存≠发布」平台尤其关键）——Traefik pending changes 聚合 + diff + PR 流；APISIX 表单内嵌 Source/Changes 双 Tab；Traefik 资源所有权只读标记防 reconcile 冲突。
8. **长表单 = 分组字段集 + TOC 导航**——APISIX FormSection + sticky TOC + 嵌套深度标记；Monaco 只做代码/JSON 输入单点。
9. **导航收敛 + 脚手架一致**——消灭二级横栏（Grafana epic）、任务导向而非产品名导向的导航重排（CF 8→5）、同构页脚手架学一次用 everywhere（Supabase）。
10. **分阶段迁移方法论**——Grafana「视觉刷新 ≠ 重设计，一期零 API 变更可整体回退」；CF opt-in 切换（86% 不回退）+ 新旧文档 Tab 并存；Stripe 两年 100% 迁移靠模板与迁移路径——**大重构必须可分段、可回退、可并存**。

### 3.2 反模式清单（要避免）

1. 万物包卡片 / 嵌套面板 / 卡中卡（Geist hard-reject；本项目 #93 曾专门处理 scope-card 卡中卡）。
2. 状态只用颜色编码、无图标/文字配对（Geist don't）。
3. 把「信息密度」做成「视觉密度」：KPI 墙、五张装饰图表、什么都高亮（趋势文点名批判）。
4. 装饰渐变 / 玻璃拟态 / 彩色侧栏 / 假深度阴影（Geist hard-reject 清单）。
5. 双横栏导航、二级 navbar（Grafana 正在移除的对象）。
6. 组件/图标/token 混在一个库里无纪律（Kong v8 Frankenstein 教训——反例警示）。
7. 无迁移策略的硬切换（Stripe/CF 教训的反面）。
8. 「可视化布局配置」堆功能（APISIX 2.x 臃肿教训：定位不清的功能膨胀拖死同步与维护）。

### 3.3 「API 后台管理调性」五原则（归纳结论）

1. **配置即数据**：表格是主界面，图表只做趋势摘要；数字排版（右对齐/tabular figures/状态胶囊）是第一公民。
2. **一切差异可预览**：保存 ≠ 发布的平台，变更必须有「聚合待发布 → diff 预览 → 审阅 → 发布」链路；资源归属/所有权要有可见标记。
3. **语义 token 单点，主题少输入生成**：色阶绑定意图；明暗双主题由同一套语义变量驱动；品牌色只做 CTA 与焦点。
4. **密度 = 交互密度**：紧凑行高 + 全响应交互 + 视觉装饰退场；卡片/描边是挣来的，不是默认。
5. **同一脚手架学一次用 everywhere**：页头（标题/统计/动作分区）/ 工具条 / 状态行 / 表格 / 空态五件套全域同构；新页面 = 复制契约，不是自由创作。

---

**停等点（阶段 2 门）**：以上归纳口径（10 趋势 / 8 反模式 / 5 原则）请确认；确认后进入阶段 3 差距分析（G1..Gn 编号清单）。
