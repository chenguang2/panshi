# Tasks: ssh-port-threading

## 1. 服务层签名（D2）

- [x] 1.1 `generic_run` 增 `ssh_port` 并透传 `run_playbook`
- [x] 1.2 `nginx_cmd` / `statistic` / `install_openresty` / `install_edge` 增 `ssh_port` 透传
- [x] 1.3 `edge_autostart` 增 `ssh_port` 并传入内部 `_build_ssh_cmd(port=)`

## 2. 调用点接线（D3）

- [x] 2.1 `cluster_edge_env.py` 四处（非流读取/部署流/读取流×2）传 `resolve_ssh_port(node)`
- [x] 2.2 `cluster_nodes.py::_run_and_update` 传
- [x] 2.3 `node_task_service.py` 全部节点维度调用（9 个 `run_playbook` + `nginx_cmd` + `statistic`）传
- [x] 2.4 `cluster_stream_proxies.py` 端口探测传
- [x] 2.5 `edge_autostart.py` 传

## 3. 守卫与回归（D4/D5）

- [x] 3.1 新守卫 `tests/test_ssh_port_threading.py`（AST 扫描 + 白名单零残留断言）
- [x] 3.2 单测：`generic_run` 透传 / edge_env 读取与部署传参 / node_task 一项传参 / `resolve_ssh_port` 优先级
- [x] 3.3 反向验证：人为移除一处 `ssh_port=` → 守卫红；恢复 → 绿

## 4. 真机受控反证（D6）

- [x] 4.1 22 节点临时置 `ssh_port=1122` → edge.env 读取失败（证明透传生效）；置回 → 成功
- [x] 4.2 同一节点任务中心动作 + 节点状态查询双向验证（1122 失败 / 置回成功）
- [x] 4.3 库数据还原（节点 ssh_port 复原），无残留改动

## 5. 收口

- [x] 5.1 后端相关测试全绿 + 全量后端测试零失败（含 PG 方言冒烟，如触及写库路径）
- [x] 5.2 `openspec validate --all` 收口 + tasks 勾选
