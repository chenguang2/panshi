# Proposal

## Why

并行会话各自以随机端口 `setsid` 起临时后端实例（AGENTS #36 脱离约定的副作用），会话结束后进程存活——本机曾堆积 10 个 10–21h 僵尸（≈4–5 核 + 数百 MB/个），既是资源浪费也是全量测试假红的负载土壤（`docs/refactoring/vitest-flakiness-investigation-2026-12-07.md` §八.3）。AGENTS #58 的「loadavg>3 先清场」目前缺一个具体工具，清场靠手工 pgrep 逐个判龄。

## What Changes

- 新增 `develop/linux/dev-instances.sh`：**默认只列出**本仓库 uvicorn 开发实例（PID/端口/启动时长/cwd），便于清场前判读；`--kill-stale <minutes>` 显式按存活时长清理，**白名单保护 12344/12345 常驻开发服务及其 worker**（约定 #8），永不触碰。
- AGENTS.md 新增一行约定：会话内临时起的后端/前端实例收尾前自行清理（命令指针），对齐 #58 清场口径。

## Capabilities

### New Capabilities

（无——开发流程工具与约定，无系统行为变化。）

### Modified Capabilities

（无——`skip_specs: true`。）

## Impact

- `develop/linux/dev-instances.sh`（新增）、AGENTS.md（+1 约定行）
- 风险控制：kill 只在显式 flag + 阈值下发生、白名单硬编码、杀前回显将杀清单——误伤活跃会话实例的概率由「阈值 + 会话自觉清理约定」双重压低
