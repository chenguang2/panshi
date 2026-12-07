# Tasks

> 依据：`docs/refactoring/vitest-flakiness-investigation-2026-12-07.md` §八.1。`skip_specs: true`。诊断任务先行，修复任务按发现回填；每阶段独立 commit。

## 阶段一 · 基线与归因

- [x] 1. 基线测量（2026-12-07）：无 `--reload` 实例空载 **0.1–0.2% CPU**（三窗一致）→ 应用内部循环（relay/ClickHouse/metrics）全部无罪；带 `--reload` 实例的监督进程 **26.6–26.8%** 双窗稳定——热源在 reloader。日志实锤 `Started reloader process using StatReload`
- [x] 2. py-spy 采样：**受阻**（`ptrace_scope=1` 拒绝同用户 sibling ptrace，无 passwordless sudo）——降级为代码级归因：`statreload.py::should_restart` 对 `iter_py_files()` 逐个 `os.stat()`（默认 1s/轮，backend/ 含 .venv 数千文件）+ provider 日志 + A/B CPU 签名，证据链闭环
- [x] 3. 排除法矩阵：**被对照实验取代**——带/不带 `--reload` 的 A/B（其余条件全同、全部 feature 开启）已把热源唯一化到 reloader，应用侧矩阵无需再跑

## 阶段二 · 修复

- [x] 4. 修复落地：`watchfiles>=1.0` 入 pyproject dev 组 + `uv lock`（清华镜像）+ venv 安装；重启复测 provider 升级为 `using WatchFiles`——但**全 backend/ 树监视仍烧 9.3%**（WSL2 观察器开销随监视面大小），加 `--reload-dir app` 后 reloader **0.3%**（双窗一致）。操作口径入 AGENTS #102：`--reload --reload-dir app`
- [x] 5. 验证：0.3% < 2% 阈值 ✅；无应用代码改动（仅 dev 依赖），12399/12400 诊断实例 health 200 即导入/启动 sanity，不做额外回归
- [x] 5.1 现场清理：12399/12400 诊断实例经 dev-instance-hygiene 工具清场（详见其 tasks 2）
- [ ] 5.2 **遗留（需用户裁决）**：常驻 12344 实例 21h 前启动时 watchfiles 未装，**此刻仍以 StatReload 烧 26.7%**——装包不影响已运行进程，需 stop.sh+start.sh 全量重启迁移至 WatchFiles（~10s 双服务中断，约定 #8/#325）——待用户放行
- [ ] 5.3 （可选）frontend/node_modules 的 vite dev server 同理待观察（本轮未测）

## 收口

- [x] 6. 调查报告 §八.1 已更新（定因+修复指针）；AGENTS #102 落稿（随 dev-instance-hygiene 批次）；`openspec validate --all` 0 error
