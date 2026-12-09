# Proposal: ssh-port-threading（非标准 SSH 端口全链路透传）

## Why

用户实测（2026-12-08）：节点管理里把节点 SSH 端口设为 1122，但「读取 edge.env」仍按 22 连接失败。审计结论：**22 不是写死的目标端口，而是缺失透传后的兜底**——

- `resolve_ssh_port(node)`（`ansible_service.py:935`）本身支持 `node.ssh_port` → 清单 `ansible_port` → 22；
- `run_playbook(ssh_port=)`（`ansible_service.py:1339`）会把非 22 端口临时注入清单；
- 但**除「安装」链路（`cluster_install.py` 5 处）外，几乎所有 SSH 调用点都没传 `ssh_port`**；且 `generic_run()` 签名里根本没有该参数（端口在服务层就断了）。

受影响面（全部 SSH 到非 22 端口必失败）：edge.env 读取/部署（4 处）、节点状态查询（1 处）、任务中心执行/分发（9 处 + nginx/统计封装）、四层端口探测（1 处）、Edge 自启动（1 处）。安装链路正常，因此症状表现为「能装不能用」。

## What Changes

1. **服务层补参数**：`generic_run` / `nginx_cmd` / `statistic` / `install_openresty` / `install_edge` / `edge_autostart` 增加 `ssh_port: int | None = None` 并透传到 `run_playbook`（`edge_autostart` 的内部 `_build_ssh_cmd` 同步带 `port=`）。
2. **调用点统一传** `ssh_port=resolve_ssh_port(node)`：`cluster_edge_env.py` ×4、`cluster_nodes.py` ×1、`cluster_edge_env` 之外 `node_task_service.py` 全部节点维度调用（9 个 `run_playbook` + `nginx_cmd` + `statistic`）、`cluster_stream_proxies.py` ×1、`edge_autostart.py` ×1。
3. **守卫测试**（新）：AST 扫描全部节点维度 SSH 调用点（`run_playbook` / `generic_run` / `_run_ansible_stream` / `nginx_cmd` / `statistic` / `edge_autostart`），必须显式携带 `ssh_port=` 或列入带理由的白名单；新增调用点漏传即红。
4. **回归测试**：`generic_run` kwarg 透传；edge.env 端点断言把 `node.ssh_port` 传下游；node_task 一项断言；`resolve_ssh_port` 优先级。

## 决策记录

- D-1：不在 `run_playbook` 内部「自己查 node 表」——保持纯参数、可测、无隐藏 IO（调用方已有 node 对象）。
- D-2：允许缺省（`None`）保持向后兼容；守卫负责防新路径漏传。
- D-3：不改 `resolve_ssh_port` 的优先级与清单注入机制（既有实现正确）。
- D-4：真机验证用「受控反证」：把一台 22 节点在库中临时置 1122 → 读取应**失败/超时**（证明端口已透传），置回空 → 恢复成功；不改真实节点 sshd 配置。

## Capabilities

### 新增

- `ssh-port-threading`：节点维度 SSH 调用端口透传契约。

## Impact

- `backend/app/services/ansible_service.py`（6 个封装签名 + generic_run）、`api/v1/cluster_edge_env.py`、`api/v1/cluster_nodes.py`、`api/v1/cluster_stream_proxies.py`、`api/v1/edge_autostart.py`、`services/node_task_service.py`、新守卫测试 + 回归测试。
- 风险：中低——纯参数下传；`run_playbook` 注入机制与还原（finally）已存在并被安装链路长期验证。
