import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

/** fullstack-refactor B2 守卫：dns_config 解析单点 = utils/dnsConfig.ts（XL-04/FE-05）。
 * 此前三页各写一份 JSON.parse（StreamProxyList/DnsUdpProxyList/StreamProxyViewDrawer），
 * 改 hosts 结构时漏改一处的漂移风险由本守卫钉死。 */

const read = (p: string) => readFileSync(resolve(process.cwd(), p), 'utf-8')

const DNS_CONSUMERS = [
  'src/views/StreamProxyList.vue',
  'src/views/DnsUdpProxyList.vue',
  'src/components/StreamProxyViewDrawer.vue',
]

describe('dns_config 解析单点（utils/dnsConfig.ts）', () => {
  it.each(DNS_CONSUMERS)('%s 经 utils/dnsConfig 解析', (f) => {
    expect(read(f)).toContain("from '@/utils/dnsConfig'")
  })

  it('utils/dnsConfig.ts 之外禁止手写 dns_config 的 JSON.parse', () => {
    const offenders = DNS_CONSUMERS.filter((f) => /JSON\.parse\([^)]*dns_config/.test(read(f)))
    expect(offenders).toEqual([])
  })
})
