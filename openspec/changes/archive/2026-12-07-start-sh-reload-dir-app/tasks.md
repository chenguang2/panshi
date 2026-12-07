# Tasks

> 依据：AGENTS #102 口径 + backend-idle-cpu-audit 结论。`skip_specs: true`。

- [x] 1. `develop/linux/start.sh:124` 加 `--reload-dir app`
- [x] 2. 回归：`bash -n` + `uv run pytest tests/test_dev_scripts.py`（16 passed，stop/start 身份识别与闸门无恙）
- [x] 3. 真机重启验证（2026-12-07）：stop/start 后前后端双 200、日志 `using WatchFiles`、新 cmdline 含 `--reload-dir app`；reloader 采样 30s 双窗 **0.4%/0.5%**（< 2% ✅），app worker 0.5%
- [x] 4. AGENTS #102 补「start.sh 已带」标记；`openspec validate --all` 0 error
