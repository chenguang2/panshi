# Design: ssh-port-threading

## D1 端口解析单点（不变）

`resolve_ssh_port(node)`（`ansible_service.py:935-943`）：`node.ssh_port` → 清单 `ansible_port` → `22`。
所有节点维度调用点以 `ssh_port=resolve_ssh_port(node)` 传入；`run_playbook` 仅当非 22 时临时注入 `ansible_port` 并在 finally 还原（既有机制，安装链路已验证）。

## D2 服务层签名扩展（全部 keyword-only 追加 `ssh_port: int | None = None`）

| 方法 | 位置 | 改动 |
|---|---|---|
| `generic_run(ip, tag, extravars, *, ssh_port=None)` | `ansible_service.py:1702` | 透传给 `run_playbook` |
| `nginx_cmd(..., ssh_port=None)` | `:1590` | 透传 |
| `statistic(..., ssh_port=None)` | `:1615` | 透传 |
| `install_openresty(..., ssh_port=None)` / `install_edge(..., ssh_port=None)` | `:1636/:1645` | 透传 |
| `edge_autostart(..., ssh_port=None)` | `:1647` | 透传；内部 `_build_ssh_cmd(ip, user, cmd, password=…, port=ssh_port)`（`_build_ssh_cmd` 已支持 `port`，`:192`/`:210`） |
| `_run_ansible_stream` | `:1244` | 已是既有参数（无需改） |

## D3 调用点清单（全部改为 `ssh_port=resolve_ssh_port(node)`）

- `api/v1/cluster_edge_env.py`：`:61`（非流读取 `generic_run`）、`:193`（部署流 `_run_ansible_stream`）、`:330`（读取流 `_run_ansible_stream`）、`:346`（读取流二次 `generic_run`）
- `api/v1/cluster_nodes.py`：`:92`（`_run_and_update`，`node` 在作用域）
- `services/node_task_service.py`：`run_playbook` × 9（`:_execute_node` 内各 task_type 分支，`node` 在作用域）+ `nginx_cmd`（`:618`）+ `statistic`（`:625`）
- `api/v1/cluster_stream_proxies.py`：`:284`（端口探测 `generic_run`）
- `api/v1/edge_autostart.py`：`:174`（`edge_autostart`，按 node_id 取 node）

import 统一：`from app.services.ansible_service import resolve_ssh_port`（`node_task_service` 同）。

## D4 守卫（新 `backend/tests/test_ssh_port_threading.py`）

AST 遍历 `backend/app/**/*.py`，收集对 `run_playbook` / `generic_run` / `_run_ansible_stream` / `nginx_cmd` / `statistic` / `edge_autostart` 的调用节点：

- 凡调用中含 `ssh_port=` 关键字 → 通过；
- 否则必须命中 `ALLOWLIST`（`{文件: 行内调用表达式片段: 理由}`），当前预期白名单仅 `ansible_service.py` 内部转发（`run_playbook → _run_ansible_stream` 调用处已显式传参，无需白名单）；
- 断言「白名单条目零残留」（修完的条目要从白名单删除，防过期豁免）。

## D5 回归测试

1. `generic_run` 透传：mock `run_playbook`，断言 `ssh_port=1122` 到达。
2. `cluster_edge_env` 读取（非流 + 流）与部署：mock 下游，断言 `ssh_port` = 该节点配置值。
3. `node_task_service` 一项（如 `cmd_exec_run`）：mock `run_playbook`，断言带 `node.ssh_port`。
4. `resolve_ssh_port` 优先级三档（node.ssh_port / 清单 / 22）——若既有用例已覆盖则复用。

## D6 真机受控反证

1. 选一台 SSH 22 节点，`PUT /nodes/{id}` 置 `ssh_port=1122`（仅改库，不动真实 sshd）；
2. 读取该节点 edge.env → 预期**失败**（连接被拒/超时，证明端口已透传，不再走 22）；
3. 置回 `ssh_port=null/22` → 读取恢复成功（回归正常）；
4. 同一节点上跑一次任务中心动作与节点状态查询，同样按「置 1122 失败 / 置回成功」双向验证。
