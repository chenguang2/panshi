# Design

## D1 · 为什么删除，而不是「改成只读」

- 端点声称「实时推送部署日志」，实现却是**再跑一次 playbook**（`_run_ansible_stream` + `edge_init_env` 标签），并没有读任何日志文件；
- 它把 `task_<id>` 当 `env_content` 传给 `edge_init_env.yml` 的 `copy: content:`，语义上就是「用垃圾内容覆盖节点 edge.env」；
- 前端零调用方，仓库内测试/规格/手册零引用——没有「谁在用」的证据可以支撑改造。

若真需要「查看部署日志」，正确形态是读控制端已有的日志产物（`_run_ansible_stream` 的 artifacts / `task_log_store`），那是一个**新增只读端点**的需求，不该沿用这个路径与其危险实现。

## D2 · 为什么顺带收紧守卫的反向验证用例

删除端点后守卫立刻红（目录残留）——证明双向比对生效。但两条**反向验证用例**原本假设「目录与源码一致」：

- `test_detects_unregistered_existing_endpoint` 取 `sorted(catalog)[0]` 后断言 `missing == {removed}`：目录不干净时会多出别的差异项；
- `test_detects_stale_catalog_entry` 断言 `stale == {ghost}`：同样被既有残留污染。

改为「基线无关」断言（`removed in missing` / `ghost in stale`），使守卫在「目录本来就不干净」时仍能正确报告自身能力——否则删端点这种正常操作会让守卫的自检先崩，掩盖真正的问题。

## D3 · 契约影响评估

- 该路由不在 `audit_hook.ROUTE_MAP`（SSE GET，无审计骨架），删除不产生过期条目；
- `test_security_guard` 的 `UNAUTHENTICATED_SAMPLES` 无该路径采样，无需同步；
- 前端 `api/*.ts`、`e2e/*`、`openspec/specs/*`、`docs/user-manual/*` 全部零引用（本次实施前后各 grep 一次）。
