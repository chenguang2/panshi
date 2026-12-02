# actionable-error-copy Specification

## Purpose

规范后端用户可见错误文案（HTTP detail 与经其透传的前端提示/日志）的中文可行动标准：每条错误说清「哪里坏了 + 下一步做什么」，禁止底层英文异常文本裸露到界面。覆盖连接类失败、openssl 证书生成失败、参数校验失败与 404/500 兜底四类场景，并以源码守卫钉死英文模式清零。

## ADDED Requirements

### Requirement: 连接类失败文案中文可行动

EdgeClient 的连接类失败（超时、连接被拒、DNS 失败）产生的 `EdgeConnectionError` 消息 SHALL 为中文主句，包含目标地址（ip:port）定位与可行动的下一步提示；「该区域中继已禁用，直连通常不可达」的附注逻辑 SHALL 保持不变。

#### Scenario: 直连超时

- **WHEN** 对节点 Edge 管理面的 HTTP 请求超时
- **THEN** detail 为中文句式（含目标 ip:port、「超时」字样与下一步提示，如「检查节点网络与 Edge 服务状态」）
- **AND** 不再出现 "Request to … timed out" 英文模板

#### Scenario: 直连被拒

- **WHEN** TCP 连接被拒绝（ConnectError）
- **THEN** detail 为中文句式（含目标 ip:port 与「连接失败/无法建立连接」表述），不再出现 "Failed to connect to …" 英文模板

#### Scenario: 区域中继被禁用

- **WHEN** 该集群挂接区域的中继被禁用且走直连
- **THEN** 中文主句后附「（该区域中继已禁用，直连通常不可达）」附注

### Requirement: openssl 证书生成失败文案中文可行动

cert_generator 各 openssl 子命令失败抛出的 RuntimeError 消息 SHALL 为中文主句（说明哪个环节失败），openssl 的原始 stderr SHALL 作为诊断附录保留（可截断），不得裸露 "RSA key generation failed" 等英文模板为主文案。

#### Scenario: CA 根证书生成失败

- **WHEN** generate_ca_certificate 的 openssl 子命令返回非零
- **THEN** detail 主句为中文（指明生成环节），后附 openssl stderr 诊断附录

### Requirement: 参数校验失败文案中文可行动

端点手写的参数校验失败 detail SHALL 为中文并列举合法取值；不得出现 "Invalid type. Valid: …"、"Not Found" 等英文兜底文案。

#### Scenario: metrics 统计类型非法

- **WHEN** /metrics/* 端点收到不在合法集合内的 stats_type/comparison_type/health_type
- **THEN** detail 为中文（说明参数无效并列出全部合法取值）

#### Scenario: 未知 API 路径兜底

- **WHEN** 请求命中 `/api/{rest}` 兜底路由（404）
- **THEN** detail 为中文（说明接口不存在并给出下一步建议），不再返回 "Not Found"

### Requirement: 英文裸 detail 模式清零（源码守卫）

后端 `app/` 源码 SHALL 不再包含 `detail=str(e)`、`detail=f"Connection failed: …"`、`detail="Not Found"`、`detail=f"Invalid type. …"` 四类英文直出模式；守卫测试 SHALL 对上述模式断言零命中（已中文点位白名单式登记，见变更 design 的分类表）。

#### Scenario: 守卫扫描

- **WHEN** 守卫测试扫描 `app/` 全部 Python 源码
- **THEN** 四类英文模式零命中，已中文点位保持原样
