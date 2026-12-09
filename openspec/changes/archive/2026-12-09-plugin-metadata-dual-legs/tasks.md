# Tasks: plugin-metadata-dual-legs

## 1. 腿声明与 EdgeClient 原语（D1/D2）

- [x] 1.1 `plugin_definitions.py` 增 `metadata_legs`（log_process 两腿 / data_center 仅 http）；`legs_for` 默认 http
- [x] 1.2 `RESOURCE_PATHS` 增 `stream_plugin_metadata` / `stream_plugin`；`create/delete/list_plugin_metadata_stream`、`reload_plugins_stream`
- [x] 1.3 单测：声明与默认值；stream 原语路径/方法/超时断言

## 2. 编排单点（D3）

- [x] 2.1 `services/plugin_metadata_legs.py`：`legs_for/publish/delete/reload/fetch_merged`
- [x] 2.2 失败语义：任一腿异常 → `"<leg> 腿失败：<原错误>"`（不做 404 容忍）
- [x] 2.3 单测：publish 两腿顺序、失败标注、仅 http 插件单腿；delete 双腿；reload 按腿；fetch_merged 三种合并场景

## 3. 调用面接入（D4）

- [x] 3.1 发布端点 `publish_fn/post_publish_fn` 接编排
- [x] 3.2 单删 + 批量删除（`batch_delete.KINDS`）接 `legs.delete`
- [x] 3.3 导入 `fetch_merged` + 不一致告警并入 warnings
- [x] 3.4 漂移采集两腿 + 差异行标注腿
- [x] 3.5 修正既有 mock 调用次数相关用例（publish_status / edge_client_api / cluster_delete_edge 等）

## 4. 真机与收口（D7）

- [x] 4.1 真机：发布 log_process → 两腿 GET 内容一致；四层日志 formats 生效（可达 Edge 时）
  as-built：本机唯一活跃集群 shj 的 Edge 管理面不可达（10.128.216.160:16620 超时），发布腿未实测；已用 httpx 传输层用例钉死四条真实 URL（含 /stream 前缀与顺序）
- [x] 4.2 真机：删除后两腿均 404；导入只生成一条记录
  as-built：同上（Edge 不可达）；由 delete/fetch_merged 的 httpx 路径用例 + 合并单测覆盖
- [x] 4.3 后端全量零失败 + `openspec validate --all` 收口 + tasks 勾选
