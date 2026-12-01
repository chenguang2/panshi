# Proposal

## Why

通用主题系统的地基工程（此前讨论的第 3 步，用户已立项并划定范围）：① 全站品牌色存在 **156 处硬编码 oklch 字面量**（style.css 45 + 组件 111），token 化率仅 ~38%——换任何色相都会花色；② 字面量 alpha 档位无纪律（14 种：4/5/6/8/10/12/15/20/22/25/28/30/34/35/40/45%），无派生档语义；③ `branding` 已按部署配置系统名/品牌名，「每局一个品牌色」是其自然延伸——**品牌色相预设集**（青色系微调）让多局部署可各选所需。范围明确排除暗色模式（用户裁决本系统不做）与密度档。

## What Changes

- **Phase A · token 化收敛**：
  - **派生档用 `color-mix` 挂在 `--accent` 上**（关键架构决策）：`styles/theme.css` 新增 `--accent-line(30%) / --accent-mid(20%) / --accent-strong(40%) / --accent-faint(8%) / --accent-whisper(4%)`，全部 `color-mix(in oklch, var(--accent), transparent N%)` 派生——**色相预设只需覆盖 `--accent/--accent-hover/--accent-active` 3 个变量，全部派生档自动跟随**；
  - 156+ 处字面量按映射表替换：10%/12% → `--accent-bg`（现成 token，30+6 处零视觉差）、50% → `--accent-hover`、30%/28% → `--accent-line`、20/22/25% → `--accent-mid`、40/45% → `--accent-strong`、8%/6% → `--accent-faint`、4%/5% → `--accent-whisper`、裸值 → `--accent`；34/35% 并入 strong（40%）为已接受的微差（op-pub 描边 +5% alpha，肉眼不可辨）；15% 单点逐处判断；
  - danger/success 字面量（35 处）同法收敛到 `--danger/--danger-bg/--success/--success-bg`；
  - antd `themeConfig` 从 const 改响应式，`colorPrimary` 来自预设映射表（单一事实源 `src/config/appearance.ts`）。
- **Phase B · 品牌色相预设集（appearance.accent）**：`cyan（默认·现状） / cyan-deep（深青） / cyan-mist（浅蓝青） / ocean（企业蓝）/ slate（灰青·低饱和）`（ocean/slate 为 2026-12-01 用户在预设画廊裁决入选，原「仅青色系微调」范围推翻）；每预设 = 3 个 CSS 变量覆盖（根类 `accent-<name>`，theme.css 携带预设块）+ 1 个 antd hex；features.yaml `appearance.accent` 严格校验（枚举外拒绝启动）+ 热加载 + `/system/features` 透出，复用 modal_header 全套管线。
- **守卫**：mockupParity 新增断言（① src 全域（除 theme.css）禁品牌色字面量回流——扫 `oklch(5x% 0.1x 210` 形态；② 派生档 color-mix 定义存在；③ antd 主色来自预设映射表）；backend test_features.py 增 accent 用例。
- **范围排除（用户裁决）**：暗色模式不做；密度档不做；~~预设集仅青色系微调（不做多色相）~~（2026-12-01 画廊裁决多色相放行）。

## Capabilities

### Added Capabilities

- `accent-theme`——品牌色 token 体系（派生档 + 青色系预设集 + appearance.accent 部署级开关 + antd 响应式接线）。

## Impact

- `frontend/src/styles/theme.css`：派生档变量 + 预设根类块。
- `frontend/src/style.css` + `views/*.vue` + `components/*.vue`：字面量替换（~190 处）。
- `frontend/src/App.vue`：themeConfig 响应式 + 预设映射消费。
- `frontend/src/config/appearance.ts`（新）：预设单一事实源。
- `backend/app/core/features.py`、`backend/features.yaml`、`backend/tests/test_features.py`：accent 键。
- 验证：vue-tsc + 定向 vitest + pytest（features）+ 重启 + 真机三预设截图；视觉回归抽查（默认 cyan 必须与现状逐像素等价——纯变量替换）。
