# Design: modal-scroll-redesign（首批 ①②③⑤）

## Approaches

- **方案 A（选定）：既有原语两栏重排** — 复用全局 `.form-row`（style.css:395，grid 1fr 1fr / gap 16px）重组表单行为两栏，长字段（Admin Key/描述/详情描述）保持全宽；二值字段（节点状态）改分段选择。改动范围 = 4 个组件模板 + 少量 scoped CSS。
- 方案 B（拒绝）：减字段/塞折叠 —— 收纳能力靠隐藏信息，伤害表单可用性。
- 方案 C（拒绝）：缩字号/缩内距 —— 全站字号节奏（12/13/14px、36px 控件）是设计系统约定，为单个弹窗破坏一致性得不偿失。

用户裁决记录（2026-12-03，对话逐项确认）：
- ① 状态字段：二值字段下拉 → 「启用│禁用」分段选择（~140px）；**集群保持半宽**（用户明确要求，列节奏统一）；后果说明整行置下
- ③ 签发 CA 不独占整行，与有效期同行；宽度 m-lg；高级选项折叠行保留并加摘要
- ③ 有效期控件保持真实形态（数字输入 + 到期日预览），不改为下拉
- ③⑥ 展开态策略另批确认；本批 ③ 展开行为不变（RSA 展开自然收纳，国密 mTLS 展开维持现有 body 滚动）

## 布局定稿（与 docs/ui/tmp/modal-scroll-redesign-mockups.html 一致）

### ① NodeFormModal（max-width 720 不变）

```
行1  所属集群* [1fr]        │ 状态* 启用│禁用 seg（不拉伸）
    └ 整行 hint：禁用的节点不进中继网关流量白名单（不承载业务流量），仍可执行节点任务与状态查询
行2  IP 地址*               │ SSH端口（默认 22）
行3  服务端口*              │ 管理端口*
行4  OpenResty 安装路径*    │ Edge 安装路径*
```

- 每格保留各自 `.form-error`；状态 seg = 两个按钮，`form.status` 数值 1/0 语义不变，启用态 accent 高亮
- 测试锚点类名全部保留：`node-form-ip` / `node-form-service-port` / `node-form-management-port` / `node-form-ssh-port` / `node-form-openresty-path` / `node-form-edge-path` / `node-form-status`（挂在 seg 容器上）/ `node-form-submit`
- seg 为组件内轻实现（两个原生 button + `aria-pressed`），不引入 antd 组件

### ② ClusterFormModal

```
行1  名称*（hint：小写字母、数字、中划线…） │ 显示名称*
行2  分组                                  │ 所属区域
行3  Admin Key（全宽，hint 不变）
行4  描述 textarea（全宽）
```

### ③ SslGenerateDialog（宽度 720? → `.modal-wide` m-lg 800）

```
行1  证书算法*        │ 所属集群*
行2  签发 CA（根证书）*（hint 压单行：先选集群，此处列出该集群可用 CA）│ 有效期（number + 到期日预览 hint）
行3  证书名称*        │ 通用名称 CN*
行4  组织 O（hint）   │ 组织单位 OU（hint）
行5  域名 SAN*（hint）│ IP SAN
折叠行 ▶ 高级选项 [mTLS · 客户端证书摘要] [已配置 badge 保留]
```

- 算法/集群/CA 三字段的既有 4 态 CA 提示逻辑不变，仅落位与文案行数变化
- `collapse-header` 内加 muted 摘要 span；折叠/展开交互、mTLS 嵌套结构、全部 v-model 不动

### ⑤ ClusterDetailModal

- 短值行两栏 `detail-grid`（grid 1fr 1fr / column-gap 28px，label 列 88px）：集群名称│显示名称、分组│所属区域、状态│发布状态、Admin Key│创建时间
- 描述保持全宽单行（值可能长）；「资源统计」标题 + 统计格不变

## 风险与对策

- **既有组件测试选择器**：NodeFormModal 系列（NodeList.test / NodeList.scoped.test）、SslGenerateDialog.test、ClusterDetailModal 相关 — 实现后跑对应 vitest，红即按语义同步（断言布局选择器的更新为布局中性）。
- **a-select → 原生 seg（仅状态字段）**：状态是受控数值（1/0），无异步选项；formErrors.status 展示位置保留在行下方整行 hint 区。节点相关 e2e 若用 `node-form-status` 选择器交互，需同步为点击分段（实现后 grep e2e 确认）。
- **SslGenerateDialog 宽度 720→800**：视觉回归覆盖 CA 长选项名；无 JS 依赖宽度的逻辑。
- ④⑥ 不在本批：mockups 中④⑥的样式约定（有界滚动、步骤 chips）不得提前混入本批实现。

## 验证

1. RED：新增 `frontend/e2e/modal-fit.spec.ts` — 1366×768 逐个打开四弹窗，断言 `scrollHeight <= clientHeight`（对 `.modal-body`），实现前必须红
2. GREEN：四组件重排后 e2e 全绿；`npx vue-tsc -b` 零错误；四组件既有 vitest 全绿
3. 截图验收：1366×768 四弹窗截图存 `openspec/changes/modal-scroll-redesign/verification/`（对照 mockups 逐项 ✓/≠）
4. `openspec validate modal-scroll-redesign` 0 error

## 实现期补充裁决记录（2026-12-03）

- ② 集群表单存在「编辑态才显示的状态字段」（创建态无）——已批 mockup 只画了创建态。落地：编辑态 Admin Key│状态 同行（`.form-row--single` 条件类，新建态 Admin Key 独占全宽），与用户「集群保持半宽」的列节奏要求一致。
- ① NodeFormModal 实测收口：body 621→353px；② 580→447px；③ 756→519px（另移除内联 680px 私有宽度覆盖，回归 modal-shell「尺寸档唯一」需求）；⑤ 614→484px。四弹窗 1366×768 e2e 守卫（modal-fit.spec.ts）RED→GREEN，截图见 verification/。
- 同步反转的既有守卫（断言旧形态 → 批准后新形态）：NodeList.source.test.ts（状态下拉→分段）、CentralList.source.test.ts（同）、SslGenerateDialog.test.ts（CA 提示文案 + 字段顺序）。
