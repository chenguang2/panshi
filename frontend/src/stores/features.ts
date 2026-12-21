import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from '@/api'
import { ACCENT_PRESETS } from '@/config/appearance'
import { DEFAULT_LOGIN_FEATURES, normalizeLoginFeatures, type LoginFeature } from '@/utils/loginFeatures'

/** 品牌配置（branding-configuration）：features.yaml `branding` 命名空间透出。 */
interface BrandingConfig {
  system_name: string
  brand_name: string
  product_name: string
  version: string
}

/**
 * 内置默认值（与后端 app/core/features.py BRANDING_DEFAULTS 逐字对齐）：
 * 未配置 / 加载失败时展示现状文案，登录页与侧边栏 fail-open。
 */
const BRANDING_DEFAULTS: BrandingConfig = {
  system_name: '磐石',
  brand_name: '磐石 Gateway',
  product_name: 'Panshi Gateway Admin',
  version: 'v1.0',
}

/** 外观基线（modal-universal-redesign）：features.yaml `appearance` 命名空间透出。 */
interface AppearanceConfig {
  /** 通用弹窗头部形态：tint = 淡 accent 底（默认） / solid = 品牌色实底 / white = 白底深字 */
  modal_header: 'tint' | 'solid' | 'white'
  /** 品牌色相预设（accent-preset-theme）：cyan（默认）/ cyan-deep / cyan-mist */
  accent: string
  /** 登录页布局（login-layout-variants）：classic = 原版精修单卡（默认）/ split = 分屏叙事 */
  login_layout: 'classic' | 'split'
  /** 登录页分屏布局品牌面能力介绍（与 login_layout 同居 appearance；后端合并默认三条后透出） */
  login_features?: LoginFeature[]
}

export const APPEARANCE_DEFAULTS: AppearanceConfig = {
  modal_header: 'tint',
  accent: 'cyan',
  login_layout: 'classic',
  login_features: DEFAULT_LOGIN_FEATURES,
}

