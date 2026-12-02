# Design

## D1 · R2-01 为什么是「收敛到共享工具」而不是「调大后端默认分页」

三个选项：

| 方案 | 做法 | 否决/采纳理由 |
|---|---|---|
| A | 把 `/nodes` 默认 `page_size` 从 20 调到 500 | 否决。默认值是全站语义（用户进节点页看到的就是 20 条/页），为一个内部调用改默认会连带改变列表页首屏行为；且 >500 节点仍截断，只是把坑挪远 |
| B | 前端加 `page_size: 500` 参数 | 否决。`PAGE_SIZE_DROPDOWN=500` 那三处正是这个写法，同样在 >500 节点时静默截断；#216 已明确「单页 500 也会截断」 |
| C | 复用 `fetchAllClusterNodes`（分页循环 + 数量校验） | **采纳**。单点实现已存在且有守卫；≤3 节点集群时就是 1 次请求（`total` 一次命中即 break），无额外开销；>500 也正确 |

## D2 · 守卫口径：全量扫描 + 禁止无 params，不给白名单

现守卫只点名 4 个消费方，因此 5 个删除链路长期漏网。新口径：

1. 扫描 `src/views/**/*.vue` 与 `src/components/**/*.vue`（排除 `__tests__`），任何 `api.get(.../clusters/${...}/nodes...)` 即失败。
2. 白名单为空。`PAGE_SIZE_DROPDOWN=500` 三处也一并改走共享工具——3 节点下拉多一次分页判断的成本可忽略，换来的是「不存在第二种拉节点姿势」。

## D3 · R2-02 改名而非合并

`DnsQueryFormModal` 的本地函数做的是「把 dns_config 展开成可编辑表单行」（生成 `form.domains`、`nextKey()`、`expanded` 等表单状态），与 `utils/dnsConfig.parseDnsConfig` 的「解析成只读结构」职责不同。合并会逼出一个只服务一个页面的泛型函数（反向重构）。因此：

- 本地函数改名 `hydrateDomainsFromConfig`（动词 + 目的，避免与单点同名）；
- 守卫从「匹配 `JSON.parse(...dns_config)` 字面」扩为「全仓（除 `utils/dnsConfig.ts`）禁止 `function parseDnsConfig` / `const parseDnsConfig`」。

## D4 · R2-05 `formatClock` 落位 `utils/format.ts`

7 处日志时间戳是「本地当前时刻」，不是后端时间（不属 AGENTS #26 的禁止项），但口径必须与全站一致（固定 24 小时制 `HH:mm:ss`，避免 en-US 环境出现 `1:23:45 PM`）。新增 `formatClock(date: Date = new Date()): string`，内部手工补零，不走 `toLocaleTimeString`（locale 依赖正是问题源）。

## D5 · BE-14 常量落位

`BASE_STORAGE_DIR` 现定义在 `api/v1/cluster_static_resources.py`（`dirname ×3`，AGENTS #39 有层级陷阱记录），被 `services/batch_delete.py` 反向 import。迁移方案：在 `services/static_storage.py` 新建单一常量（`dirname ×3`，与 #39 同口径，因 `services/` 比 `api/v1/` 浅一级——实为同一深度，二者都是 `app/<layer>/`），`api/v1/cluster_static_resources.py` 改为 `from app.services.static_storage import BASE_STORAGE_DIR` 并保留模块级再导出（避免既有 import 面断裂与守卫测试失效）。

## D6 · R2-03 索引选择与迁移路径

只加高收益索引（小表全表扫描是亚毫秒级，加索引只会增加写放大）：

| 表 | 索引 | 依据 |
|---|---|---|
| `route` / `upstream` / `node` / `stream_proxy` / `ssl_certificate` / `static_resource` | `(cluster_id)` | 全仓 67 处 `where(... cluster_id == ...)`；列表/发布/统计全走它 |
| `install_task` | `(cluster_id)`、`(status)` | 任务列表三条件过滤 + `ORDER BY id DESC` + `COUNT(*)` 子查询；`database.py:155` 按状态查在途任务 |
| `sys_audit_log` | `(created_at)`、`(action)` | 时间范围筛选 + 归档按 `created_at <` 删除 + action 精确/后缀筛选；该表无界增长、导出上限 5 万行 |

迁移路径：**两层**

1. 模型 `Column(..., index=True)` → 新库 `create_all` 直接带索引；
2. `core/migrate.py` 的 `_ensure_index(engine, table, index_name, cols)` → 存量库幂等补建（沿用 `ps_cluster.group_name`、`ps_config_version` 既有范式，`CREATE INDEX IF NOT EXISTS`，SQLite/PG 双通）。

不引入新的迁移框架，不动 `COLUMN_MIGRATIONS`（那是列迁移语义，索引不属于列）。

## D7 · R2-04 只改文档

动态重建信号量的方案会在飞任务计数与已排队协程上出现不一致（旧信号量的等待者挂在一个已被替换的对象上），而收益仅是「改配置免重启」。故只在 `features.yaml` 的 `concurrency` 段写明生效时机。

## D8 · BE-18 归一口径

`last_execution` 由 aware（`datetime.now(timezone.utc).isoformat()`，带 `+00:00`）改为 naive（`datetime.utcnow().isoformat()`）。前端 `parseBackendDate` 对两种都正确，故属纯风格归一，无显示变化。

## D9 · 不做项

见 `proposal.md` 末段；每项理由已登记在 `docs/refactoring/fullstack-audit-deepseekgo-2026-12-02.md` §6。
