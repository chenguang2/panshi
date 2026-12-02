# Proposal

## Why

XL-06（fullstack-refactor-fullplatform 阶段 0 登记）：后端多处把底层异常文本直出给用户——`EdgeClient` 连接失败文案源头是英文（"Request to … timed out" / "Failed to connect to …"，37 个接口 surface + 前端 toast/发布日志全量透传）、cert_generator 的 openssl 失败文案全英文（"RSA key generation failed: …"）、metrics 参数校验 "Invalid type. Valid: …"、全局 404 兜底 "Not Found"。违反主控提示词 4.3.2「后端错误 detail 与前端提示均为中文、可行动（说清哪里坏了 + 下一步做什么）」。经现场重测，28 处口径实为「英文源头 ~20 处 + 已中文 ~19 处」，本变更只动英文源头。

## What Changes

- **单点 1 · EdgeClient 连接文案中文化**：`_request`/`raw_put`/`delete` 的超时与连接失败模板（"Request to {url} timed out: {e}"、"Failed to connect to {url}: {e}"）改为中文（保留 ip:port 定位与「区域已禁用」附注逻辑），37 个透传面（发布/删除/连接测试/漂移/中继健康/edge-env）一次性收益。
- **单点 2 · cert_generator openssl 失败模板中文化**：~10 处 `RuntimeError(f"... failed: {stderr}")` 改中文主文案 + stderr 原文作诊断附录（openssl 原始输出保留，主句可行动）。
- **逐点**：`api/v1/edge_client.py` 的 `detail=f"Connection failed: {str(e)}"`（~8 处）改「连接失败：」；`metrics.py` 三处 "Invalid type. Valid: …" 改中文（列出可选值）；`main.py:235` "Not Found" 改中文 404。
- **已中文点位零改动**（逐点核验后登记）：database ×3（迁移方向校验）、node_tasks ×2（编码检测/任务校验）、relay ×2（RelayInitError）、publish_preview ×1（dns_wan 校验）、metrics `detail=str(e)` ×10（FILTER_USAGE_HINT 中文）、edge_client.py:174 与 cluster_edge_env.py:80（中文前缀版）。
- **源码守卫**：新增守卫测试钉死英文模式清零（`detail=str(e)`、`Connection failed`、`"Not Found"`、`Invalid type.`）。
- **范围外登记**：FastAPI Query `pattern` 校验的 422 英文消息（pydantic 层，需自定义校验器，另行立项）；`EdgeEncryptionError` 的 PKCS7 内部异常文本（不直达用户）。

## Capabilities

### New Capabilities

- `actionable-error-copy`：后端用户可见错误文案的中文可行动约定——连接类失败、openssl 生成失败、参数校验失败、404/500 兜底四类场景的错误 detail 形态与英文模式禁令。

### Modified Capabilities

（无既有能力覆盖错误文案主题）

## Impact

- 后端：`services/edge_client.py`（连接模板 ~6 个 raise 表达式）、`services/cert_generator.py`（~10 个 RuntimeError）、`api/v1/edge_client.py`（~8 处 detail 前缀）、`api/v1/metrics.py`（3 处）、`main.py`（404 兜底）
- 前端：零改动（拦截器直显 detail，后端中文化后页面自动中文）
- 测试：新增源码守卫 + 4 个代表性场景用例（SSL 生成 500 / metrics 400 / Edge 连接 503 / 404 兜底）；全量回归
- 运维面：无
