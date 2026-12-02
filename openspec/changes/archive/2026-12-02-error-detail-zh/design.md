# Design

## Context

点位分类表（2026-12-02 现场 grep 实测，见 proposal）：

| 组 | 点位 | 现状 | 处置 |
|---|---|---|---|
| A1 | edge_client.py(svc) `_request` :270-272、`raw_put` :357-360、`delete` :714-715 | "Request to {url} timed out: {e}" / "Failed to connect to {url}: {e}" 英文模板 | 中文模板（保留 url 与 relay-disabled 附注） |
| A2 | api/v1/edge_client.py :186,199,212,224,236,251,263,276 | `detail=f"Connection failed: {str(e)}"` | 「连接失败：」（:174 中文前缀版即样板） |
| A3 | cert_generator.py :221,234,247,317,358,520 等 ~10 处 | "{ALGO} key generation failed: {stderr}" | 中文主句 + stderr 附录 |
| A4 | metrics.py :117,161,260 | "Invalid type. Valid: …" | 中文 + 合法值列举 |
| A5 | main.py :235 | "Not Found" | 中文兜底 |
| B | database ×3、node_tasks ×2、relay ×2、publish_preview ×1、metrics str(e) ×10、edge_client.py:174、cluster_edge_env.py:80 | raise 源本身中文（RelayInitError/FILTER_USAGE_HINT/迁移方向/编码检测/dns_wan 校验） | **零改动**（逐点核验登记于 tasks） |

约束：行为冻结下的文案变更 = XL-06 已登记契约候选，用户已批准立项；除本表 A 组外不得顺手改任何其他文案。前端零改动（拦截器直显 detail）。

## Goals / Non-Goals

**Goals:** A 组五点转译；源码守卫钉死英文模式清零；4 个代表性场景用例（RED 先行）。

**Non-Goals:** FastAPI Query `pattern` 的 422 pydantic 英文消息（需自定义校验器，范围外登记）；`EdgeEncryptionError` PKCS7 内部文本（不直达用户）；B 组点位（已合规）。

## Decisions

**D1 · EdgeClient 连接文案在 raise 站点就地中文化（3 个方法 6 个表达式）。**
主句形态：`Edge 管理面请求超时：{url}（检查节点网络与 Edge 服务状态后重试）` / `无法连接 Edge 管理面：{url}（检查节点网络、防火墙与 Edge 服务状态）`；`_conn_error_msg` 的 relay-disabled 附注逻辑原样保留。拒绝替代：① 在 37 个调用面逐点包一层中文化——复制 37 份胶水、且前端 toast/发布日志/relay_health 各自拼接仍漏；② 全局异常映射注册表——新抽象层，且各异常语义不同、映射表迟早变杂物间；③ 只改 `__str__`——EdgeConnectionError 被上层 f-string 拼接的形态各异，改模板是最小且唯一的源头。

**D2 · cert_generator 失败模板中文化 + stderr 附录。**
形态：`CA 根证书自签失败（openssl）：{stderr 摘要}（下一步：检查 openssl 环境与算法参数）`。stderr 原文是诊断价值（openssl 用户的排障依据），保留但截断（≤500 字符，与 CommandLogEntry 的 :500 截断惯例一致）。拒绝替代：把 stderr 塞进日志不打给用户——界面排障需要这份原文。

**D3 · metrics Invalid type 三处改中文。**
形态：`stats_type 无效，可选：{合法值列表}`（参数名随三处各自语义）。拒绝替代：统一改成一句通用文案——三处参数名不同，泛化后丢失「哪里坏了」。

**D4 · main.py 404 兜底中文。**
形态：`接口不存在：/api/{rest}（请检查请求地址，或刷新页面获取最新菜单）`。

**D5 · 源码守卫钉死四类模式清零。**
新增 `backend/tests/test_error_copy_guard.py`：扫描 `app/` 全部源码断言 `detail=str(e)` / `Connection failed` / `"Not Found"` / `Invalid type.` 零命中。已知合法白名单：B 组点位的中文 detail 不匹配上述模式（天然免疫）；`_conn_error_msg` 的中文模板含「连接失败」中文词、不匹配英文 `Connection failed`。拒绝替代：仅写行为用例——行为用例只钉已改的点，守卫钉住的是整个模式类（防止未来新增第 20 个 detail=str(e)）。

**D6 · B 组零改动原则。**
已中文点位哪怕格式不统一（有的带句号有的不带）也**不顺手统一**——那是另一轮文案打磨，不在本变更授权内。

## Risks / Trade-offs

- **连接文案变化的外部依赖**：`tests/test_edge_client_timeout.py` / `test_relay_routing.py` 断言的可能是英文模板子串（如 "timed out"）——实施第一步先 grep 这两个文件（及 `_conn_error_msg` 的测试引用）列断言反转清单，随文案同步更新（守卫/测试是契约，允许同步但须逐条说明）。
- **前端对 detail 的字符串匹配**：前端是否有 `includes('Connection failed')` 类匹配？实施前 grep 前端确认（interceptor 直显 + 已知结构化码仅 default_password_change_required/迁移锁，预期无此类匹配，但必须 grep 证实）。
- **stderr 截断长度**：500 字符与现有 CommandLogEntry 惯例一致。

## Open Questions

无——文案逐字稿在 tasks.md 各条目给出，批准时可逐条改。
