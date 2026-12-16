# Proposal

## Why

2026-12-15 上海局实测：插件元数据 `log_process` 发布失败报「服务器内部错误」。根因两层：① 节点 61.22 的 Edge 未启用 stream 模式（`nginx.conf` 注释了 `nginx_stream.conf` include，stream monitor sock 不存在），stream 腿 PUT 收到 Edge 的 **500 + HTML 错误页**；② 平台侧 `plugin_metadata_legs` 把腿失败包装成 `RuntimeError` 且消息塞入整页 HTML，`publish_to_nodes` 只捕 `EdgeConnectionError/EdgeAPIError`——RuntimeError 逃逸为整请求 500，本应呈现的逐节点失败明细（用户裁决的「任一腿失败即整体失败并标注腿名」语义）完全没有展示。

用户裁决：做平台侧修复（A）；节点侧启用 stream 模式（B）由用户手工执行。

## What Changes

- `plugin_metadata_legs.py`：腿失败改用类型化异常 `MetadataLegError(RuntimeError)`（publish/delete/reload 三处；消息格式不变，兼容既有 RuntimeError 捕获方）
- `edge_client.py` `_request` 兜底分支：Edge 返回 HTML 错误页（非 JSON、非密文）时转译为简洁中文——`Edge 管理面返回 HTML 错误页——常见于该节点未启用对应功能（如 stream 模式未开启）或管理面异常`，不再把整页 HTML 塞进异常消息
- `edge_sync.py` `publish_to_nodes` 逐节点捕获 `MetadataLegError` → 记入节点失败明细（status=failed + reason），不再逃逸
- 测试：类型化异常 / HTML 转译（不含 DOCTYPE）/ publish_to_nodes 逐节点呈现

## Capabilities

### New Capabilities

### Modified Capabilities

- `plugin-metadata-dual-legs`: 腿失败 SHALL 抛类型化异常并以逐节点失败明细呈现；Edge HTML 错误页响应 SHALL 转译为简洁中文（含可能原因提示）。
