// proxy-publish-result-render 源码守卫（范式同 zeroConsumerCleanup / clusterNodesFullFetch）：
// ① 标记垄断——verbose 发布结果渲染的「══════ 节点同步结果 ══════」标记只允许出现在共享渲染器
//    src/utils/publishResultRender.ts（迁移前 StreamProxyList / DnsUdpProxyList 各持一份逐字相同的
//    45 行内联渲染体，发布日志语义变更须双处同步——#51 漂移实体，2026-12-04 盘点勘误后确认的唯一复制对）；
// ② 消费方接线——两页必须引用 renderProxyPublishResult（SHALL NOT 再内联渲染体）。
// StaticResourceList 的紧凑形态（无 ═══ 标记、data.success 判定）是合法定制，天然不命中本守卫。
import { describe, it, expect } from 'vitest'
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { resolve, join } from 'node:path'

const SRC = resolve(process.cwd(), 'src')
const MARKER = '══════ 节点同步结果 ══════'
const RENDERER = 'src/utils/publishResultRender.ts'
const CONSUMERS = ['src/views/StreamProxyList.vue', 'src/views/DnsUdpProxyList.vue']

function collectSourceFiles(dir = SRC): string[] {
  const out: string[] = []
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (entry.isDirectory()) {
      if (entry.name === '__tests__' || entry.name === 'node_modules') continue
      out.push(...collectSourceFiles(join(dir, entry.name)))
      continue
    }
    if (!/\.(ts|vue|css)$/.test(entry.name)) continue
    if (/\.(test|spec)\.ts$/.test(entry.name)) continue
    out.push(join(dir, entry.name))
  }
  return out
}

const SOURCE_FILES = collectSourceFiles()

function readRel(rel: string): string {
  return readFileSync(resolve(process.cwd(), rel), 'utf-8')
}

describe('代理类发布结果渲染单点（源码守卫）', () => {
  it('标记垄断：══════ 节点同步结果 ══════ 只允许出现在共享渲染器', () => {
    const offenders = SOURCE_FILES.filter(
      (f) => !f.endsWith(RENDERER) && readFileSync(f, 'utf-8').includes(MARKER),
    ).map((f) => f.slice(SRC.length + 1))
    expect(offenders, `以下文件仍内联 verbose 发布结果渲染体：\n${offenders.join('\n')}`).toEqual([])
  })

  it('四层代理与 DNS 代理两页必须引用共享渲染器 renderProxyPublishResult', () => {
    for (const f of CONSUMERS) {
      expect(readRel(f), `${f} 必须引用 renderProxyPublishResult，不得内联渲染体`).toMatch(/renderProxyPublishResult\b/)
    }
  })
})
