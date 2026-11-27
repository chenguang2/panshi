# Proposal

## Why

恢复数据窗口（DbBackupRestoreWizard）步骤 1 两处布局缺陷（用户实测报告 + Playwright 量测实锤）：

1. **三步条遮挡右上角 ×**：三步间弹性分隔线（`flex:1`）把内容撑满整行，而 × 绝对定位悬浮在 `right:12px`，步骤条右侧内距仅 20px——实测「确认与执行」文字右缘 x=1159 压过 × 左缘 x=1119，重叠 40px。
2. **手动输入卡过高**：5 个连接控件挤在 333px 半幅卡内纵堆 4 行 + 1 行 hint，卡高实测 477.7px（已配置位置卡仅 109.9px）；未选中时字段区也渲染（仅降透明），弹窗步骤 1 总高被无谓抬高。

## What Changes

- **修复①（定稿方案 A）**：`.bk-wsteps` 右侧预留 × 区位——`padding: 14px 20px` → `padding: 14px 48px 14px 20px`。三段间弹性分隔线自动收缩让位；**文案、字号、× 位置全部不动**，任何窗口宽度下结构性不再重叠（内容最小宽 ~343px ≪ 可用 ~652px）。
- **修复②（定稿方案 A）**：来源卡只做模式选择，连接表单移出卡片横贯全宽——
  - 两张来源卡等高（~110px）：手动输入卡内**只保留**标题 + 描述（+「已选」钩子），字段区整体移出；
  - 选中「手动输入」后，`.bk-src-grid` 下方渲染全宽「连接信息」区（`v-if="sourceMode === 'manual'"`）：区头「连接信息」+ 第一行 4 列（主机 \*/端口/用户名 \*/认证方式）+ 第二行 2 列（密码·含清除按钮｜私钥路径按认证方式切换 · 远端目录 \* + hint）；
  - 未选手动时该区不渲染，`target.*` 数据绑定、校验逻辑、「下一步」门槛、关闭确认全部不变。
- **零行为变更**：控件集合与字段语义不变（6 控件原样迁移，仅布局位置变化）；既有 dbw-\* 断言类名保留；`dbw-src-fields` 的未选中降透明规则继续作用于「已配置位置」卡内的位置下拉。

## Capabilities

### Modified Capabilities

- `sqlite-backup-restore`：ADDED requirement「恢复向导步骤条与来源选择解剖」——步骤条 SHALL 为关闭按钮预留独立区位不得重叠；来源卡 SHALL 仅承载模式选择；手动连接表单 SHALL 在选中手动输入后横贯弹窗全宽呈现。

## Impact

- `frontend/src/components/DbBackupRestoreWizard.vue`：步骤条内距、步骤 1 模板重构（字段区出卡）、scoped 样式（`dbw-steps` padding、`conn-block` 解剖块、4 列 grid）。
- 测试：`DbBackupRestoreWizard.source.test.ts` 增源码红线（步骤条预留 × 区位、连接信息区在卡外）；既有 4 个 wizard 测试文件回归。
- 验证：Playwright 真机量测（× 与内容间距 ≥8px、手动卡高 ~110px、选中手动后表单全宽展开）。
