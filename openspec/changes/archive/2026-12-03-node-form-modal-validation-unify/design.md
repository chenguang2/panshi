# Design

## D1 · 统一到手写 `formErrors`（多数派）

| 方案 | 改动面 | 风险 |
|---|---|---|
| A 手写（采纳） | 1 个组件 + 其测试 | 低：其余 10 个表单已是该形态，错误呈现/清空时机有现成范式 |
| B 迁到 antd rules | 10 个表单 + 各自测试 | 高：每个都要重写中文提示、提交期与 `validateFields` 时机、label 布局 |

选择 A 的决定性理由不是"数量"，而是 **A 只改一个文件且不引入新抽象**；B 会把 10 个已被真机验收过的表单重新推回验证阶段。

## D2 · 断言反转清单（测试改动的唯一依据）

| 原断言 | 新断言 | 为什么 |
|---|---|---|
| `wrapper.findAll('.ant-form-item-label')` 取标签 | `.form-label` 取标签 | 布局从 antd 两列变为标签在上 |
| `.ant-form-item-explain-error` 取错误文案 | `.form-error` 取错误文案 | 错误行由 async-validator 渲染改为组件自渲染 |
| `submitUntilError()`（`vi.waitFor` 轮询） | `submit()` + `flushPromises`（同步校验） | 校验不再经过 async-validator 微任务链 |
| `matchMedia`/`ResizeObserver` polyfill（注释称"真实 a-form 需要"） | **保留**（`a-select`/`a-input-number` 仍需） | 只删"为 a-form 而加"的理由注释，不删桩本身 |

13 条用例的**行为意图一条不删**：字段齐全、集群锁定、预选、编辑回填、5 条校验（IP/开头/末尾斜杠/超长/未选集群）、3 条提交（POST/PUT/复制）。

## D3 · 校验实现（与 majority 同构）

```ts
const formErrors = reactive<Record<string, string>>({})
function validateAll(): boolean { ... }   // 逐字段赋值，返回是否全空
async function handleSubmit() { if (!validateAll()) return; ... }
```

- 字段被编辑时清掉该字段错误（`@change` / `@update:value`），与 `StaticResourceFormModal` 同款；
- 文案与边界保持原值（IP 正则复用 `IP_PATTERN`；端口 1–65535 且必须是整数；路径 `/` 开头、末尾非 `/`、≤255）。

## D4 · 视觉变化（可预期、仅此一处）

标签从「左侧 6 栅格 + 右侧控件」变为「标签在上、控件整行宽」，错误提示从 antd 红字变为 `.form-error` 行。这是与其余 10 个表单一致化的必要代价；不改变字段顺序与文案。

## D5 · 不做的事

- 不改提交 payload / 接口路径 / emit 契约（消费方零改动）；
- 不改状态下拉与白名单提示（源码守卫钉住）；
- 不顺手统一其余 10 个表单的样式（它们已在多数派形态上）。
