# Proposal: test-suite-parallel-xdist

## Why

后端全量 pytest 串行跑 **10:06**（2026-12-11 实测 6 轮，3400 用例），全部时间花在逐用例执行。机器 16 核、15 核闲置，每次提交门禁都要等 10 分钟。

S2 spike（2026-12-11）实测：34 个「起进程 / 绑端口 / 写共享真实目录」的文件打 `xdist_group` 串行组后，其余用例分散到 4 个 worker。

**结论修正（spike 验证期发现）**：把这些危险用例与其余用例放进**同一次** `-n 4 --dist loadgroup` 运行并不稳定——组内虽串行，但仍与其他 worker 并发争抢机器全局资源（`test_dev_scripts` 扫全机进程表与监听端口、真实 `develop/linux/` 目录），实测单轮偶发 1–2 例失败。改为**两遍式**后稳定：并行遍（不含危险集）约 162–164s + 串行遍约 144–150s，**合计约 5 分钟**（串行基线 606s），并行遍 2 轮、串行遍 6 轮零失败。

## What Changes

1. `pytest-xdist` 进 `backend/pyproject.toml` dev 依赖；注册 `xdist_group` marker。
2. 34 个危险文件打 `pytestmark = ... xdist_group("shared-resources")`；**与已有模块级 `pytestmark` 合并**（二次赋值会覆盖，spike 已实测踩坑）。
3. 守卫：源码扫描 `tests/`，① 已打组标记的文件 `pytestmark` 只能赋值一次且含标记；② 命中危险模式（subprocess/socket/`_free_port`/真实 data 目录）的新文件必须打标记。
4. 加固：`test_layering_guard` 的反向验证探针**不再写进 `app/services/`**（改为 tmp 目录），消除「守卫扫源码 + 另一守卫往源码目录写探针」的并发窗口。
5. AGENTS.md 增约定：后端全量用 `-n 4 --dist loadgroup`；新增危险测试必须进组。

## 范围与排除

- 只动测试基础设施与文档，**不动产品代码、不改任何用例语义**。
- 不改 SQLite 隔离模型（每 worker 独立库已天然成立）。
- PG 模式（`TEST_DB_BACKEND=pg`）**不并行**：其 5 个族 schema 是固定名，多 worker 会互清；文档注明。

## Impact

- 门禁耗时 10 min → 约 3 min；串行运行仍完全可用（标记对串行无影响）。
- 风险：组内长尾 147s 是地板；新增危险测试若漏打标记会偶发失败，由守卫拦截。
