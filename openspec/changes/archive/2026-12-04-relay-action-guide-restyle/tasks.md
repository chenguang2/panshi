# Tasks

## 1. 折叠壳上移为单点（design D2）

- [x] 1.1 `src/style.css` 新增「说明折叠壳」块：`.install-guide` / `> summary` / `::-webkit-details-marker` / `.chev`（28px 圆角浅底 + `[open]` 旋转 90°）/ `.summary-hint`，属性值照抄 `ssl-page-shared.css` 现值（含 hover 底色与 `transition`）
- [x] 1.2 `views/ssl-page-shared.css` 删除已上移的同名规则（含该文件内 `.install-guide > summary` 重复声明两次的历史重复），保留 `.guide-body` / `.p-*` / `.guide-step` 等内容样式
- [x] 1.3 CA 页（实际路由 `/ssl/ca`）安装指引展开态实测：summary 13px/600/`oklch(0.56 0.16 210)`/padding 11px 16px、chev 28px + accent 10% 底 + 6px 圆角、容器 surface 底 + 1px 边 + 8px 圆角、4 张平台卡 —— 与迁移前同值（截图 `/tmp/opencode/ca-guide-after.png`）

## 2. 本页说明区重写（design D1/D3/D4/D5/D6）

- [x] 2.1 首行横幅链接文案「查看首次装机流程 →」→「使用说明 →」
- [x] 2.2 展开区删除 `.relay-banner` 卡（重复标题），改为六步时间线 `.ra-steps`（第 4 步虚线 + 「SSH 腿被拒时才做」）
- [x] 2.3 `<details class="install-guide">`：summary 用定稿标题（无「点击可收起」）+ chev svg + `.summary-hint`「展开 / 收起」
- [x] 2.4 说明块内容按 D4 落位：一句话区分 / 三张四问卡（`StrokeIcon` server·upload·key）/ 决策表 8 条 / 只读动作 3 项 / 症状表 5 条 / 术语 6 条
- [x] 2.5 scoped 样式重写：删除错挂选择器（`.relay-guide > summary`、`.relay-guide .guide-body`）与 `.relay-banner*` / `.banner-steps` / `.bstep` / `.barrow` 死样式；新类统一 `ra-` 前缀（`ra-oneline` / `ra-cards` / `ra-card` / `ra-fld` / `ra-table` / `ra-ro` / `ra-steps` / `ra-step`）

## 3. 源码守卫（TDD 红先行，design D7）

- [x] 3.1 新建 `src/views/__tests__/relayActionGuide.source.test.ts`：六组断言（错挂选择器归零 / 壳规则只在 style.css / summary 无「点击可收起」且含 `class="chev"` / 无 🚀📦🔑 / 六锚点 + 只读标注 + 首行标题仅出现一次 / 设计基线含标志文案）；在当前（未改）代码上跑，**必红**并记录证据（实测 **11/11 全红**，选择器/壳单点/chev/「点击可收起」/emoji/StrokeIcon/六锚点/一句话/标题重复/链接文案/设计基线逐条命中）
- [x] 3.2 改动 2.x 后复跑守卫 **11/11 全绿**

## 4. 设计基线同步（design D8）

- [x] 4.1 `docs/ui/Live-Artifact-5/proposal-c/relay-regions.html` 补展开区：六步时间线 + 说明块（三卡 / 决策表 / 只读行 / 症状表 / 术语），CSS 与实现同值
- [x] 4.2 设计页 ↔ 实现页同数据目检：两侧 `.ra-cards` 均 `418px 418px 418px`、summary 13px/600/accent/padding 11px 16px 完全一致；区块总高 1646.5（设计）vs 1641.6（实现），差 5px 来自说明块末行术语换行，无结构差异（截图 `/tmp/opencode/design-guide.png` vs `/tmp/opencode/relay-after-body.png`）

## 5. 验证与收口

- [x] 5.1 `cd frontend && npx vue-tsc -b` EXIT 0
- [x] 5.2 `npx vitest run --maxWorkers=4`：3678/3680 → 3679/3680 → 3677/3680 三轮失败集逐轮轮换（UserList.pagination → 同一文件 → DnsQueryFormModal/RouteList.scoped/UpstreamList），全部隔离复跑全绿（8/8、57/57），定性环境波动（#58），无稳定回归
- [x] 5.3 真机验收（http://localhost:12345/relay-gateways）：展开横幅 → 展开说明块，`getComputedStyle` 实测：summary 13px/600/`oklch(0.56 0.16 210)`/padding 11px 16px、chev 28×28 + accent 10% 底 + 6px 圆角、原生 marker 已消除、卡片 3 列各 418px、6 步时间线 6/6、只读 3/3、表 2 张、术语 6/6、首行标题全页仅 1 次；折叠态链接「使用说明 →」、展开态「收起 ↑」、说明块默认收起（截图 `/tmp/opencode/relay-final-expanded.png`、`relay-after-body.png`）
- [x] 5.4 SSL/CA 两页回归目检：CA 页实测值与迁移前同值（见 1.3），`ServerCertList` 共用同一份 `ssl-page-shared.css` 且壳规则已上移，无同名残留（守卫断言全站仅 `style.css` 定义）
- [-] 5.5 待用户「commit」指令 `git diff --cached` 对照撰写提交信息；提交后复验（#316 lint-staged 重排风险）

## Workflow follow-up

- 归档（openspec archive + push）按用户指令执行，不在本任务内
