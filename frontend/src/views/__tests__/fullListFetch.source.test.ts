/**
 * 全量取数守卫（openspec: page-size-policy 批 P0 / design D4）。
 *
 * 2026-12-04 实测缺陷：`MAX_PAGE_SIZE=500` 被前端 34 处当作「全量」使用。集群 1 有 1406 条路由时，
 * 静态资源表单的路由下拉只拿到前 500 条且无提示（`total=1406, items=500`）。
 * 本守卫把「传输批量」与「数据全集」钉开：需要全集的取数必须经 `fetchAllPages` /
 * `fetchAllApiPages` 分页循环，不得再把批量常量直接当单页请求参数。
 */
import { describe, expect, it } from 'vitest'
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join, resolve } from 'node:path'

const SRC = resolve(__dirname, '../..')

function walk(dir: string): string[] {
  const out: string[] = []
  for (const name of readdirSync(dir)) {
    const full = join(dir, name)
    if (statSync(full).isDirectory()) {
      if (name === '__tests__') continue
      out.push(...walk(full))
    } else if (name.endsWith('.vue') || name.endsWith('.ts')) {
      out.push(full)
    }
  }
  return out
}

const FILES = walk(SRC).filter(
  (f) => !f.endsWith(join('utils', 'fetchAllPages.ts')) && !f.endsWith(join('api', 'fullList.ts')),
)
const rel = (f: string) => f.slice(SRC.length + 1)
const read = (f: string) => readFileSync(f, 'utf8')

describe('全量取数：不得把批量常量当单页请求参数', () => {
  it('生产代码不得出现 `page_size: PAGE_SIZE_CARD_GRID` / `page_size: PAGE_SIZE_DROPDOWN`', () => {
    const hits = FILES.filter((f) => /page_size:\s*PAGE_SIZE_(CARD_GRID|DROPDOWN)/.test(read(f))).map(rel)
    expect(hits).toEqual([])
  })

  it('`pageSize: PAGE_SIZE_*` 只允许作为全量工具的参数（同窗口带 label:）', () => {
    const offenders: string[] = []
    for (const f of FILES) {
      const lines = read(f).split('\n')
      lines.forEach((line, i) => {
        if (!/pageSize:\s*PAGE_SIZE_(CARD_GRID|DROPDOWN)/.test(line)) return
        const window = lines.slice(Math.max(0, i - 3), i + 3).join('\n')
        // 允许：全量工具的选项对象（同窗口含 label:）；CentralList 的卡片网格服务端分页
        const isToolOptions = window.includes('label:')
        const isPagedGrid = /pagination\s*=\s*reactive/.test(window)
        if (!isToolOptions && !isPagedGrid) offenders.push(`${rel(f)}:${i + 1}`)
      })
    }
    expect(offenders).toEqual([])
  })
})

describe('全量取数：关键消费方必须引用共享工具', () => {
  const CRITICAL = [
    'views/StaticResourceList.vue',
    'views/GlobalRuleList.vue',
    'views/PluginConfigList.vue',
    'views/PluginMetadataList.vue',
    'views/CaCertList.vue',
    'views/ServerCertList.vue',
    'views/DnsQueryList.vue',
    'views/NodeList.vue',
    'components/StaticResourceFormModal.vue',
    'components/RouteFormModal.vue',
    'components/PluginEntityFormModal.vue',
    'composables/useStreamProxyList.ts',
    'composables/useBatchDelete.ts',
  ]

  it.each(CRITICAL)('%s 使用 fetchAllPages / fetchAllApiPages / fetchAllClusterNodes', (file) => {
    const src = read(join(SRC, file))
    expect(/fetchAllPages|fetchAllApiPages|fetchAllClusterNodes/.test(src)).toBe(true)
  })

  it('fetchAllClusterNodes 委托 fetchAllPages（单一实现）', () => {
    const src = read(join(SRC, 'composables/useClusterUtils.ts'))
    const body = src.slice(src.indexOf('export async function fetchAllClusterNodes'))
    expect(body.slice(0, 400)).toContain('fetchAllPages')
  })
})

describe('渲染提示阈值与分页上限解耦', () => {
  it('constants 定义 RENDER_HINT_THRESHOLD，且批量常量注释不再声称「全量加载」', () => {
    const src = read(join(SRC, 'constants.ts'))
    expect(src).toMatch(/RENDER_HINT_THRESHOLD\s*=\s*\d+/)
    expect(src).not.toContain('卡片网格全量加载')
    expect(src).not.toContain('下拉选择框全量加载')
  })

  it('卡片页不得再出现「仅显示前 N 个」的截断文案（取全量后该文案为假）', () => {
    const CARD_PAGES = [
      'views/StaticResourceList.vue',
      'views/GlobalRuleList.vue',
      'views/PluginConfigList.vue',
      'views/PluginMetadataList.vue',
      'views/CaCertList.vue',
      'views/ServerCertList.vue',
    ]
    const hits = CARD_PAGES.filter((f) => /仅显示前/.test(read(join(SRC, f))))
    expect(hits).toEqual([])
  })
})
