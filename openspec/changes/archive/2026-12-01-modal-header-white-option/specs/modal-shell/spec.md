## MODIFIED Requirements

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
