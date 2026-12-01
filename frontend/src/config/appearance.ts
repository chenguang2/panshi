/**
 * 品牌色相预设单一事实源（accent-preset-theme）。
 *
 * 每预设 = 3 个基座 CSS 变量（--accent/--accent-hover/--accent-active，经 features store
 * 挂根类 accent-<name>，styles/theme.css 携带同名预设块）+ 1 个 antd colorPrimary 精确 hex
 * （oklch 经浏览器 gamut-mapping 后的 canvas 取样值，App.vue 响应式 themeConfig 消费）。
 * 派生档（--accent-line/--accent-mid/--accent-strong/--accent-faint/--accent-whisper）
 * 全部 color-mix 挂在 --accent 上自动跟随，SHALL NOT 在预设中重复定义。
 *
 * 色相池 = 青色系微调（cyan 族）+ 多色相候选（ocean/slate，2026-12-01 用户裁决
 * 从预设画廊入选）；暗色模式仍不做（用户裁决）。
 * 双消费面必须同源于本表——CSS 变量与 antd hex 分家会导致换肤后组件双色。
 */
export interface AccentPreset {
  label: string
  /** 基座变量（theme.css 预设根类块与此逐字对齐） */
  vars: { accent: string; accentHover: string; accentActive: string }
  /** antd colorPrimary（canvas 取样的 gamut-mapped hex） */
  antdHex: string
}

export const ACCENT_PRESETS: Record<string, AccentPreset> = {
  cyan: {
    label: '标准青（默认）',
    vars: {
      accent: 'oklch(56% 0.16 210)',
      accentHover: 'oklch(50% 0.16 210)',
      accentActive: 'oklch(45% 0.15 210)',
    },
    antdHex: '#008aa8',
  },
  'cyan-deep': {
    label: '深青',
    vars: {
      accent: 'oklch(48% 0.14 220)',
      accentHover: 'oklch(42% 0.13 220)',
      accentActive: 'oklch(38% 0.12 220)',
    },
    antdHex: '#006d93',
  },
  'cyan-mist': {
    label: '浅蓝青',
    vars: {
      accent: 'oklch(62% 0.12 200)',
      accentHover: 'oklch(55% 0.12 200)',
      accentActive: 'oklch(48% 0.11 200)',
    },
    antdHex: '#009ba3',
  },
  ocean: {
    label: '企业蓝',
    vars: {
      accent: 'oklch(52% 0.14 235)',
      accentHover: 'oklch(46% 0.13 235)',
      accentActive: 'oklch(41% 0.12 235)',
    },
    antdHex: '#0073ad',
  },
  slate: {
    label: '灰青（低饱和）',
    vars: {
      accent: 'oklch(48% 0.05 240)',
      accentHover: 'oklch(42% 0.05 240)',
      accentActive: 'oklch(38% 0.04 240)',
    },
    antdHex: '#436277',
  },
}

export const ACCENT_DEFAULT = 'cyan'

export function resolveAccentPreset(name: string | undefined): AccentPreset {
  return (name && ACCENT_PRESETS[name]) || ACCENT_PRESETS[ACCENT_DEFAULT]
}
