# Proposal: plugin-metadata-dual-legs（插件元数据双阶段发布：HTTP + stream）

## Why

用户实测（2026-12-09）：插件元数据 `log_process` 的配置只被推到 `PUT /edge/admin/plugin_metadata/log_process`（HTTP 阶段）。Edge 的 HTTP 与 stream 两个阶段**各有独立插件实例与独立元数据存储**（`docs/edge/user-guide/使用手册.md:1657`「开启 stream 模式时管理接口路径需加 `/stream` 前缀」；reload 见 `:1428`）。因此：

- HTTP 路由日志拿到 `logs`/`formats` 配置；
- **四层代理与 DNS 代理（stream 阶段）日志文件被创建，但格式模板从未生效**（一直用默认格式）。

同一处不对称还存在于**删除**（stream 侧残留）、**导入**（只读 HTTP 腿，stream 元数据丢失）、**漂移检测**（只对比 HTTP 腿，stream 侧被旁路修改不会报）。

## What Changes

1. **插件腿声明**（方案甲，用户裁决）：`plugin_definitions.py` 每插件增加 `metadata_legs`；`log_process = ("http","stream")`、`data_center = ("http",)`、未声明默认 `("http",)`（未来 `dns_upstream`/`dns_server` 设 `("stream",)`）。
2. **EdgeClient 双腿原语**：`RESOURCE_PATHS` 增 `stream_plugin_metadata` / `stream_plugin`；新增 `create/delete/list_plugin_metadata_stream` 与 `reload_plugins_stream`（超时/鉴权/中继/X-Edge-Target 完全复用）。
3. **双腿编排单一实现** `services/plugin_metadata_legs.py`：`legs_for / publish / delete / reload / fetch_merged`，发布端点、单删、批量删除、导入、漂移全部经它。
4. **发布/重载**：按声明逐腿写；两腿各 reload 一次（耗时不做优化，用户裁决）。
5. **删除**：单删与批量同源双腿删除。
6. **导入**：读两腿并按 `plugin_name` 合并，**以 HTTP 腿为准**，两腿内容不同则记差异告警。
7. **漂移**：两腿都采集；与候选不一致即报，差异行标注腿（`(http)` / `(stream)`）。

## 决策记录（用户裁决）

- 方案 **甲**：按插件声明适用腿，不一刀切（`data_center` 不发 stream 腿）。
- 范围：**一起做**（发布/重载/删除/导入/漂移同批）。
- **不做 404 容忍**：stream 腿任何错误（含 404）→ 该节点发布失败，错误信息带腿名。
- **不做耗时优化**：两腿各 reload 一次（测试数据阶段，耗时非问题）。
- **不做**发布差异预览的两腿矩阵（候选载荷两腿相同）。

## 明确排除

- `api/v1/edge_client.py` 的 Edge 直连调试端点（`PUT /nodes/{ip}/{port}/plugin_metadata/{name}`、`PUT .../plugins/reload`）保持**单腿 1:1 映射 Edge API**——它们是裸调试入口，不代表平台级发布语义。

## Capabilities

### 新增

- `plugin-metadata-dual-legs`：插件元数据双阶段发布契约。

## Impact

- 后端：plugin_definitions、edge_client、新 service、cluster_plugin_metadata（发布/删除）、batch_delete、edge_import_service、drift_detection；测试含既有 mock 调用次数修正。
- 无数据库 schema 变更、无前端改动（UI 与载荷形状不变）。
- 发布耗时：`log_process` 元数据发布从 ~20s 变为 ~40s（两腿各 reload），用户已知悉接受。
