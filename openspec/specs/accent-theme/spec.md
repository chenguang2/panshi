# accent-theme Specification

## Purpose
TBD - created by archiving change accent-preset-theme. Update Purpose after archive.

## Requirements

### Requirement: 品牌色 token 派生档体系

全站品牌色 SHALL 以 CSS 变量消费，SHALL NOT 在 `styles/theme.css` 之外出现品牌色 oklch 字面量（扫描形态 `oklch(5x% 0.1x 210…)`；theme.css 的 token 定义是唯一字面量合法位置）。派生档 SHALL 以 `color-mix(in oklch, var(--accent), transparent N%)` 挂在 `--accent` 上定义：

- `--accent-line` = 30%（描边线：chips 边、op-pub 边族）
- `--accent-mid` = 20%（中等强调：hover 边、次级底）
- `--accent-strong` = 40%（强线：聚焦描边）
- `--accent-faint` = 8%（淡底：行选中、淡底块）
- `--accent-whisper` = 4%（微底：行 hover、极浅底）

既有 token（`--accent / --accent-hover / --accent-active / --accent-bg`）保留并成为字面量替换目标；等值字面量（10%/12% → `--accent-bg`、50% → `--accent-hover`）SHALL 机械替换（零视觉差），非等值 alpha SHALL 就近归档到派生档（34/35% → strong 的 +5% alpha 微差为已接受，op-pub 描边抽查）。

**例外（双基准同值裁决）**：组头统计芯片 `.g-chip`（ClusterGroupRow 方案 C）的强底/强边/深字（20%/16%/35%/50% 字面量）SHALL NOT 被 token 收敛波及——它被 ClusterGroupRow.test.ts 的「双基准同值 + 无弱化残留」测试钉死（实现 style.css 与设计基准 theme.css 逐字对齐，且明令禁止 soft-bg 变量）。紫 `oklch(55% 0.18 280)` 族（DNS/四层代理语义标签）与 info `oklch(55% 0.12 240)` alpha 变体同为豁免。

#### Scenario: src 品牌色字面量清零

- **WHEN** 扫描 `frontend/src`（排除 `styles/theme.css`）
- **THEN** 不存在任何 `oklch(5x% 0.1x 210…)` 品牌色字面量（源码守卫钉死防回流）

#### Scenario: 默认预设与现状等价

- **WHEN** 部署使用默认预设 `cyan`
- **THEN** 全站视觉与收敛前逐像素等价（等值替换零变化 + 派生档与原 alpha 同值）

### Requirement: 青色系预设集与部署级开关

`features.yaml` `appearance` 命名空间 SHALL 新增 `accent` 键：枚举 `cyan（默认·现状青）/ cyan-deep（深青）/ cyan-mist（浅蓝青）`，未配置/缺 key → 默认 `cyan`；非法值/未知键 → 报错退出；mtime 热加载；`GET /system/features` 透出。预设集 SHALL 以**单一事实源映射表**（`src/config/appearance.ts` 的 `ACCENT_PRESETS`）驱动双消费面：① 每预设 3 个 CSS 变量覆盖（`--accent/--accent-hover/--accent-active`，经根类 `accent-<name>` 挂载，默认 cyan 无类）；② antd `colorPrimary`（预设映射表内的精确 hex，`themeConfig` SHALL 为响应式）。派生档因 color-mix 挂靠 SHALL 自动跟随预设，SHALL NOT 在预设中重复定义派生档。枚举 = `cyan（默认）/ cyan-deep / cyan-mist / ocean（企业蓝）/ slate（灰青·低饱和）`——ocean/slate 为 2026-12-01 用户在预设画廊（accent-presets.html，裁决后删除）中入选，原「仅青色系微调（hue 190–230）」裁决就此推翻；暗色模式 SHALL NOT 提供（裁决维持）。

#### Scenario: 默认 cyan 与现状等价

- **WHEN** features.yaml 未配置 `appearance.accent`
- **THEN** 全站品牌色与收敛前一致，antd 原生组件 `colorPrimary` 为 `#008aa8`（cyan 精确 hex）

#### Scenario: 切换深青预设

- **WHEN** 运维将 `appearance.accent` 改为 `cyan-deep` 并刷新页面
- **THEN** 根元素带 `accent-cyan-deep` 类，自绘组件与 antd 原生组件主色同步变为深青（同一映射表驱动）

#### Scenario: 非法 accent 拒绝启动

- **WHEN** features.yaml 中 `appearance.accent` 配置为枚举外值（如 `red`）
- **THEN** 后端报错退出，指明合法枚举
