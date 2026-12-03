# Proposal

## Why

全站表单校验有两种形态（2026-12-02 审计「表单校验双模式」）：

- **手写 `formErrors` + `.form-error` 行**：10 个表单（RelayGateways / UserList / StreamProxyFormWizard / SslFormDrawer / PluginEntityFormModal / ClusterFormModal / StaticResourceFormModal / DnsQueryFormModal / RouteFormModal / UpstreamFormModal）；
- **antd `<a-form :rules>` + async-validator**：**只有 1 个** —— `components/NodeFormModal.vue`（实测盘点：`<a-form` 仅 3 个文件出现，另两个是展示型；真正跑 rules 校验的只有它）。

用户 2026-12-03 裁决：统一到多数派（手写 `formErrors`），把 NodeFormModal 改造过来。

它带来的实际差异：

- 它是唯一让测试被迫引入 `matchMedia/ResizeObserver` polyfill、并用 `vi.waitFor` 轮询 async-validator 异步结算的文件（并行跑时随机红）；
- 错误提示呈现与其余 10 个表单不同（antd 字段下方红字 vs `.form-error` 行）；
- 标签布局为 antd `label-col/wrapper-col` 两列，与其余表单的「标签在上」不一致。

## What Changes

- `components/NodeFormModal.vue`：`<a-form>`/`<a-form-item>` → `.form-group` + `.form-label`（含 `*`）+ 控件 + `.form-error`；校验改为 `validateAll()` 同步返回；字段、提示文案、提交逻辑、emit 契约**全部不变**。
- `components/__tests__/NodeFormModal.test.ts`：断言反转清单（见 design D2）——标签查询、错误查询、去掉 async-validator 的等待；13 条用例的**行为意图逐条保留**。
- 后端口/路径/IP/集群/状态的校验文案与边界（IP 正则、1-65535、`/` 开头、末尾非 `/`、≤255 字符）一字不改。

## Capabilities

### New Capabilities

（无——`skip_specs: true`）

### Modified Capabilities

（无——无 spec 级需求变化；仅同一表单的校验呈现形态与多数派对齐）

## Impact

- 前端：`components/NodeFormModal.vue`（模板 + 校验函数）、`components/__tests__/NodeFormModal.test.ts`。
- 消费方（`NodeList.vue` / 统一管理面板）零改动：props / emits 契约不变。
- 既有源码守卫（`NodeList.source.test.ts` / `CentralList.source.test.ts` 断言状态下拉与白名单文案）必须继续绿。
- 真机：节点管理「添加节点」→ 空表提交应逐字段显示中文错误；填写完整可正常创建。
