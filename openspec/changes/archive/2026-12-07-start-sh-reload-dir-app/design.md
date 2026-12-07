# Design

## Context

backend-idle-cpu-audit 已定因并给出两级修复：watchfiles（治 StatReload 27%）+ `--reload-dir app`（治 WatchFiles 全树监视 9.3%）。前者经 `uv pip install + uv lock` 已入 venv，常驻实例 13:43 重启后自动吃到（9.6% 实测）；后者是本变更。

## Decisions

- **D1 · 相对路径 `app` 而非绝对路径**：start.sh 在 `cd "$LAUNCH_ROOT/backend"` 之后启动，相对路径即 backend/app；与产品脚本/worktree 场景解耦（迁移仓库路径不失效）。
- **D2 · 不动 stop.sh**：其身份识别 `app.main:app|spawn_main` 是 cmdline 子串匹配，新增 `--reload-dir app` 不改变两串存在性；既有测试（test_dev_scripts.py 闸门 + 身份校验）即回归。
- **D3 · 验收阈值沿用 < 2%**：重启后对 reloader 采样 ≥ 20s，与 backend-idle-cpu-audit 同尺。

## Risks / Trade-offs

- 重启瞬间前后端各中断 ~10s，可能打断正在跑的并行验证——接受（用户指令含实现放行）。
