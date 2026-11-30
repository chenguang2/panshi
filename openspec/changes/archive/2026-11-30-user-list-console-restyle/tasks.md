# Tasks

## 1. RED：后端失败测试先行

- [ ] 1.1 `backend/tests/test_user_status_counts.py`（新）：status-counts 归类（total/enabled/disabled）+ keyword/role 同口径过滤 + 不含 status 自身；先失败
- [ ] 1.2 `test_security_guard.py` UNAUTHENTICATED_SAMPLES 补 `("get", "/api/v1/admin/users/status-counts")`

## 2. 后端实现（GREEN）

- [ ] 2.1 `users.py`：`GET /admin/users/status-counts`（注册于 `/{user_id}` 之前；keyword/role 过滤 + 单查询 status/role 双聚合）

## 3. 前端

- [ ] 3.1 `api/users.ts`：`getUserStatusCounts()` 客户端
- [ ] 3.2 `UserList.vue` 改造：TableToolbar 工具条（搜索150/角色104/刷新/列配置）+ 状态 chips 行 + grid-table 表格（fit widths/drag/列配置键 `user_standalone`）+ ListPager + PageStatBadges 页头徽标 + ⋯ dots 触发器升级
- [ ] 3.3 源码守卫：mockupParity 增「用户管理」段
- [ ] 3.4 既有断言反转 + `vue-tsc -b` + 定向 vitest 全绿

## 4. 真机验证与收口

- [ ] 4.1 Playwright 真机截图对照设计稿；chips 点击筛选生效；列配置显隐生效
- [ ] 4.2 `openspec validate --all` 通过

## 实施记录（2026-11-30）

- [x] 3.x 补记：状态 chips 计数联动刷新点 = onFilterChange / clearFilters / 开关确认 / 删除确认 / 保存成功 / onMounted / 工具条刷新（refreshAll）
- [x] 3.x 附带：UserList.vue 清理陈旧「演示文件」迁移注释头（其 `<a-select>` 字样与 u-③ 守卫冲突）
- [x] 4.1 真机（1600×1000）：chips 全部3/启用3/禁用0 ✓；禁用筛选 → 空态双形态 ✓；徽标 1 管理员/2 普通用户 ✓；无横向溢出 ✓；截图 `/tmp/opencode/users-real-final.png`
- [x] 4.2 回归：定向 379 passed（UserList 24 + mockupParity 165 + tableAnatomy + pageHeaderActions + permissionGroups）；`vue-tsc -b` 0 错；`openspec validate --all` 217 passed
- [x] 4.3 测试稳定性修复：mountPage 统一冲刷 fit 宽度首帧 rAF 前不得置于假计时器用例（rAF 在 vi.useFakeTimers 下永不触发 → 挂 5s 超时）；最终 4× 合跑 24/24 稳定

## 6. 用户实测回归修复（2026-11-30：状态/权限/操作/创建时间四列贴设计）

- [x] 6.1 双侧量测取证（Playwright 元素几何+计算样式）：状态列 = antd 默认蓝/45×22 未主题化；权限列 = 旧 scoped 样式（br3 矩形、bg6%、mono）；操作列 = 编辑被 l5-card 解剖规则统一成白底描边 14px、⋯ 28×24 fs16；创建时间 = sans 非mono
- [x] 6.2 修复：a-switch 主题化（accent 40×20 br10）；.perm-tag 胶囊化（br10/pad 1px 8px/去 mono/active 10%）；编辑钮贴 nodes 行内动作形态（透明 muted 12px）；⋯ 26×24 fs12 br4；创建时间 mono
- [x] 6.3 设计稿同步修正：开关手柄方向改右（对齐 antd checked 真实形态——设计稿原把手柄画左为笔误）
- [x] 6.4 守卫 RED→GREEN：mockupParity 增 u-⑦…u-⑩ 四条（switch 主题化/标签胶囊/操作列形态/时间 mono）
- [x] 6.5 复验量测逐值一致（switch 40×20 accent / permTag 62×21 br10 / created JetBrains Mono / editBtn 38×24 透明 muted / dots 26×24）；定向 383 passed；vue-tsc 0 错；截图 `/tmp/opencode/users-real-fixed2.png`
