# Tasks

## 1. RED：后端失败测试先行

- [x] 1.1 `backend/tests/test_node_task_status_counts.py`（新）：8 态计数 + clusters 涉及集群数 + keyword/cluster/group/type/时间范围同口径、不含 status 自身；先失败
- [x] 1.2 `test_security_guard.py` 补 `("get", "/api/v1/node-tasks/status-counts")` 匿名采样

## 2. 后端实现（GREEN）

- [x] 2.1 `node_tasks.py`：`@global_router.get("/status-counts")`（注册于 `/{task_id}` 之前；同口径过滤 + 双聚合一行 Python 归类）

## 3. 前端

- [x] 3.1 `useNodeTasks.ts`：`listNodeTaskStatusCounts()` 客户端
- [x] 3.2 `NodeTaskCenter.vue` 改造：TableToolbar 工具条 + 状态 chips 行 + grid-table（fit/drag/列配置键 `node_task_standalone`）+ `.l5-batchbar` + ListPager + PageStatBadges + dots 触发器升级
- [x] 3.3 源码守卫：mockupParity 增「节点任务」段（nt-①…）
- [x] 3.4 既有断言反转 + `vue-tsc -b` + 定向 vitest 全绿

## 4. 真机验证与收口

- [x] 4.1 Playwright 真机截图对照设计稿；chips 点击筛选生效；列配置显隐生效
- [x] 4.2 `openspec validate --all` 通过

- [x] 3.x 附带：mountWith 前补 Pinia setup（useColumnConfig 依赖 authStore）；旧 filter-bar/batch-bar 死 CSS 清理；NodeTaskCenter.test 9 例断言反转（chips/批量条/ListPager/徽标）
- [x] 4.x 补记：后端 3 例先红后绿（422 task_id 捕获 → 实现点即路径遮蔽位）；security_guard 补采样后 117 passed；真机（1600×1000）：chips 8 态真实计数（全部2/成功1/失败1）、失败 chip 点击 → status=failed 且仅失败行、徽标 1 涉及集群/0 进行中、时间列 dash mono、无横向溢出；截图 `/tmp/opencode/nt-real-final.png`
