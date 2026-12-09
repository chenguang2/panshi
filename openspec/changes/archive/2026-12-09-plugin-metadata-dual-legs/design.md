# Design: plugin-metadata-dual-legs

## D1 腿声明（单一事实源）

`backend/app/config/plugin_definitions.py` 每个插件字典增加可选键：

```python
"metadata_legs": ("http", "stream")   # log_process
"metadata_legs": ("http",)            # data_center
# 未声明 = ("http",)  ← 保持其余插件现状不变
```

读取函数（放在 `plugin_metadata_legs.py`，避免各处自行解析）：

```python
def legs_for(plugin_name: str) -> tuple[str, ...]:
    """返回该插件元数据应写入的阶段腿；未知插件默认 ("http",)。"""
```

## D2 EdgeClient 原语

```python
RESOURCE_PATHS = {
    ...
    "plugin_metadata":        "/edge/admin/plugin_metadata",
    "plugin":                 "/edge/admin/plugins",
    "stream_plugin_metadata": "/stream/edge/admin/plugin_metadata",
    "stream_plugin":          "/stream/edge/admin/plugins",
}

def create_plugin_metadata_stream(name, data):  return self.api("stream_plugin_metadata", "update", name, data)
def delete_plugin_metadata_stream(name):        return self.api("stream_plugin_metadata", "delete", name)
def list_plugin_metadata_stream():              return self.api("stream_plugin_metadata", "list")
def reload_plugins_stream():                    self._request("PUT", "/stream/edge/admin/plugins/reload", {}, timeout=30.0)
```

其余（节点寻址、`X-API-KEY`、`X-Edge-Target`、中继路由、错误转译）全部复用既有链路。

## D3 编排单一实现 `services/plugin_metadata_legs.py`

```python
LEG_LABEL = {"http": "HTTP", "stream": "stream"}

async def publish(client, plugin_name, data) -> dict:
    """逐腿写入；任一腿异常 → 抛 RuntimeError("<leg> 腿失败：<原错误>")"""

async def delete(client, plugin_name) -> dict:
    """逐腿删除，语义同 publish"""

async def reload(client, legs) -> dict:
    """按参与本次写入的腿各 reload 一次（http → /edge/admin/plugins/reload；
    stream → /stream/edge/admin/plugins/reload）"""

async def fetch_merged(client) -> list[dict]:
    """两腿列表按 plugin_name 合并（导入/漂移用）：HTTP 腿为准；
    两腿内容不同 → 返回条目附带 warning 文本（含插件名与腿名）"""
```

失败语义（用户裁决：不做 404 容忍）：任一条腿抛错即整条失败，异常消息前缀腿名，如
`stream 腿失败：Edge 管理面请求失败（404）…`；`publish_resource` 既有的逐节点异常捕获会把该消息写入该节点失败明细。

## D4 调用面接入

| 位置 | 改法 |
|---|---|
| `cluster_plugin_metadata.publish_plugin_metadata` | `publish_fn=lambda c: legs.publish(c, plugin_name, edge_data)`；`post_publish_fn=lambda c: legs.reload(c, legs_for(plugin_name))` |
| `cluster_plugin_metadata.delete_plugin_metadata`（单删） | `lambda client, name: legs.delete(client, name)`（经 `edge_sync.delete_on_nodes`） |
| `services/batch_delete.py` `KINDS["plugin_metadata"].edge_delete` | 同单删改调 `legs.delete` |
| `edge_import_service` 计数与取数（`:156`/`:256`） | 改用 `legs.fetch_merged(client)`；差异告警并入既有 `warnings` 通道 |
| `drift_detection._collect_edge_lists_for_node` | `plugin_metadata` 走 `legs.fetch_merged`，条目带腿标记；diff 行 reason 追加 `(http)`/`(stream)` |

Edge 直连调试端点（`api/v1/edge_client.py`）**不改**，保持 1:1 裸映射。

## D5 漂移与导入的形状

- 漂移采集：`plugin_metadata` 条目统一成 `{plugin_name: {"http": cfg|None, "stream": cfg|None}}`，`normalize` 取两腿中**与基线等价的那一腿**判定；两腿都与基线不同 → 报漂移并标腿。
- 导入合并：`config_data` 取 HTTP 腿内容（缺失时取 stream 腿）；两腿不一致记 `插件 xxx 的 HTTP/stream 元数据不一致，已按 HTTP 腿导入` 告警。
- 发布差异预览：候选载荷不变（两腿同发），矩阵行来自漂移采集结构，仅多出腿后缀（无 UI 改动）。

## D6 测试

1. `legs_for`：log_process 两腿、data_center 仅 http、未知插件默认 http；守卫断言声明存在。
2. `publish`：两腿均被调用且顺序 http→stream；stream 失败 → 异常含 `stream 腿失败`；data_center 只调 http。
3. `delete`：单删/批量均两腿（mock 计数）。
4. `reload`：按腿各一次；data_center 只 reload http。
5. `fetch_merged`：仅 http 存在 / 仅 stream 存在 / 两腿不同（以 http 为准 + warning）。
6. 漂移：单节点 stream 腿被旁路修改 → 报漂移且 reason 含 `(stream)`；两腿一致 → 不报。
7. 既有测试修正：`test_plugin_metadata_publish_status` / `test_edge_client_api` / `test_cluster_delete_edge` 等对调用次数的断言。

## D7 真机验收

1. 在可达集群发布 `log_process` 元数据；
2. 直接 GET 两腿：`/edge/admin/plugin_metadata/log_process` 与 `/stream/edge/admin/plugin_metadata/log_process` 内容一致；
3. 四层代理有流量时，节点 `logs/process.stream.log` 按配置的 formats 输出（含 traceid 等字段）；
4. 删除元数据后两腿均 404；
5. 导入该集群：插件元数据只出现一条 `log_process`，内容与 HTTP 腿一致。

> 本机若无可达 Edge 管理面，1–4 以「双腿调用载荷断言 + 服务端日志」替代，并在报告披露。
