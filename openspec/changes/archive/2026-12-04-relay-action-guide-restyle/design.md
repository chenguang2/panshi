# Design

## Context

见 proposal.md。核心矛盾：本页说明块「没样式」不是 CSS 缺失，而是**选择器与 DOM 层级错位** + **壳样式被 scoped 锁在 SSL 页专用文件里**。因此本设计的第一决定不是「怎么画」，而是「壳放哪里才不会再次漂移」。

事实来源（已核对实现，不靠记忆）：`backend/app/services/relay_init.py`（init 写 `relay_8443.conf` + 当前白名单，`nginx -t` 后启动/reload）、`backend/ansible/relay_push.yml`（push 只写 `edge_targets.conf`，`nginx -t` 后 `nginx -s reload`，`relay_sshd_enabled: false` 故不碰 sshd）、`backend/ansible/relay_sshd.yml`（root 直连、备份 + `sshd -t`/`sshd -T` + 失败回滚 + 只 reload；不支持多目标 PermitOpen 时降级）、`backend/app/services/relay_push.py::_render_sshd`（PermitOpen 由该局**全部**节点渲染 → 节点增删后需重跑）。

## Goals / Non-Goals

- Goals：说明块恢复成与平台一致的卡片壳并可开合；内容能真正回答「何时用哪个」；同类漂移可被守卫拦住；设计基线可对照。
- Non-Goals：不动首行横幅的交互与 `guideOpen` 逻辑；不动列表 / 拓扑 / 各动作弹窗；不重写后端动作语义；不新增权限或开关。

## Decisions

### D1 布局：三卡四问 + 决策表（用户裁决 A）

三列卡（`repeat(3, 1fr)`，1312px 下每列约 420px）承载每个写动作的「一句话 / 何时用 / 它做什么 / 前置条件 / 不做会怎样」；随后是「我现在该点哪个」决策表、「只读动作」一行、「症状 → 动作」表。理由：三个动作是并列的三种写操作，卡片天然承载四问；「何时用哪个」本质是对号入座，表格比散文省脑力。B（单张大表）在 1312px 下六列中文反复折行；C（按场景三段）同一事实写两遍、后续易改一处漏一处。

### D2 折叠壳上移到 `style.css`（单点），SSL/CA 两页改为继承

`.install-guide` 的壳规则当前写在 `views/ssl-page-shared.css`（`<style scoped src>`，仅 CA / 服务器证书两页引入）。若 Relay 页也引入该文件，会拖进大量 SSL 专属规则且文件名语义不符；若在本页复制一份，则形成两份壳源码，正是 #78 / #88 反复警告的漂移源。

做法：把 `.install-guide` / `.install-guide > summary` / `::-webkit-details-marker` / `.chev` / `[open]` 旋转 / `.summary-hint` 整块迁入 `src/style.css`（全局，两页只此一份），并从 `ssl-page-shared.css` 删除同名规则（含该文件里 `.install-guide > summary` 重复声明两次的历史重复）。校验：SSL/CA 两页截图对比改动前后，壳的 padding/border/chevron 计算值必须一致。

`ssl-page-shared.css` 内的 `.guide-body`（两列）与 `.p-card` / `.p-head` / `.guide-step` 等是 CA 页专属内容样式，**不上移**。

### D3 展开区去重：删 `.relay-banner`，改六步时间线（用户裁决 D5）

首行 `.relay-guide` 与展开区 `.relay-banner` 标题逐字相同（P4）。展开区改为：

1. 六步时间线：① 新建区域 ② 初始化网关 ③ 挂接集群 ④ 配置跳板转发（虚线，需要时）⑤ 下发配置 ⑥ 测试验证；
2. 说明块（`details.install-guide`，默认收起）。

`relay-banner` 里「两条腿」的解释并未丢失 —— 它进入说明块的术语定义区（更细：写明哪类操作走哪条腿）。随之删除本页 scoped 样式中的 `.relay-banner*` / `.banner-steps` / `.bstep` / `.barrow` 族（无其它消费方，已 grep 确认仅本页使用）。

首行链接文案「查看首次装机流程 →」改为「使用说明 →」（因为展开后内容是「步骤 + 参考手册」，不只是装机流程）。

### D4 文案与结构（事实逐条对实现核对）

