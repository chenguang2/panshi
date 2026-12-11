# test-dev-scripts-temp-isolation Specification

## Purpose

脚本集成测试的子进程输出捕获文件写入每调用独立的临时目录并在结束时清理，禁止落在真实 develop/linux 目录，避免同机并发跑测试互相删除与超时残留。

## Requirements

### Requirement: 脚本测试的临时输出不得落在被执行的脚本目录

`test_dev_scripts.py` 执行 `develop/linux/*.sh` 时，子进程 stdout/stderr 捕获文件
SHALL 写入每调用独立的临时目录，并在用例结束（含超时、异常）后清理；SHALL NOT 写入
`develop/linux/`（真实仓库目录）。

#### Scenario: 单个用例不污染仓库目录

- **WHEN** 任一 `test_dev_scripts.py` 用例通过 `_run_script` 执行脚本
- **THEN** `develop/linux/` 下不出现 `.start.sh.out` / `.stop.sh.err` 等文件（无论成功、失败或超时）

#### Scenario: 同机并发跑两套测试不互相删除

- **WHEN** 同一台机器上两个 pytest 进程同时执行 `tests/test_dev_scripts.py`
- **THEN** 两者均不因输出文件被对方删除而报 `FileNotFoundError`

#### Scenario: 守卫拦截回归

- **WHEN** 有人把 `_run_script` 的输出路径改回 `script.parent / ...`
- **THEN** 守卫测试失败并指出该写法