export const useFeaturesStore = defineStore('features', () => {
  const features = ref<Record<string, boolean>>({})
  const enabledPlugins = ref<string[]>([])
  /** 全局规则可用插件专用清单（features.yaml 与 enabled_plugins 同级；空/未配置 = 不限制） */
  const globalRulePlugins = ref<string[]>([])
  /** 插件元数据可用插件专用清单（同上；旧 Python 写死开关已退役，本清单是唯一事实源） */
  const metadataPlugins = ref<string[]>([])
  const concurrency = ref<Record<string, number>>({})
  /** 部署级体积上限（static-zip-limit-config）：features.yaml `limits` 命名空间透出 */
  const limits = ref<Record<string, number>>({})
  /** 品牌信息（branding-configuration）：登录页主品牌/页脚、侧边栏文案与版本徽标消费 */
  const branding = ref<BrandingConfig>({ ...BRANDING_DEFAULTS })
  /** 部署级外观基线（modal-universal-redesign）：modal 头部形态等 */
  const appearance = ref<AppearanceConfig>({ ...APPEARANCE_DEFAULTS })
  const loaded = ref(false)

  /**
   * 应用 branding 载荷：缺失 key 回落默认值（合并语义，对齐后端 _validate_branding）；
   * D4：标签页标题跟随 system_name——加载前由 index.html 静态 <title> 兜底，
   * reload() 重拉后同样经此单点刷新（品牌侧效应的单一收口）。
   */
  function applyBranding(raw: unknown): void {
    const b = (raw ?? {}) as Partial<BrandingConfig>
    branding.value = {
      system_name: typeof b.system_name === 'string' ? b.system_name : BRANDING_DEFAULTS.system_name,
      brand_name: typeof b.brand_name === 'string' ? b.brand_name : BRANDING_DEFAULTS.brand_name,
      product_name: typeof b.product_name === 'string' ? b.product_name : BRANDING_DEFAULTS.product_name,
      version: typeof b.version === 'string' ? b.version : BRANDING_DEFAULTS.version,
    }
    document.title = branding.value.system_name
  }

  /**
   * 应用 appearance 载荷（modal-universal-redesign）：非法值回落默认 tint（合并语义，
   * 对齐后端 _validate_appearance）；根类驱动：solid → modal-header-solid、white →
   * modal-header-white（白底），tint 无类（基座）。visibilitychange 触发
   * 的 reload 也经此单点切换（yaml 热改后切窗口回来即生效，与 branding 热加载同语义）。
   */
  function applyAppearance(raw: unknown): void {
    const a = (raw ?? {}) as Partial<AppearanceConfig>
    const mh =
      a.modal_header === 'solid' || a.modal_header === 'white' ? a.modal_header : APPEARANCE_DEFAULTS.modal_header
    const ll =
      a.login_layout === 'classic' || a.login_layout === 'split' ? a.login_layout : APPEARANCE_DEFAULTS.login_layout
    if (a.login_layout !== undefined && a.login_layout !== ll) {
      console.warn(`[features] appearance.login_layout 非法值 "${a.login_layout}"，回落 classic`)
    }
    appearance.value = {
      modal_header: mh,
      accent: a.accent && ACCENT_PRESETS[a.accent] ? a.accent : APPEARANCE_DEFAULTS.accent,
      login_layout: ll,
      login_features: normalizeLoginFeatures(a.login_features),
    }
    const root = document.documentElement.classList
    root.toggle('modal-header-solid', mh === 'solid')
    root.toggle('modal-header-white', mh === 'white')
    // 色相预设（accent-preset-theme）：默认 cyan 无类，非默认挂 accent-<name>（theme.css 预设块驱动 CSS 变量）
    root.toggle('accent-cyan-deep', appearance.value.accent === 'cyan-deep')
    root.toggle('accent-cyan-mist', appearance.value.accent === 'cyan-mist')
    root.toggle('accent-ocean', appearance.value.accent === 'ocean')
    root.toggle('accent-slate', appearance.value.accent === 'slate')
  }

  async function fetchAndApply(): Promise<void> {
    const res = await api.get('/system/features')
    features.value = res.data.features || {}
    enabledPlugins.value = res.data.enabled_plugins || []
    globalRulePlugins.value = res.data.global_rule_plugins || []
    metadataPlugins.value = res.data.plugin_metadata_plugins || []
    concurrency.value = res.data.concurrency || {}
    limits.value = res.data.limits || {}
    applyBranding(res.data.branding)
    applyAppearance(res.data.appearance)
    loaded.value = true
  }

  async function load(): Promise<void> {
    if (loaded.value) return
    await fetchAndApply()
  }

  /**
   * D3 实时刷新数据面：绕过 loaded 守卫强制重拉（visibilitychange 转可见时由
   * main.ts 触发）；失败静默保留旧值，下次可见再试，不打扰用户。
   */
  async function reload(): Promise<void> {
    try {
      await fetchAndApply()
    } catch {
      // 静默：网络抖动不弹错误，旧配置继续展示
    }
  }

  function has(feature: string): boolean {
    if (!loaded.value) return false
    // opt-out 模型：未列出/缺省默认开启，仅显式 false 关闭（edge_env_expert_mode 默认开启）
    return features.value[feature] !== false
  }

  function concurrencyOf(name: string, defaultVal: number): number {
    if (!loaded.value) return defaultVal
    return concurrency.value[name] ?? defaultVal
  }

  /**
   * 读取部署级体积上限（static-zip-limit-config）：未加载/缺键回退调用方缺省值。
   * 与 concurrencyOf 同构——调用时读取，热加载后的新值对下一次操作生效。
   */
  function limitOf(name: string, defaultVal: number): number {
    if (!loaded.value) return defaultVal
    const v = limits.value[name]
    return typeof v === 'number' ? v : defaultVal
  }

  return {
    features,
    enabledPlugins,
    globalRulePlugins,
    metadataPlugins,
    concurrency,
    limits,
    branding,
    appearance,
    loaded,
    load,
    reload,
    has,
    concurrencyOf,
    limitOf,
  }
})
