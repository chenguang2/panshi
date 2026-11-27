# backup-dr-page-restyle · parity 验证记录（2026-11-27）

## 方法（五步法，tasks 7.3）

- 视口 1600×1000 双侧：设计页 `file:///home/qcg/panshi/docs/ui/Live-Artifact-5/proposal-c/backup-dr.html`
  vs 实现 `http://localhost:12345/backup-management`（admin 登录，真机后端为常驻服务 12344/12345，未启停）。
- 脚本 `parity-measure.mjs`：对同批元素取 `getComputedStyle` + `getBoundingClientRect`，
  盒宽高差 >2.5px 或样式值不同即记差异；实现页三 pane 为 v-show 隐藏态，盒量测在对应 tab 活动时进行。
- 量测域：页头徽标 / bk-tabs 条带 / bk-tabbar 动作区 / 四格统计 / 位置表 / 策略表单 / 历史 chips 行 /
  历史表 / ListPager / 样张态选择器。报告见 `parity-report.txt`，截图 `design-full.png`、
  `impl-{targets,policy,history,drawer,wizard-step1,wizard-step2}.png`。

## 首轮差异 → 修正（已全部落地）

| 差异 | 根因 | 修法 |
|---|---|---|
| 位置/历史表头高 55 vs 设计 35 | antd thead 默认 16px 内距 + 14px 字号 | 两表 `:deep` 表头 padding 9px 12px、字号 11px、muted、底 1px 边（theme `.l5-table thead th` 同值）；表体 td 10px 12px |
| 立即备份按钮窄 18px | 设计 primary 含 rotate 图标，实现缺 | 补 `StrokeIcon name="rotate" :size="12"` |
| bk-tabn 盒高 16 vs 12 | 继承行高 | `.bk-tabn { line-height: 1 }` |
| bk-stats 下间距 | 设计 margin-bottom 12 | `.bk-stats { margin-bottom: 12px }`；hints 改 margin-bottom 10（去 margin-top） |
| 触发下拉宽 auto vs 120 | 未声明宽 | `.dbb-hist-filter { width: 120px }` |
| 设计页 chips 行「状态」标签 14px/fg | 设计页 `.bk-chipbar` 不带 `.l5-chiprow` 祖先，theme 的 `.l5-chiprow .chiprow-label`（11px muted）未命中 | **设计页回填**：`backup-dr.html` 本页样式补 `.bk-chipbar .chiprow-label`（11px/600/muted/.04em，与全站 chips 行单点 style.css 同口径） |

## 终轮量测结论（`parity-report.txt`）

统计条/bk-tabs/tab 动作区/表单栅格/策略说明框/chips 行/触发下拉/清理按钮/op-btn/op-pub/pill 解剖/
l5-pager 全部与设计值一致（样式与盒宽高差 ≤2.5px 或完全相等）。

## 残余项清单（现象 / 根因 / 接受理由）

1. **页头 h1 盒宽不同**（设计 528 / 实现 103）：设计页把 `ph-inline` 徽标内嵌在 `<h1>` 内，实现走
   `PageHeader` `#stats` 槽（与既有 14 个 parity 通过页同构）。接受理由：PageHeader 共享解剖不在本变更
   写范围内，徽标形态本身（ph-lite/lite-accent/lite-bad）两侧已一致。
2. **样张态 5 项缺失**（bk-hint-warn / bk-row-disabled / bk-run-hint / bk-errbar / bk-dirty）：真机当前
   数据无「推送异常位置 / 停用位置 / 备份运行中 / last_error / 未保存修改」，DOM 不渲染属既有 v-if 行为；
   形态已由源码守卫（mockupParity bk-①④、DbBackupCard.source）钉住，ux/dr 单测覆盖交互。
3. **数据驱动盒宽差**（bk-hwhen / f-count / pill / bk-pkgname / bk-blocked）：两侧展示的数据内容不同
   （真实库 vs 样张文案），非样式差异；pill 一项为设计取 `pill-warn` 样张、实现取到首枚真实 `pill`（成功
   态）所致，胶囊几何（20px 高 / padding / 字号）两侧相等。
4. **grid-table 竖向分隔线**：任务契约 3.1/5.2 明确挂全站 `grid-table`（含列间 1px 竖线），设计页
   `.l5-table` 为纯横线。接受理由：grid-table 是列个性化/表头解剖的载体（#79），视觉差异为已知口径，
   列表页同款。
5. **错误横幅展开态 pre 颜色**：实现沿用既有 `dbb-error-detail`（warning 色系）——设计样张 pre 为 warning
   色一致；量测两侧均未触发展开态（样张态），以样式表比对确认 token 一致。

## 设计页回填清单（backup-dr.html）

- `.bk-chipbar .chiprow-label` 补 11px/600/muted/.04em（对齐全站 chips 行标签口径，原页面未命中
  theme 的 `.l5-chiprow .chiprow-label` 而回退浏览器默认 14px）。

## 实现口径裁决记录（非差异，防止后续误报）

- 健康点类名保留既有 `ok/fail/none`（测试面 + H5 语义），视觉走设计 token；`bk-hdot` 类并挂供设计溯源。
- 状态胶囊经 `statusPillClass`（pill-run/pill-warn/pill-stop/pill-unknown）替代自绘 badge；「定时调度」格
  与「备份进行中」维持 badge 语义（与设计样张 `.badge badge-success` 一致）。
- 恢复向导步骤标签按设计改为「备份来源 / 选择并校验备份包 / 确认与执行」；弹窗顶部的「容灾恢复向导」
  标题行按设计解剖移除（步骤条自述结构），BackupManagement 深链用例改断言 `.bk-wsteps` + 步骤文案；
  右上角保留 × 关闭（requestClose 行为零改动），`BackupManagement.test` 断言已同步反转。
- 状态 chips 计数窗口 = 挂载期 `loadFilteredHistory()`（FILTER_PAGE_REQUEST=100 分页补齐至
  FILTER_FETCH_LIMIT=200），激活筛选复用同池不重发（相关调用计数断言已按此反转）；「全部」chip 计数 =
  池长，未就绪时不渲染计数（不冒充全量，披露行「仅筛选最近 200 条」常驻）。
- 手输来源卡按设计改两列 `bk-src-grid`；卡内交互字段保留（未选卡降透明 + 不可交互语义不变）。
