# plugin-metadata-dual-legs Specification

## Purpose

插件元数据按 plugin_definitions 声明的 metadata_legs 写入 Edge HTTP 与 stream 两套独立存储：log_process 两腿、data_center 仅 HTTP。发布/删除/热载/导入/漂移全部对称双腿，任一腿失败即整体失败并标注腿名。

## Requirements

### Requirement: 插件元数据按插件声明的阶段腿发布

插件元数据发布 SHALL 按 `plugin_definitions.py` 中该插件的 `metadata_legs` 声明写入 Edge 对应阶段的接口：HTTP 腿 `PUT /edge/admin/plugin_metadata/{name}`、stream 腿 `PUT /stream/edge/admin/plugin_metadata/{name}`。任一腿失败 SHALL 使该节点发布失败，错误信息 SHALL 标注失败腿，且 SHALL 以类型化异常（`MetadataLegError`，RuntimeError 子类）抛出。写入后 SHALL 对参与的每条腿各执行一次插件热载（`PUT …/plugins/reload`）。

#### Scenario: log_process 双阶段写入

- **WHEN** 发布 `log_process` 元数据（声明两腿）
- **THEN** HTTP 与 stream 两个接口均被调用且载荷相同，随后两条腿各热载一次

#### Scenario: 仅 HTTP 阶段的插件

- **WHEN** 发布 `data_center` 元数据（声明仅 http）
- **THEN** 只调用 `/edge/admin/plugin_metadata/data_center`，不向 stream 腿发请求

#### Scenario: stream 腿失败

- **WHEN** stream 腿返回错误（含 404）
- **THEN** 该节点发布失败，抛出 `MetadataLegError`，失败信息含 `stream 腿失败` 与根因摘要


### Requirement: 插件元数据删除与读取对称双腿

插件元数据的删除（单删与批量）SHALL 对声明的每条腿各删一次；导入与漂移检测 SHALL 读取两腿并按插件名合并（以 HTTP 腿为准，两腿不一致 SHALL 产生告警/漂移标注）。

#### Scenario: 删除双腿

- **WHEN** 删除两腿插件的元数据
- **THEN** `DELETE /edge/admin/plugin_metadata/{name}` 与 `DELETE /stream/edge/admin/plugin_metadata/{name}` 均被调用

#### Scenario: 导入合并与告警

- **WHEN** 导入集群且某插件 HTTP 与 stream 腿元数据不同
- **THEN** 只生成一条平台记录（HTTP 腿内容），并输出不一致告警

#### Scenario: 漂移标注腿

- **WHEN** 某节点 stream 腿元数据与平台候选不一致而 HTTP 腿一致
- **THEN** 漂移检测报出该差异并在说明中标注 `(stream)`

### Requirement: Edge 直连调试端点保持单腿

`api/v1/edge_client.py` 的直连调试端点 SHALL 保持对 Edge 原始接口 1:1 的单腿映射，不参与双阶段编排。

#### Scenario: 直连端点不扩腿

- **WHEN** 通过直连调试端点 `PUT /nodes/{ip}/{port}/plugin_metadata/{name}` 写入
- **THEN** 只发出一次 HTTP 腿请求

### Requirement: 腿失败以逐节点明细呈现且 Edge HTML 错误页转译

发布编排（`publish_to_nodes`）SHALL 捕获 `MetadataLegError` 并记入该节点失败明细（status=failed + 原因），SHALL NOT 令其逃逸为整请求 500。Edge 管理面返回 HTML 错误页（响应非 JSON 且非密文）时，EdgeClient SHALL 将异常消息转译为简洁中文——`Edge 管理面返回 HTML 错误页——常见于该节点未启用对应功能（如 stream 模式未开启）或管理面异常`——SHALL NOT 在异常消息中携带整页 HTML。

#### Scenario: stream 腿失败呈现为逐节点明细

- **WHEN** 某节点的 stream 腿写入抛出 `MetadataLegError`
- **THEN** 该节点记录为 failed 且原因含 `stream 腿失败`，其余节点照常处理，请求整体不产生 500

#### Scenario: HTML 错误页转译为简洁中文

- **WHEN** Edge 管理面返回 500 且响应体为 HTML 错误页（非 JSON、非密文）
- **THEN** 平台抛出的异常消息含「HTML 错误页」与可能原因提示，且不含 `<!DOCTYPE` 等原始 HTML
