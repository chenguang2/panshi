# Proposal

## Why

AGENTS #102 口径（`--reload` 必须 watchfiles + `--reload-dir app`）尚未落到 `develop/linux/start.sh:124`：常驻 12344 实例 13:43 重启后已吃到 watchfiles（StatReload 27% → WatchFiles），但仍监视全 backend/ 树，reloader 实时烧 **9.6%**（2026-12-07 实测）。补上 `--reload-dir app` 后预期降到 ~0.3%（同日 12400 实测值）。

## What Changes

- `develop/linux/start.sh` 后端启动行：`--reload` → `--reload --reload-dir app`（一行）。
- stop.sh 兼容性：身份识别模式 `app.main:app|spawn_main` 不受影响（cmdline 仍含两串）。

## Capabilities

### New Capabilities

（无——开发脚本一行调参，无系统行为变化。）

### Modified Capabilities

（无——`skip_specs: true`。）

## Impact

- `develop/linux/start.sh`：+1 个启动参数
- 生效方式：需一次 stop/start 重启（~10s 双服务中断，约定 #325 reloader 僵死必须全量重启）
