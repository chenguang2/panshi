# Tasks

> 依据：`docs/refactoring/vitest-flakiness-investigation-2026-12-07.md` §八.3。`skip_specs: true`。

- [x] 1. `develop/linux/dev-instances.sh`：list（默认）/ `--kill-stale <minutes>` / `--dry-run`；白名单 12344/12345 永不杀；发现面 = cmdline 匹配 + **ss 监听匹配**（覆盖 reloader 被杀后存活的 spawn worker 孤儿——cmdline 是 spawn_main 不含 uvicorn 串，真机实证：13h 孤儿 2090428 靠 ss 才被发现）；`bash -n` 通过【实施 2026-12-07：首跑 list 即抓出**端口分隔符白名单解析 bug**（`+` 连接导致 `for` 拆词失败 → 12344 误标非白名单，真杀会误伤常驻）——先 list/dry-run 再真杀的设计救场，已修（空格分隔 + 精确去重 + 成员去重 + 函数定义前置）】
- [x] 2. 真机验证：list 全现场（12344 标白名单 / 诊断实例 12399+12400 / 用户并行实例 44151+49405 同组）；dry-run `--kill-stale 0` 目标集正确且 12344 不在内；**真杀路径经 PATH-shim 隔离演示**（shim 屏蔽用户实例与 ss 发现面 → 只暴露自己的 12399/12400 → 真杀成功、12344 health 200、端口释放）；P0 漏网孤儿 2090428（42511，13h）手工 KILL9 补清。注：未 shim 的全量真杀演示留待「无外部实例在场」时自然使用
- [x] 3. `backend/tests/test_dev_scripts.py` 补 2 用例（`TestDevInstancesScript`：list 发现哑实例 + 12344 白名单断言；dry-run 回显 + 无副作用 + 常驻不进目标）——**只跑 list/dry-run 绝不真杀**（本机常驻 + 并行实例在册，#62 教训）；16 passed
- [x] 4. AGENTS.md #102 落稿（收尾即清 + 工具指针 + watchfiles/--reload-dir 口径）；`openspec validate --all` 0 error
