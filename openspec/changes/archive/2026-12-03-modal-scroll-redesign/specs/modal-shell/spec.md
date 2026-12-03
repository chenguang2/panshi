## ADDED Requirements

### Requirement: 内容满高收纳（首批四弹窗）

视图级弹窗内容超高时 SHALL 通过 body 内部布局重排实现满高收纳，而不是依赖 `.modal-body` 的 `overflow-y: auto` 出纵向滚动条。首批覆盖四个弹窗：节点添加/编辑（NodeFormModal）、集群新建/编辑（ClusterFormModal）、SSL 生成证书（SslGenerateDialog，高级选项折叠态）、集群详情（ClusterDetailModal）——在 1366×768 视口打开时 `.modal-body` SHALL 无纵向滚动（`scrollHeight <= clientHeight`）。

- 表单字段重排 SHALL 复用全局 `.form-row` 两栏原语，语义配对成行；长字段（Admin Key、描述）SHALL 保持全宽；SHALL NOT 以缩字号、缩控件高度、隐藏字段为收纳手段。
- 节点表单的「状态」为二值字段（启用/禁用），SHALL 使用「启用│禁用」分段选择（不拉伸、保持半宽列节奏），SHALL NOT 使用下拉；禁用后果说明 SHALL 整行置于该字段行下方。所属集群 SHALL 保持半宽与左列对齐。
- 节点/集群表单的全部既有测试锚点类名（`node-form-*` 等）、v-model 绑定、校验错误展示 SHALL 保持不变。
- SSL 生成证书 SHALL 升为 m-lg 宽度档；签发 CA SHALL 与有效期同行（SHALL NOT 独占整行）；「高级选项」折叠行 SHALL 带内容摘要（mTLS · 客户端证书）；折叠结构、默认折叠态与全部 v-model SHALL 保持不变。高级选项展开态不在本需求收纳范围内（国密 mTLS 全展开为允许滚动的例外状态）。
- 集群详情的短值详情行 SHALL 两栏展示（scoped `.detail-grid`），描述 SHALL 保持全宽；资源统计区 SHALL 不变。

#### Scenario: 节点弹窗满高收纳

- **WHEN** 1366×768 视口打开「添加节点」弹窗
- **THEN** 字段呈 4 行两栏，`.modal-body` 无纵向滚动；状态为「启用│禁用」分段选择，所属集群保持半宽

#### Scenario: 集群弹窗满高收纳

- **WHEN** 1366×768 视口打开「新建集群」弹窗
- **THEN** 名称│显示名称、分组│所属区域两行两栏，Admin Key 与描述全宽，`.modal-body` 无纵向滚动

#### Scenario: SSL 生成证书折叠态满高收纳

- **WHEN** 1366×768 视口打开「生成证书」弹窗（高级选项折叠）
- **THEN** 算法│集群、签发 CA│有效期、名称│CN、O│OU、双 SAN 呈 5 行两栏，弹窗宽度为 m-lg 档，「高级选项」折叠行带内容摘要，`.modal-body` 无纵向滚动

#### Scenario: 集群详情满高收纳

- **WHEN** 1366×768 视口打开任一集群的「详情」弹窗
- **THEN** 短值详情行两栏、描述全宽、资源统计不变，`.modal-body` 无纵向滚动

#### Scenario: 回归守卫

- **WHEN** 运行 `npx playwright test modal-fit`（E2E）
- **THEN** 四弹窗在 1366×768 的零纵向滚动断言全部通过；任一改动使内容重新超高时该 spec 变红
