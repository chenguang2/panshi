# ssh-port-threading Specification

## Purpose

节点维度 SSH / ansible 调用必须使用节点配置的 SSH 端口（`resolve_ssh_port(node)`：node.ssh_port → 清单 ansible_port → 22）。22 是兜底值而非目标端口；所有调用点必须显式透传，服务层封装不得在中间丢弃，源码守卫防止新路径漏传。

## Requirements

### Requirement: 节点维度 SSH 调用必须使用节点配置的 SSH 端口

所有面向节点的 SSH / ansible 调用 SHALL 以 `resolve_ssh_port(node)` 解析出的端口执行（优先级：`node.ssh_port` → 清单 `ansible_port` → 22），SHALL NOT 依赖默认 22 兜底来连接已配置非标准端口的节点。覆盖范围 SHALL 包括：edge.env 读取与部署、节点状态查询、任务中心各动作（执行脚本/分发文件/安装类/nginx/统计）、四层端口探测、Edge 自启动管理。

服务层封装（`generic_run` / `nginx_cmd` / `statistic` / `install_openresty` / `install_edge` / `edge_autostart`）SHALL 提供 `ssh_port` 参数并透传至 `run_playbook` / `_build_ssh_cmd`，不得在中间层丢失。

新增节点维度 SSH 调用点 SHALL 显式携带 `ssh_port=`（源码守卫强制）。

#### Scenario: 非标准端口节点读取 edge.env

- **WHEN** 节点 `ssh_port=1122` 且 sshd 监听 1122
- **THEN** 读取/部署 edge.env 经 1122 成功（不再以 22 连接）

#### Scenario: 任务中心动作使用节点端口

- **WHEN** 对 `ssh_port=1122` 的节点执行任务中心动作（执行脚本/分发/安装类）
- **THEN** 全部经 1122 执行

#### Scenario: 端口未配置保持现状

- **WHEN** `node.ssh_port` 为空且清单无 `ansible_port`
- **THEN** 与既有行为一致（22）

#### Scenario: 新增调用点漏传被守卫拦截

- **WHEN** 新增节点维度 SSH 调用未携带 `ssh_port`
- **THEN** `test_ssh_port_threading.py` 守卫失败并指出文件与调用
