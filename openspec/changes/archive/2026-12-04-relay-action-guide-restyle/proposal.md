# Proposal

## Why

中继区域管理页的「初始化网关 / 下发配置 / 配置跳板转发，何时用哪个？」折叠块长期处于**无样式**状态（2026-12-04 用户实测报「这个部分缺失格式」）。根因不是样式没写，而是 CSS 选择器挂错了祖先：规则写成 `.relay-guide > summary` 与 `.relay-guide .guide-body`，而真实 DOM 是 `<details class="install-guide">` 位于 `.relay-guide-body` 内、与 `.relay-guide`（首行横幅）平级，两条规则都不匹配；`.install-guide` 壳本身只定义在 `views/ssl-page-shared.css`（SSL/CA 两页专用，本页未引入）。实测计算值：`details.install-guide` → border 0 / background 透明 / padding 0；`summary` → 14px、字重 400、正文色、无 padding、原生三角 marker 保留；三列 `grid-template-columns` 随同一批失效，卡片塌成竖排。

除格式外，内容也不足以回答标题承诺的问题：每列仅 3 条要点，缺前置条件、缺「不做会怎样」、缺作用范围（哪条腿）；「测试 / 查看配置」两个只读动作完全未提，而它们正是「不确定时先点哪个」的答案；展开后第一个块又用与首行**逐字相同**的标题重讲一遍定义。

设计提案与用户裁决见 `docs/ui/tmp/relay-action-guide-proposal.html`（三方案实渲染 + D1–D7 裁决点；用户 2026-12-04 全采纳建议项：方案 A / 纳入只读动作 / 默认收起 / 标题去「点击可收起」/ 一并修首行重复 / 同步设计基线 / 去 emoji 改线性图标）。

## What Changes

- **修复壳（P1）**：把 `.install-guide` 折叠壳（容器 / summary / 28px chevron / hover / `[open]` 旋转 / `.summary-hint`）从 `views/ssl-page-shared.css` 上移为 `src/style.css` 单点，SSL/CA 两页从全局继承（视觉零变化）；`RelayGateways.vue` 使用同一壳，删除本页那批挂错祖先的 `.relay-guide > summary` / `.relay-guide .guide-body` 规则。
- **去重（P4/D5）**：展开区移除与首行逐字重复的 `.relay-banner` 卡，改为「六步装机时间线（新建区域 → 初始化网关 → 挂接集群 →（需要时）配置跳板转发 → 下发配置 → 测试验证）+ 说明块」；首行链接文案「查看首次装机流程 →」改为「使用说明 →」。
- **说明块内容（方案 A，D2/D4）**：
  - 一行「一句话区分」：初始化 = 装服务骨架 / 下发 = 换节点名册 / 跳板转发 = 开 sshd 转发门；
  - 三张并列动作卡，每卡四问（何时用 / 它做什么 / 前置条件 / 不做会怎样），补上「已生效逐节点 sshd 白名单后节点增删需补一次跳板转发」「厂商 sshd 不支持多目标 PermitOpen 会降级为仅放行转发」等实测事实；
  - 「我现在该点哪个」决策表（8 条情况 → 动作）；
  - 三个只读动作（测试 / 全量体检、查看配置、查看凭据）单独一行并标「只读」；
  - 「症状 → 动作」表补全（连接被拒 / 403 / administratively prohibited / 清单缺组 / PermitOpen 降级）；
  - 术语定义（HTTP 腿、SSH 腿、节点白名单、8443 server 块、sshd 跳板放行、OpenResty 前缀）。
- **图标（D7）**：去 emoji（🚀 📦 🔑），改用 `StrokeIcon`（`server` / `upload` / `key`，13px 线稿）。
- **守卫**：新增源码守卫测试，钉死「选择器不得挂错祖先」「summary 不得含『点击可收起』」「不得回流 emoji」「壳规则只在 style.css」「首行标题不得在展开区重复」。
- **设计基线（D6）**：把该块补进 `docs/ui/Live-Artifact-5/proposal-c/relay-regions.html`（含展开区、说明块与对应 CSS），使其可被 parity 巡检覆盖。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

- `relay-gateways-ux-guidance`：重写「页面自解释说明卡」需求 —— 保留一行摘要横幅 + 折叠说明块的两级结构，明确说明块的四问卡 / 决策表 / 只读动作 / 症状表 / 术语定义，以及壳与开合可发现性、去重、图标形态。

## Impact

- 修改：`frontend/src/views/RelayGateways.vue`（模板说明区 + scoped 样式，删 `.relay-banner` 族与错挂选择器）、`frontend/src/style.css`（新增共享折叠壳块）、`frontend/src/views/ssl-page-shared.css`（移除已上移的壳规则）
- 新增：`frontend/src/views/__tests__/relayActionGuide.source.test.ts`（源码守卫）
- 设计基线：`docs/ui/Live-Artifact-5/proposal-c/relay-regions.html`（补展开区与说明块）
- 验证面：源码守卫 + 全量 vitest（波动判定 #58）+ `vue-tsc -b` + 真机展开态截图与计算样式核对（#82 五步法）+ SSL/CA 两页 shell 视觉未回归
- 不影响：后端零改动；`.relay-guide` 首行横幅交互与 `guideOpen` 状态；页面列表 / 拓扑视图 / 各动作弹窗
