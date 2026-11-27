# Tasks

## 1. 守卫先行（RED）

- [x] 1.1 `mockupParity.source.test.ts` 增「备份与容灾」段：`DbBackupCard.vue` 含 `bk-tabs`（禁 `a-tabs`）+ `bk-tabbar` 动作区（刷新 tool-btn / 恢复数据… / 立即备份 primary）+ 位置表 `grid-table` + `#` 序号列 + 历史 `ListPager` + `f-chip` 状态行 + `op-pub` 恢复此包 + 历史状态胶囊（`pill-warn` 部分成功）+ 错误横幅 token 化——运行确认对现状 RED（已确认 4 条 RED，实施后转绿；bk-① 活动 tab 断言按动态 class 实现形态校正）
- [x] 1.2 `pageHeaderActions.source.test.ts` PAGES 加 `['BackupManagement.vue', 'backup-dr.html']`（双侧无页头动作 + 徽标一致：设计 `ph-inline` ↔ 实现 `PageStatBadges`）——徽标断言对现状 RED（实施前实现无 PageStatBadges = RED，实施后绿）
- [x] 1.3 `BackupManagement.test.ts` 页头徽标用例（挂 `PageStatBadges`：位置数 accent / 推送异常 bad / 无异常单枚）——确认 RED（新增 2 用例，实施前选择器无 [data-test=page-stat] = RED）

## 2. 外壳与页头（GREEN-1）

- [x] 2.1 `BackupManagement.vue`：接 `PageStatBadges`（位置数 accent + 推送异常 bad，数据源 = DbBackupCard `metrics` 事件上提 targets/unhealthyTargetCount——最小侵入方案）
- [x] 2.2 `DbBackupCard.vue` 外壳：`a-tabs` → `bk-tabs` 条带（三 tab + 计数 + 失败红点）+ `bk-tabbar`（zone-hint / dirty 徽标 / 刷新 tool-btn / 恢复数据… 危险描边 / 立即备份 primary）；三 pane `v-show` 保活；tab 切换函数替换 activeKey 语义（状态不进 URL 不变）
- [x] 2.3 卡头下方状态统计格条（四格 token 化，跨 pane 常驻）+ 状态/轮询提示行 + 运行期 hint 与 `last_error` 错误横幅换 `bk-run-hint` / `bk-errbar` 解剖（折叠/展开行为不变）；验证 1.2/1.3 转绿

## 3. 备份位置 pane（GREEN-2）

- [x] 3.1 位置表迁 a-table + `grid-table`（`#` 45 / 启用 64 / 名称 190 / 地址:端口 176 / 远端目录 230 / 最近推送 172 / 保留份数 92 / 操作 224，`:scroll x 1193` + fixed layout + `:pagination="false"`）；启用 toggle / 健康点 + 相对时间 / 停用行淡化经 bodyCell 与 rowClassName 保留
- [x] 3.2 操作列换 op-btn 族（编辑/测试/删除红，测试 tooltip 披露原文保留）；行级测试结果条 token 化；新增位置按钮入 pane 段标题行（既有文案）；验证位置域既有用例转绿

## 4. 策略与保留 pane（GREEN-3）

- [x] 4.1 表单改 `bk-form-grid` 两列栅格（定时备份 toggle 组 / 备份间隔等宽输入 / 来源标识 / 附加数据段勾选）+ 字段级 hint + 保留策略说明框；dirty 跟踪、保存、校验行为零改动；验证策略域既有用例转绿

## 5. 备份历史 pane（GREEN-4）

- [x] 5.1 状态筛选改 `l5-chiprow` + `f-chip chip-status`（四态带窗口内计数）+ 触发下拉 + 「清理历史」右置；筛选语义与窗口披露不变（计数 = 挂载期窗口池 FILTER_FETCH_LIMIT 200 真实分布，筛选激活复用同池不重发请求）
- [x] 5.2 历史表迁 `grid-table`：chevron 展开列 + `#` 列 + 列序（开始时间 150 / 触发 76 / 状态胶囊 170 / 备份包 316 / 大小 104 / 耗时 88，`:scroll x 1007`）；状态胶囊三态（`pill-run`/`pill-warn`/`pill-stop` + 「N/M 目标」）；`恢复此包` → `op-pub`（不可恢复说明保留）；展开区 token 化（受控 `expanded-row-keys` + `:custom-row` 行点击 + `:expand-icon` chevron 纯指示器，迁移历史表同款形态）
- [x] 5.3 内置分页 → 外置 `ListPager`（`:pagination="false"`，双模式切页由组件自管切片）；清理弹窗壳 token 化（行为不变）；验证历史域既有用例转绿

## 6. 恢复向导（GREEN-5）

- [x] 6.1 `DbBackupRestoreWizard.vue` 弹窗换设计解剖（720 卡 + `bk-wsteps` 三步条 + 来源单选卡 + 底部不可撤销 hint + footer）；步骤逻辑/校验/「恢复此包」预选零改动；验证向导四测试文件转绿
- [x] 6.2 既有弹窗样式对齐：立即备份 dirty 三选确认、结果弹窗（分目标 + 失败错误块 + 状态胶囊）、清理确认双模式（保留 N / 清空全部）、位置抽屉认证方式与密钥路径字段呈现——行为零改动

## 7. 回归收口

- [x] 7.1 `npx vue-tsc -b`；定向 `DbBackup*` + `DbBackupRestoreWizard*` + `DbBackupSummaryCard` + `mockupParity` + `pageHeaderActions` 全绿；全量 vitest（漂移按 #58 定性）
- [x] 7.2 设计页口径微调（实施中发现的设计/实现偏差逐条回填 `backup-dr.html`，如列宽/文案）
- [x] 7.3 parity 五步法收口：1600×1000 双侧截图 + 逐元素量测 + 差异清单复核；截图与脚本存档 `verification/`
