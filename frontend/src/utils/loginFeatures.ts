/**
 * 登录页分屏布局（login-layout-variants）的品牌面能力介绍。
 *
 * 单一事实源：内置三条默认项——features.yaml `branding.login_features` 未配置时使用。
 * 条目形态 {icon?, title, desc?}（title 必填）；后端 _validate_branding 同语义校验，
 * 前端 normalizeLoginFeatures 做同款容错过滤（缺 title 条目忽略）。
 */
export interface LoginFeature {
  icon?: string
  title: string
  desc?: string
}

export const DEFAULT_LOGIN_FEATURES: LoginFeature[] = [
  { icon: '◈', title: '多集群统一纳管', desc: '集群 / 节点 / 上游 / 路由一站式配置管理' },
  { icon: '⇄', title: '发布先看差异', desc: '保存 ≠ 发布：变更先预览，版本可回滚' },
  { icon: '✓', title: '待发布一站审阅', desc: '跨集群待发布内容集中核对与发布' },
]

/** 容错归一：非数组/空数组回落内置三条；条目缺 title 忽略（与后端校验同语义）。 */
export function normalizeLoginFeatures(raw: unknown): LoginFeature[] {
  if (!Array.isArray(raw)) return [...DEFAULT_LOGIN_FEATURES]
  const cleaned = raw
    .filter((it): it is Record<string, unknown> => !!it && typeof it === 'object')
    .filter((it) => typeof it.title === 'string' && it.title)
    .map((it) => {
      const entry: LoginFeature = { title: it.title as string }
      if (typeof it.icon === 'string' && it.icon) entry.icon = it.icon
      if (typeof it.desc === 'string' && it.desc) entry.desc = it.desc
      return entry
    })
  return cleaned.length ? cleaned : [...DEFAULT_LOGIN_FEATURES]
}
