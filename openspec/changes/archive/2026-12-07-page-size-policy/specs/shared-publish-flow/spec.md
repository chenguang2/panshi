## MODIFIED Requirements

### Requirement: 确认弹窗节点清单全量拉取

删除/发布确认弹窗的 Edge 节点清单 SHALL 经共享「全量拉取集群节点」工具分页循环拉取（后端单页上限由 `features.yaml limits.page_size_max` 决定，默认 500；total 超限时续拉后续页直至取全）；SHALL NOT 依赖后端默认 `page_size=20` 静默截断，也 SHALL NOT 以单页（无论 20 还是 500，或配置后的任一上限值）充当全量——超出单页即截断且无提示。

#### Scenario: 大集群节点清单完整

- **WHEN** 集群节点数超过单页上限（默认 20 或配置的上限）并打开删除/发布确认弹窗
- **THEN** 节点清单 SHALL 列出全部节点（分页循环拉取，多页结果合并）

#### Scenario: 分页拉取中途失败

- **WHEN** 全量拉取循环中任一页请求失败
- **THEN** 弹窗 SHALL 进入错误态（复用既有错误展示与重新加载出口），SHALL NOT 以部分节点清单静默继续

#### Scenario: 删除与发布链路共用

- **WHEN** 独立页删除入口（如 RouteList `deleteRoute`）、Tab 删除链路（`useClusterResourceCore.proceedDelete` 的节点装载）或发布确认（PublishConfirmModal）拉取节点
- **THEN** SHALL 一律走共享全量拉取工具（SHALL NOT 各自内联单页请求）
