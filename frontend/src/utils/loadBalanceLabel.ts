/**
 * 负载均衡算法标签单一事实源（stream-proxy-ewma-label）。
 *
 * 背景：该映射曾在前端 8 处各写一份（StreamProxyList / DnsUdpProxyList /
 * DnsQueryList / StreamProxyViewDrawer / StreamProxyFormWizard /
 * DnsQueryFormModal / UpstreamList / UpstreamFormModal），`ewma` 一处叫
 * 「延迟最小」、其余叫裸缩写「EWMA」——用户按页面反复看到两种写法。
 * 现全部收口到本文件，禁止页面内再写第二份映射（守卫
 * `src/utils/__tests__/loadBalanceLabel.source.test.ts`）。
 *
 * 两层口径（2026-12-03 用户裁决）：
 * - 展示面（徽章 / 卡片 chip / 表格单元格）：中文短名，四算法长度齐整；
 * - 配置下拉（选项）：`延迟最小（EWMA）`，保留缩写供熟悉者识别。
 *
 * 注意：Edge 直连页（EdgeClient.vue）的裸值选项属 Edge API 原始透传表单，不走本文件。
 */

/** 展示面中文短名（禁止在页面内复制此表） */
export const LOAD_BALANCE_DISPLAY_LABELS: Record<string, string> = {
  weighted_roundrobin: '加权轮询',
  roundrobin: '轮询',
  chash: '一致性哈希',
  ewma: '延迟最小',
  least_conn: '最少连接',
}

/** 配置下拉的中文名：展示名 + 缩写括注（仅 ewma 需要） */
const CONFIG_LABELS: Record<string, string> = {
  ...LOAD_BALANCE_DISPLAY_LABELS,
  ewma: '延迟最小（EWMA）',
}

/** 展示面标签：未知名回退 `fallback`（页面各异：表格常 '-'，DNS 常 '轮询'） */
export function loadBalanceLabel(algo: string | undefined | null, fallback = '-'): string {
  return LOAD_BALANCE_DISPLAY_LABELS[algo || ''] ?? fallback
}

/** 配置下拉标签 */
export function loadBalanceOptionLabel(algo: string): string {
  return CONFIG_LABELS[algo] ?? algo
}
