# Tasks

> 执行口径：TDD（每项先 RED 用例或反转清单先行）；每批独立提交；文案逐字稿写在任务描述里，批准时可逐条改。
> 通用验证：`cd backend && uv run pytest <定向> -q`；收口全量 + `openspec validate --all`。
> 回滚方式：各批 git revert（批次间无耦合）。

## 1. 侦察与断言反转清单（只读）

- [x] 1.1 grep `tests/test_edge_client_timeout.py`、`tests/test_relay_routing.py`、`tests/test_edge_client_api.py` 对英文模板子串（"timed out"/"Failed to connect"/"Connection failed"）的断言 → 列反转清单（逐条说明随文案同步的理由）
- [x] 1.2 grep `frontend/src` 对 "Connection failed"/"timed out"/"Invalid type"/"Not Found" 的字符串匹配 → 确认前端无依赖（预期仅直显）

## 2. D1 · EdgeClient 连接文案中文化（单点 1）

> 影响文件：`app/services/edge_client.py`（_request ×2、raw_put ×2、delete ×2 共 6 个 raise 表达式）
> 行为变化：错误文案（XL-06 已批准契约候选）；detail 结构/状态码不变
> 验证：`uv run pytest tests/test_edge_client_timeout.py tests/test_relay_routing.py tests/test_edge_client_api.py -q`（含 1.1 反转清单同步）+ 新增 RED 用例（503 detail 中文断言）
> 回滚：revert 本批提交
> 预计行数：±10

- [x] 2.1 RED：test_edge_client_api 补用例断言连接失败 detail 含「无法连接/超时」中文字样（当前英文 → 红）
- [x] 2.2 GREEN：模板改 `Edge 管理面请求超时：{url}（检查节点网络与 Edge 服务状态后重试）` / `无法连接 Edge 管理面：{url}（检查节点网络、防火墙与 Edge 服务状态）`；`_conn_error_msg` 附注逻辑不动
- [x] 2.3 按 1.1 清单同步既有断言（逐条注明理由）

## 3. D2 · cert_generator openssl 失败模板（单点 2）

> 影响文件：`app/services/cert_generator.py`（~10 个 RuntimeError）
> 行为变化：错误文案；主句中文 + stderr 截断（≤500 字符）附录
> 验证：`uv run pytest tests/test_ssl.py tests/test_ssl_preview.py tests/test_ca_multi_algorithm.py -q`（按实际覆盖文件）+ 新增 RED 用例（SSL 生成 500 detail 中文断言，mock openssl 失败）
> 回滚：revert 本批提交
> 预计行数：±25

- [x] 3.1 RED：mock openssl 非零退出 → 断言 500 detail 主句中文（当前 "RSA key generation failed" → 红）
- [x] 3.2 GREEN：~10 处模板改「{环节}失败（openssl）：{stderr≤500}（下一步：检查 openssl 环境与算法参数）」形态

## 4. A2/A4/A5 · api 层逐点

> 影响文件：`app/api/v1/edge_client.py`（~8 处前缀）、`app/api/v1/metrics.py`（3 处）、`main.py`（404）
> 行为变化：错误文案；状态码不变
> 验证：定向 `uv run pytest tests/test_edge_client_api.py tests/test_metrics*.py tests/test_api_fallback*.py -q`（按实际覆盖文件）+ 新增 404/metrics RED 用例
> 回滚：revert 本批提交
> 预计行数：±15

- [x] 4.1 RED：/api/未知路径 404 detail 中文断言；metrics 非法 stats_type 400 中文断言（当前红）
- [x] 4.2 GREEN：`Connection failed: ` → `连接失败：`（8 处）；`Invalid type. Valid: X` → `{参数名}无效，可选：X`（3 处，参数名分别对应三端点语义）；`"Not Found"` → `接口不存在：/api/{rest}（请检查请求地址，或刷新页面获取最新菜单）`
- [x] 4.3 D5 守卫：新增 `tests/test_error_copy_guard.py` 扫 `app/` 断言四类模式零命中（`detail=str(e)`、`Connection failed`、`"Not Found"`、`Invalid type.`）

## 5. 收口

- [x] 5.1 全量 `uv run pytest -q`（对照 3263 基线只增不减）+ `openspec validate --all`
- [x] 5.2 提交（或按批分三次提交：2/3/4 组各自独立）并 push；汇报附命令原文 + 退出码 + 用例数
