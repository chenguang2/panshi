# Tasks

## 1. TDD 红灯

- [x] 1.1 `tests/test_metadata_leg_error_surfacing.py` 新增：类型化异常 / HTML 转译（不含 DOCTYPE）/ publish_to_nodes 逐节点呈现
## 2. 实现（绿灯）

- [x] 2.1 `plugin_metadata_legs.py`：`MetadataLegError(RuntimeError)` + publish/delete/reload 三处替换
- [x] 2.2 `edge_client.py` `_request` 兜底：HTML 错误页转译为简洁中文（含可能原因）
- [x] 2.3 `edge_sync.py` `publish_to_nodes` 捕获 `MetadataLegError`
## 3. 验证

- [x] 3.1 新测试全绿；`test_plugin_metadata_dual_legs.py` 回归全绿
- [x] 3.2 `npx vue-tsc` 不涉及（纯后端）；后端相关域测试（test_edge_client* / test_plugin_metadata*）全绿
