# Tasks

## 1. 模板重构（修复②）

- [x] 1.1 手动输入卡内字段区整体移出 `label` 卡；卡内只留标题 + 描述 +「已选」钩子
- [x] 1.2 `.bk-src-grid` 之后新增全宽「连接信息」区（`v-if="sourceMode === 'manual'"`，类名 `dbw-conn-block`）：区头 + 4 列行（主机/端口/用户名/认证方式，`dbw-grid-4`）+ 2 列行（密码｜私钥切换 · 远端目录 + hint）；控件与 v-model 原样迁移

## 2. 样式

- [x] 2.1 `.bk-wsteps` 内距改 `14px 48px 14px 20px`（修复①）
- [x] 2.2 新增 `.dbw-conn-block` / `.dbw-conn-head` / `.dbw-grid-4`（2fr/0.7fr/1.3fr/1fr）解剖样式
- [x] 2.3 附带缺陷修复：`.bk-form-grid { display: grid }` 基类此前只存在于 DbBackupCard scoped 内——向导的「两列栅格」实际一直单列堆叠（旧手动卡 478px 的主因之一，本次重构暴露）；向导 scoped 补齐基类

## 3. 测试

- [x] 3.1 `DbBackupRestoreWizard.source.test.ts` 增 3 条红线：`.bk-wsteps` 含 `padding: 14px 48px 14px 20px`；手动 label 卡内无 `<input`/`v-model="target.*"`；`dbw-conn-block` 带 `v-if sourceMode manual` 且紧跟来源卡行之后
- [x] 3.2 wizard 4 文件 + DbBackupCard 5 文件 + BackupManagement 共 **150 passed**；`vue-tsc -b` 0 错

## 4. 真机验证与收口

- [x] 4.1 Playwright 量测真实页（1600×1000，dev 前端 12345）：× 左缘 − 步骤内容右缘 = **8px**（修复前重叠 40px）；两来源卡高 110/86px（修复前 110/477.7）；选中手动后连接信息区全宽 678px、高 199px、4 列行 55px 单行、主机输入 243px；认证方式切密钥 → 私钥路径 ✓；切回已配置 → 区消失 ✓；弹窗总高 693→**536px**；截图 `/tmp/opencode/restore-wizard/real-after2.png`
- [x] 4.2 `openspec validate --all` 219 passed / 0 failed
