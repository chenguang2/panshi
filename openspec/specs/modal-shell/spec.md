# modal-shell Specification

## Purpose
TBD - created by archiving change modal-universal-redesign. Update Purpose after archive.

## Requirements

### Requirement: 通用弹窗壳解剖

全站视图级弹窗（手写 `.modal-overlay > .modal` 四件套）与 AppModal（antd 复刻）SHALL 共享同一升级解剖：

- 遮罩 SHALL 为 `oklch(0% 0 0 / 45%)` + `backdrop-filter: blur(2px)`（frosted）；
- 进场 SHALL 有动效：fade + `translateY(8px) scale(0.98)`、220ms `cubic-bezier(0.16,1,0.3,1)`（keyframes 实现，v-if 挂载即播）；`prefers-reduced-motion: reduce` 下 SHALL 瞬显；退场 SHALL NOT 要求动画（卸载即消失）；
- 弹窗阴影 SHALL 为两层软阴影（近影 + 远景），SHALL NOT 使用单层重阴影；
- 身体 SHALL 保持 `--bg` 灰底 20px 内距（白底输入框分层）；尾部 SHALL 为白底（`--surface`）+ 右对齐「取消 → 主钮」+ 可选左侧说明位；
- 尺寸 SHALL 四档 token：`m-sm 420 / m-md 600 / m-lg 800 / m-xl 1000`；`.modal-wide` SHALL 作为 m-lg 别名保留（向后兼容）；页面 SHALL NOT 内联 640/700 等私有宽度覆盖。

#### Scenario: 打开弹窗有进场动效

- **WHEN** 用户打开任一视图级弹窗
- **THEN** 遮罩淡入 + 弹窗 fade+scale 上浮进场（220ms）；系统开启减少动效时瞬显

#### Scenario: 尺寸档唯一

- **WHEN** 检查 NodeList/ClusterList/UserList/EdgePackManagementDialog 的弹窗宽度声明
- **THEN** 均为标准四档之一，不存在 scoped 640/700 私有覆盖

### Requirement: 头部双形态与部署级开关

弹窗头部 SHALL 支持三形态（tint/white/solid；white 为 2026-12-01 追加），由 `features.yaml` 顶层 `appearance` 命名空间的 `modal_header` 键选择（部署级外观基线，每实例一值）：

- `tint`（默认）：头部 = 淡 accent 底（`var(--accent-bg)`），标题 `var(--fg)`、描述 muted、chips 描边 muted（水平排列右对齐），底边框保留；
- `white`（2026-12-01 追加·原「方案 B 现代标准升级」头部）：头部 = 白底（`var(--surface)`），标题/描述/chips/× 配色与 tint 一致（深字/描边 muted），底边框保留；
- `solid`：头部 = 品牌色实底（`var(--accent)`），白字标题 15px/600、描述白 72%、元信息 chips 白描边半透明（水平排列右对齐）、× 白 75%。

`appearance` 命名空间 SHALL 与 branding 同构：严格校验（非映射 / 未知键 / `modal_header` 非 `solid|tint|white` 枚举值 → 报错退出）、未配置或缺 key → 回写默认 `tint`、mtime 热加载、`GET /system/features` 透出完整键集。前端 SHALL 在启动读取后于 `document.documentElement` 挂/摘根类——`modal-header-solid`（solid）与 `modal-header-white`（white），tint 无类（页面刷新生效，与 branding 同语义）。品牌签名 SHALL NOT 随弹窗语义变色——危险语义由 chips、footer 红色说明与红实底主钮承载。

元信息 chips SHALL 提供共享原语（`.modal-meta` 水平右对齐 + wrap 兜底 + `.chip`/`.chip.warn`），弹窗渐进接入：表单弹窗放作用对象、危险确认放后果；未接入的弹窗 SHALL NOT 受影响。

#### Scenario: 默认淡底头部

- **WHEN** features.yaml 未配置 appearance，用户打开任一弹窗
- **THEN** 头部为淡 accent 底深字；`GET /system/features` 的 `appearance.modal_header` 为 `tint`

