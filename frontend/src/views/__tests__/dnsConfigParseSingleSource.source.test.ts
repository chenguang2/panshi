import { readFileSync, readdirSync, statSync } from 'node:fs'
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
  // fullstack-refactor-round2 批 A（R2-02）：DnsQueryFormModal 曾自写同名 parseDnsConfig
  // （把 hosts 展开成可编辑表单行，职责与只读解析不同，故改名而非合并）。同名会误导
  // 后续会话改错实现，故按符号名钉死：解析单点之外不允许再出现同名的顶层定义。
  it('除 utils/dnsConfig.ts 外禁止定义同名 parseDnsConfig', () => {
    const offenders: string[] = []
    for (const f of collect('src')) {
      if (f === 'src/utils/dnsConfig.ts') continue
      const text = read(f)
      if (/\bfunction\s+parseDnsConfig\b|\bconst\s+parseDnsConfig\b/.test(text)) offenders.push(f)
    }
    expect(offenders, `以下文件自写了同名 parseDnsConfig：\n${offenders.join('\n')}`).toEqual([])
  })
})

/** 递归收集 src/ 下的 .vue/.ts（排除 __tests__ 与 *.test.ts）。 */
function collect(dir: string, out: string[] = []): string[] {
  for (const name of readdirSync(resolve(process.cwd(), dir))) {
    const rel = `${dir}/${name}`
    if (statSync(resolve(process.cwd(), rel)).isDirectory()) {
      if (name === '__tests__' || name === 'node_modules') continue
      collect(rel, out)
    } else if ((name.endsWith('.vue') || name.endsWith('.ts')) && !name.endsWith('.test.ts')) {
      out.push(rel)
    }
  }
  return out
}
