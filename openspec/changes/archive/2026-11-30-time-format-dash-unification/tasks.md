# Tasks

## 1. RED：测试反转先行

- [x] 1.1 `format.test.ts`：formatDateOnly 断言 slash → dash；formatDateTime 4 例断言 slash → dash 含秒；formatRelativeTime 回落断言反转
- [x] 1.2 `TimezoneDisplaySentinel.test.ts`：SHANGHAI_DATE_ONLY / SHANGHAI_SLASH_FULL→DASH_FULL 常量反转（先 5 failed 确认 RED）

## 2. 单点实现（GREEN）

- [x] 2.1 `formatDateOnly` → dash 纯日期（formatToParts 拼 `YYYY-MM-DD`；Invalid Date 行为保持显式 isNaN 判定）
- [x] 2.2 `formatDateTime` → dash 含秒（同构）；**实施中发现第三处漏网 slash 渲染器 `formatPublishDateTime`**（发布状态列家族，全站列表页发布时间）一并翻 dash
- [x] 2.3 附带：AuditLog 页头「最早」徽标曾显式 replaceAll('-','/') 转 slash——去除该转换直出 dash

## 3. 设计稿同步（slash → dash）

- [x] 3.1 实际替换 **16 份 122 处**（比预估的 10 份多：含 backup-dr/db-migration/edge-autostart/clickhouse-config/database-management 及 audit-logs 残留 6 处）；全部 2026 年份 token，特异性安全；替换后全基线 0 slash 残留

## 4. 测试断言反转与回归

- [x] 4.1 13 个测试文件 23 处正向 slash 渲染断言反转（全部为 toContain/toBe 渲染断言，无 fixture 输入误伤）
- [x] 4.2 直接受影响文件稳定绿：format 31 + sentinel + PublishStatusTag 16 + AuditLog 23；`vue-tsc -b` 0 错
- [x] 4.3 全量 vitest：失败集逐轮轮换且逐文件隔离复跑全绿（UserList 17×3 / ClickHouse 13 / DbBackupCard 29+45 / PublishStatusTag 16 / SslGenerate+CentralList 22）→ 按约定 #58 定性机器争抢波动，非回归

## 5. 真机抽查

- [x] 5.1 页面级正则扫描：路由管理 dash（**此前正是 slash 参照页**）、节点管理 dash，扫描页面 slash=0；SSL/统一管理/自启动首屏无日期渲染（语义由单测覆盖）