#### Scenario: solid 切换

- **WHEN** 运维将 `appearance.modal_header` 改为 `solid`（热加载）并刷新页面
- **THEN** 弹窗头部为品牌色实底白字，根元素带 `modal-header-solid` 类

#### Scenario: white 切换

- **WHEN** 运维将 `appearance.modal_header` 改为 `white`（热加载）并刷新页面
- **THEN** 弹窗头部为白底深字，根元素带 `modal-header-white` 类；chips 描边 muted

#### Scenario: 非法值拒绝启动

- **WHEN** features.yaml 中 `appearance.modal_header` 配置为枚举外值（如 `blue`）
- **THEN** 后端报错退出，指明合法枚举

#### Scenario: 未知键拒绝启动

- **WHEN** features.yaml 的 `appearance` 含未知键（拼写错误）
- **THEN** 后端报错退出并列出允许键

### Requirement: 旧结构清退与 antd 主色对齐

AuditLog「归档清理」弹窗 SHALL 从旧 `modal-card/modal-title/modal-desc` 结构归一为标准四件套壳。antd `colorPrimary` SHALL 对齐产品 accent（`oklch(56% 0.16 210)` 的精确 hex 值），SHALL NOT 保持 antd 默认蓝 `#1890ff`——复选框、下拉焦点、分页高亮等 antd 原生组件 SHALL 与自绘组件同色。

#### Scenario: AuditLog 归档弹窗标准壳

- **WHEN** 用户在操作审计页打开「归档清理审计日志」弹窗
- **THEN** 其结构为标准四件套（modal-header/body/footer + ×），与其他弹窗同解剖

#### Scenario: antd 组件品牌色

- **WHEN** 用户查看任意 antd 原生控件（复选框/开关/分页高亮）的选中态
- **THEN** 颜色为产品 accent（与自绘按钮一致），不再是 antd 默认蓝

### Requirement: 用户弹窗 m-xl 双栏满高收纳

用户新建/编辑弹窗（UserList）SHALL 使用 m-xl 档（1000px）左右双栏布局：左栏 320px 为账号字段（用户名、密码/重置密码、角色、状态）与集群权限（虚线分隔），右栏为资源权限。权限选择 SHALL 保持现网卡片方式（`.perm-group` 卡片：组头全选框+组名+计数、卡体多列勾选网格）。在 1366×768 视口打开时弹窗总高 SHALL ≤ 85vh 且 `.modal-body` 无纵向滚动。

- 状态字段 SHALL 为「启用│禁用」分段选择（`formState.status` 布尔语义与提交转换不变），SHALL NOT 使用勾选框。
- 权限组密度 SHALL 在保留卡片结构的前提下收紧（组头内距 4px 12px、卡间距 5px、卡体列宽 minmax(130px)），「SSL 证书（CA / 服务器）」长标签 SHALL 跨两列。
- 组头计数：未选时 SHALL 显示「N 项」；有勾选时 SHALL 显示「N 项 · 已选 n/N」。
- 角色切「管理员」时资源/集群权限节 SHALL 隐藏（现网行为）；双栏骨架 SHALL 保持不变（左栏账号原位、控件零错位），右栏 SHALL 显示「管理员 = 全部资源与全部集群」说明面板。

#### Scenario: 用户弹窗满高收纳

- **WHEN** 1366×768 视口打开「新建用户」弹窗（普通用户）
- **THEN** 左栏为账号与集群权限、右栏为资源权限卡片，弹窗总高 ≤85vh，`.modal-body` 无纵向滚动

#### Scenario: 管理员态收纳

- **WHEN** 弹窗内角色切换为「管理员」
- **THEN** 双栏骨架保持不变，左栏账号控件原位无错位，右栏显示管理员说明面板，资源/集群权限节隐藏，仍无纵向滚动

#### Scenario: 回归守卫

- **WHEN** 运行 `npx playwright test modal-fit`
- **THEN** 用户弹窗用例（含管理员切换后复测）全部通过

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
