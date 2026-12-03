# Proposal: modal-scroll-redesign（首批 ①②③⑤）

## Why

2026-12-03 全站弹窗纵向滚动普查（Playwright 真实渲染，1366×768 + 1600×900 双视口，32 弹窗全量）发现 6 个弹窗内容超高出现纵向滚动条，字段被截断、页脚不可见；用户在节点管理「添加节点」实测报告同类问题。本批先落地用户已逐项批准设计的 4 个：①节点添加/编辑、②集群新建/编辑、③SSL 生成证书、⑤集群详情（④用户弹窗、⑥四层/DNS 向导属后续批次，另批立项）。

设计与前后对照稿（已批准）：`docs/ui/tmp/modal-scroll-redesign-mockups.html`；普查数据：`docs/ui/tmp/results-*.json`、`docs/ui/tmp/modal-survey.mjs`。

## What Changes

- **NodeFormModal**（①）：body 8 个字段全宽竖排 → 4 行两栏（复用全局 `.form-row`），语义配对：所属集群│状态 / IP│SSH端口 / 服务端口│管理端口 / OpenResty路径│Edge路径；**状态由下拉改为「启用│禁用」分段选择**（二值字段，~140px 不拉伸、保持半宽列节奏），禁用后果说明整行置于该行下方；实测 body 621px→约 330px，768 满高收纳
- **ClusterFormModal**（②）：6 字段竖排 → 名称│显示名称、分组│所属区域两行两栏，Admin Key / 描述保持全宽；实测 body 580px→约 380px
- **SslGenerateDialog**（③）：算法/集群/CA 三个半宽悬挂行 → 5 行两栏（算法│集群、**签发 CA│有效期**、名称│CN、O│OU、双 SAN），CA 提示压单行；宽度升为 m-lg 档（800px，用既有 `.modal-wide` 类别）；「高级选项」折叠行加内容摘要（mTLS · 客户端证书），折叠结构与默认态不变；实测 body 756px→约 420px，768 满高收纳（RSA 展开高级选项仍收纳；国密 mTLS 全展开为唯一允许内滚状态）
- **ClusterDetailModal**（⑤）：10 行详情单栏 → 短值行两栏（新增 scoped `.detail-grid`，label 列 110→88px），描述保持全宽，资源统计不变；实测 body 614px→约 420px
- **守卫**：新增 e2e `modal-fit.spec.ts`（1366×768 四弹窗断言 `.modal-body` 零纵向滚动），防止回归
- 不改弹窗壳解剖（AGENTS #25 四件套）、不改数据流/校验逻辑/提交行为；无新增 CSS 档位（`.form-row` 既有）

## Capabilities

**Modified Capabilities**:

- `modal-shell` — 新增需求「内容满高收纳」：首批四弹窗（节点表单/集群表单/SSL 生成/集群详情）在 1366×768 标准视口 SHALL 无纵向滚动条；状态分段选择形态；高级选项折叠行内容摘要。壳解剖/头部/尺寸档既有需求不变。

**New Capabilities**: 无。

## Impact

- `frontend/src/components/NodeFormModal.vue`、`ClusterFormModal.vue`、`SslGenerateDialog.vue`、`ClusterDetailModal.vue` — 模板布局重排 + 少量 scoped CSS
- `frontend/e2e/modal-fit.spec.ts` — 新增守卫 spec
- 既有测试选择器按需同步（`node-form-*` 类名保留作为测试锚点；SslGenerateDialog / ClusterDetailModal 既有组件测试核对）
- 不触及后端、API、依赖
