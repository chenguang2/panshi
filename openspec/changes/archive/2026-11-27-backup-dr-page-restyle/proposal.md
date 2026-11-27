# Proposal

## Why

备份与容灾页是「页面美化（proposal-c 控制台语言）」批次里尚未改版的系统管理页。功能已齐（备份位置 CRUD + 行级测试、全局策略表单、备份历史筛选/展开/清理、立即备份、容灾恢复向导），但呈现层仍是旧语言：`.card` 外壳 + antd `a-tabs` 页签、位置表为自绘 `grid` 表（无 `#` 序号列、文本按钮操作、无 grid-table 解剖）、策略表单为散排 form-row、历史区用两个下拉筛选（状态筛选违反 #85「状态 = chips」全站统一形态）、`a-table` 内置分页、状态用自绘 badge 而非全站语义胶囊、操作入口散落。设计基线 = `docs/ui/Live-Artifact-5/proposal-c/backup-dr.html`（2026-11-27 生成，用户已批准）。

## What Changes

- **工作台外壳**：`.card` + `a-tabs` → 单张 `l5-card` 工作台 + 页面私有 `bk-tabs` 条带（备份位置 / 策略与保留 / 备份历史〔含最近失败红点〕）+ `bk-tabbar` 动作区（左侧 zone-hint、右侧 spacer + 刷新 `tool-btn` + 「恢复数据…」危险描边 + 「立即备份」primary）；三 pane 用 `v-show` 保活（等价原 a-tabs pane 不销毁语义，Tab 状态不进 URL 不变）。
- **页头统计徽标**：`BackupManagement.vue` 接 `PageStatBadges` 两枚——首枚「N 个备份位置」（accent）、第二枚「K 个位置推送异常」（bad，按最近推送结果统计；无异常不渲染第二枚）；设计页 `ph-inline` 与实现一一对应。
- **备份位置表**：挂全站 `grid-table` 解剖 + `#` 序号列（45px）+ 设计列宽（64/190/176/230/172/92/224）；启用列保留 toggle（title 语义不变）；最近推送 = 健康点 + 相对时间（既有 healthDot/healthRelative 复用）；操作列换 `op-btn` 图标+文字族（编辑/测试/删除红），行级测试结果条保留并 token 化；停用行淡化保留。
- **策略与保留**：表单改 `bk-*` 两列栅格解剖（字段标签 11px muted + 控件 + hint），保留全部字段与 dirty 跟踪/保存行为；「有未保存修改」徽标常驻卡头（点击回策略 pane，既有行为）+ dirty 时「保存全局配置」primary。
- **备份历史**：状态筛选由下拉改全站 chips（`l5-chiprow` + `f-chip chip-status` + `f-count`，计数 = 筛选窗口内真实分布，窗口 = 最近 200 条与列表展示同源）；触发保留下拉；表挂 `grid-table` + chevron 展开列 + `#` 序号列 + 状态列改语义胶囊（成功 `pill-run` / 部分成功 `pill-warn` / 失败 `pill-stop` + 「N/M 目标」计数 meta）；备份包列 mono + 可恢复包内联 `op-pub`「恢复此包」（不可恢复说明文案保留）；内置分页 → 外置 `ListPager`；展开内容（失败原因 pre / 分目标结果）保留并 token 化；「清理历史」入 chips 行右侧。
- **样张态**：立即备份运行期 hint 条、状态/轮询提示行、最近错误横幅（折叠一行 + 展开 pre 明细，token 化）、位置行级测试结果条——全部保留行为、换主题解剖。
- **状态统计格条**：四格统计（最近成功备份 / 下一轮预计 / 最近状态 / 定时调度，含调度暂停徽标与「从未备份」降级）跨 pane 常驻保留，样式对齐 database-management `.db-stats` 同族格条。
- **既有弹窗样式对齐**（行为零改动）：立即备份 dirty 三选确认（按已保存配置执行 / 保存并执行 / 取消）、立即备份结果弹窗（摘要 + 分目标结果 + 失败错误独立块）、清理确认补双模式形态（保留最近 N / 清空全部，既有逻辑）、备份位置抽屉补认证方式（密码 / 密钥文件）与密钥路径字段呈现（既有表单字段）。
- **恢复向导**：弹窗改设计解剖（720 卡 + 三步条「备份来源 / 选择并校验备份包 / 确认与执行」+ 来源单选卡 + 底部不可撤销 hint），全部既有步骤逻辑/校验/「恢复此包」预选不动。
- **守卫接线**：`pageHeaderActions.source.test.ts` PAGES 加 `['BackupManagement.vue', 'backup-dr.html']`（双侧皆无页头动作 + 徽标一致）；`mockupParity.source.test.ts` 增「备份与容灾」段源码红线（bk-tabs/chips/grid-table/ListPager/op-pub/无 a-tabs/历史状态非 a-tag/badge）。
- **零行为变更**：备份/推送/恢复/清理/测试的请求与状态机、权限与功能开关门控、`?wizard=1` 深链、Tab 状态不进 URL——全部不动；后端零改动。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

（无——`sqlite-remote-backup` 等既有行为契约零改动）

### Added Capabilities

- `sqlite-remote-backup`：ADDED「备份与容灾页控制台解剖」——工作台外壳（bk-tabs/tabbar）、页头徽标、备份位置表解剖、策略表单解剖、备份历史 chips 与表格解剖、样张态（运行中/错误横幅/行级测试条）、恢复向导弹窗解剖。既有备份/恢复/清理行为契约原文保留、零改动。

## Impact

- `frontend/src/views/BackupManagement.vue`：接 `PageStatBadges`（headerStatItems）。
- `frontend/src/components/DbBackupCard.vue`：外壳/三 pane/抽屉/弹窗解剖重写 + scoped 样式 token 化（`dbb-*` 行为类尽量保留以稳住既有测试面）。
- `frontend/src/components/DbBackupRestoreWizard.vue`：弹窗解剖对齐设计（步条/来源卡/底部 hint），逻辑零改动。
- `frontend/src/style.css`：如需共享解剖（bk-* 为页面私有，预计少量或零新增——优先组件 scoped）。
- 测试：`DbBackupCard.{ux,dr,multi,source}.test.ts`、`DbBackupRestoreWizard.*.test.ts` 断言反转与新增；`mockupParity.source.test.ts`、`pageHeaderActions.source.test.ts` 接线。
- `docs/ui/Live-Artifact-5/proposal-c/backup-dr.html`：实施期口径微调（如有）。
- 后端零改动。
