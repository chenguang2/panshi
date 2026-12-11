# test-suite-parallel-xdist Specification

## Purpose

后端全量测试分两遍执行（并行快集 + 串行危险集），危险用例以 xdist_group 标记隔离，并保证组标记不被覆盖、探针不写入源码树，使全量回归从约 10 分钟降到约 5 分钟。

## Requirements

### Requirement: 后端全量测试分两遍执行（并行快集 + 串行危险集）

后端全量测试 SHALL 以两遍方式执行：① `uv run pytest -n 4 -m "not xdist_group" -q` 并行跑不碰全局资源的用例；② `uv run pytest -m xdist_group -q` 串行跑会起子进程、绑定端口或读写仓库真实目录（`backend/data/`、`develop/linux/` 等）的用例。危险文件 SHALL 打 `pytest.mark.xdist_group("shared-resources")`。

两遍**不得合并成一次 `-n` 运行**：危险用例即使被固定到同一 worker，仍会与其余 worker 并发访问机器全局资源（进程表扫描、真实端口、真实目录），实测出现偶发失败（`test_dev_scripts` 的进程/端口断言）。

#### Scenario: 两遍均零失败

- **WHEN** 依次执行 `uv run pytest -n 4 -m "not xdist_group" -q` 与 `uv run pytest -m xdist_group -q`
- **THEN** 两遍都通过，总耗时显著低于串行（并行遍约 162–164s，串行遍约 144–150s，合计约 5 分钟 vs 串行 606s）

#### Scenario: 合并成单次并行会偶发失败

- **WHEN** 执行 `uv run pytest -n 4 --dist loadgroup -q`（危险用例与其他 worker 同时跑）
- **THEN** 危险用例可能因全局进程表/端口/目录竞争偶发失败（不得作为门禁命令）

#### Scenario: 串行仍可用

- **WHEN** 执行 `uv run pytest -q`（无 `-n`）
- **THEN** 全量同样通过（组标记对串行无副作用）

### Requirement: 组标记不可被覆盖，危险文件必须进组

源码守卫 SHALL 断言：打了 `xdist_group` 标记的测试文件其模块级 `pytestmark` 只赋值一次（二次赋值会静默覆盖标记）；命中危险模式（`subprocess` / `socket` / `_free_port` / 真实 `backend/data` 路径）的新测试文件 SHALL 同时携带组标记。

#### Scenario: 新增文件漏打标记被拦截

- **WHEN** 新增一个使用 `subprocess` 但未打 `xdist_group` 的测试文件
- **THEN** 守卫测试失败并指出该文件

#### Scenario: 组标记被二次赋值覆盖

- **WHEN** 某文件先打组标记又出现第二个模块级 `pytestmark = ...` 赋值
- **THEN** 守卫测试失败并指出该文件

### Requirement: 源码扫描守卫不依赖源码目录写入

测试守卫的反向验证探针 SHALL 写入临时目录，不得写入 `app/` 源码树，避免并行执行时与其他「扫描 `app/**/*.py`」守卫产生并发窗口。

#### Scenario: 并行跑守卫不互扰

- **WHEN** 并行执行 `test_layering_guard` 与 `test_ssh_port_threading` 等源码扫描守卫
- **THEN** 不出现因探针文件被并发扫描导致的偶发失败

### Requirement: PG 模式不参与并行

`TEST_DB_BACKEND=pg` 的夹具族使用固定 schema 名，SHALL NOT 并行执行（会互清库）；文档 SHALL 注明该限制。

#### Scenario: PG 模式仍串行

- **WHEN** 使用 `TEST_DB_BACKEND=pg` 执行
- **THEN** 文档要求不带 `-n`，此时行为与现状一致