- **一句话区分**：初始化 = 装服务骨架；下发 = 换节点名册；跳板转发 = 开 sshd 转发门。
- **初始化网关**：新网关机首次接入 / 重装或换 OpenResty / 改了区域登记的 HTTP 腿端口（监听随之变化）或换了网关机；向该局**全部**网关机写 8443 监听与反代并带当前白名单，`nginx -t` 通过后启动或 reload，整文件覆盖、可反复执行；前置 = OpenResty 前缀 + 网关机 SSH 可达 + 清单组存在；不做 → 8443 无监听，该区域发布 / 删除 / 连接测试 / Edge 导入一起连不上。
- **下发配置**：挂接/换绑后、节点增删启停后、报 403 时；全量替换白名单并 `nginx -s reload`，不装骨架不碰 sshd；白名单只含**启用**节点，清空需二次确认；不做 → 新节点 403、已下线节点仍在名册。
- **配置跳板转发**：`administratively prohibited` 时 / 首启跳板且 sshd 禁转发 / **已生效逐节点白名单后节点增删**；root 直连写 drop-in（允许转发 + 仅放行本局节点 SSH 端口），备份 → `sshd -t` → `sshd -T` → 失败回滚 → 只 reload；厂商不支持多目标 PermitOpen 时降级为仅放行转发；不做 → SSH 类操作全失败而 HTTP 腿正常（即「发布能用、装机不能用」）。
- **只读动作**：测试 / 全量体检（TCP 探 8443、跳板、抽样节点两腿，只刷健康列）、查看配置（只读预览三个待写文件）、查看凭据（读登记口令并写审计）。
- **决策表** 8 条与 **症状表** 5 条照提案页定稿文案（含「清单缺组 → 重新保存区域」「PermitOpen 降级属正常」）。
- **术语定义**：HTTP 腿 / SSH 腿 / 节点白名单 / 8443 server 块 / sshd 跳板放行 / OpenResty 前缀。
- **标题**：「三个『写网关机』动作：初始化网关 / 下发配置 / 配置跳板转发 —— 何时用哪个？」，删除「（点击可收起）」；开合可发现性由 28px chevron 承担（同 CA 页 `ca-install-guide-restyle` D8 范式）。

### D5 图标：去 emoji，改 `StrokeIcon`

`StrokeIcon` 已有 `server` / `upload` / `key` 三个线稿图标，正好对三个动作；13px、`currentColor`、`--accent`。卡头右侧保留「写服务骨架 / 写白名单 / 写 sshd」定位短语。

### D6 类名隔离：本页新类一律 `ra-` 前缀

`RelayGateways.vue` 现有 `.guide-body` / `.guide-col` / `.guide-symptom` 与 CA 页同名类**不同作用域**（本页 scoped），但同名会让后续维护误以为共享。新结构统一用 `ra-`（relay action）前缀：`.ra-oneline`、`.ra-cards`、`.ra-card`、`.ra-fld`、`.ra-table`、`.ra-ro`、`.ra-steps`、`.ra-step`；旧类随模板重写一并消失。

### D7 守卫：源码层钉死五个回归面

新增 `src/views/__tests__/relayActionGuide.source.test.ts`（源码扫描范式同 `clusterNodesFullFetch` / `modalShellUnification`）：

1. `RelayGateways.vue` 不得出现 `.relay-guide > summary` 或 `.relay-guide .guide-body`（P1 精确回归钉死）；
2. `.install-guide` 壳规则定义只允许在 `src/style.css`（`ssl-page-shared.css` 与视图文件不得再定义）；
3. 说明块 summary 文本不得含「点击可收起 / 点击可展开」，且模板必须含 `class="chev"` 的 svg；
4. 模板不得含 🚀 / 📦 / 🔑；
5. 说明块必须含六个锚点（三个写动作标题 + 测试 / 全量体检、查看配置、症状 → 动作）与「只读」标注；首行标题文案在模板中只出现一次（P4 去重钉死）；
6. 设计基线 `docs/ui/Live-Artifact-5/proposal-c/relay-regions.html` 必须含该说明块标志文案（D6 同步钉死）。

### D8 设计基线同步

在 `proposal-c/relay-regions.html` 的 `relay-guide` 之后补展开区结构（六步时间线 + 说明块 + 三卡 + 决策表）与对应 CSS（`theme.css` 不含壳规则时在页面内补，保持与实现同值：28px chev、11/12/13px 字号、`--accent`/`--muted`/`--danger` 语义）。这样下一轮 parity 有对照、且有意新增的控件不会在巡检时被当成多余元素（#82 推论）。

## Risks / Trade-offs

- [壳上移影响 SSL/CA 两页] → 声明逐字迁移（同一批属性值），改动前后各截一张 CA 页安装指引展开态对比；两页组件测试与全量 vitest 兜底。
- [scoped 与全局同名规则并存导致「看起来没变」] → 迁移是「移到 + 删源」，守卫 #2 钉死不得双份。
- [内容变长推低首屏] → 说明块默认收起；展开区只多一条紧凑时间线（约 70px）。
- [文案与真实行为漂移] → D4 每条事实都标注了对应实现文件；新增动作时必须回到 `relay_init/relay_push/relay_sshd` 复核（写入守卫注释）。
- [真机验收盲区 #51] → 验收必须在真实页面截图 + 计算样式核对（不只看组件/源码断言）。

## Migration Plan

单提交整体可 revert。实施顺序：1 壳上移（CSS）→ 2 模板重写 + scoped 样式 → 3 守卫（TDD 红先行）→ 4 设计基线同步 → 5 全量验证 + 真机目检 → 按用户指令提交与归档。
