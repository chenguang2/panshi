/** dns_config 解析单点（fullstack-refactor XL-04 / FE-05）。
 *
 * 此前 DnsUdpProxyList 与 StreamProxyViewDrawer 各写一份 JSON.parse + 各自的
 * 绕行姿势（p:any / safeParse+as any）。dns_config 真实结构（edge_import_service
 * 合并逻辑钉定）：`{ hosts: { <domain>: { nodes: Record<node, [ip,...]>, type, ttl_valid? } }, wan_enabled? }`。
 */

export interface DnsDomainConfig {
  /** 节点 → A 记录列表 */
  nodes: Record<string, string[]>
  /** 负载均衡算法：roundrobin | chash | least_conn */
  type: string
  ttl_valid?: number
}

export interface DnsConfigParsed {
  hosts?: Record<string, DnsDomainConfig>
  wan_enabled?: boolean
}

/** 解析资源对象上的 dns_config（字符串或已解析对象），失败/缺省返回 null。 */
export function parseDnsConfig(p: unknown): DnsConfigParsed | null {
  try {
    const raw = (p as { dns_config?: unknown } | null | undefined)?.dns_config
    const cfg = typeof raw === 'string' ? JSON.parse(raw) : raw
    return cfg && typeof cfg === 'object' ? (cfg as DnsConfigParsed) : null
  } catch {
    return null
  }
}

/** 域名 → 解析配置表（hosts 键；无配置返回 null）。 */
export function parseDnsHosts(p: unknown): Record<string, DnsDomainConfig> | null {
  return parseDnsConfig(p)?.hosts || null
}

/** WAN 解析开关（缺省 false）。 */
export function isDnsWanEnabled(p: unknown): boolean {
  return !!parseDnsConfig(p)?.wan_enabled
}
