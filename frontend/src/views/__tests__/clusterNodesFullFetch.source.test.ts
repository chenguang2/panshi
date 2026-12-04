// route-management-ux-batch1 组2 源码守卫（范式同 ClusterCard.source.test.ts / test_publish_response.py）：
// 删除确认 / 发布确认 / 连接测试等处拉集群节点必须走共享全量拉取工具 fetchAllClusterNodes
// （分页循环，page_size=500 封顶），禁止内联单页 api.get 拉 /clusters/{id}/nodes
// （后端默认 20 / 单页 500 都会对超限集群静默截断）。
//
// fullstack-refactor-round2 批 A（R2-01）扩围：原实现只点名 4 个消费方，导致 5 个资源的删除确认
// 链路（静态资源/DNS 代理路由/SSL 证书/四层代理/DNS UDP 代理）长期以默认 20 条截断节点清单。
// 现改为「扫描 views/ + components/ 全量 + 禁止该 URL 的内联调用」，不留白名单。
// vitest(jsdom) 下 import.meta.url 为 http 协议，文件定位用 process.cwd()（vitest 从 frontend/ 运行）。
import { describe, it, expect } from 'vitest'
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { resolve, join } from 'node:path'

function src(...parts: string[]): string {
  return readFileSync(resolve(process.cwd(), 'src', ...parts), 'utf-8')
}

/** 读取相对 frontend/ 的路径（如 'src/views/X.vue'）。 */
function readRel(rel: string): string {
  return readFileSync(resolve(process.cwd(), rel), 'utf-8')
}

/** 递归收集 src/ 下 *.vue（排除 __tests__），返回相对 frontend/ 的 posix 路径。 */
function collectVue(dir: string, out: string[] = []): string[] {
  for (const name of readdirSync(resolve(process.cwd(), dir))) {
    const rel = `${dir}/${name}`
    if (statSync(resolve(process.cwd(), rel)).isDirectory()) {
      if (name === '__tests__') continue
      collectVue(rel, out)
    } else if (name.endsWith('.vue')) {
      out.push(rel)
    }
  }
  return out
}

const SCANNED = [...collectVue('src/views'), ...collectVue('src/components')]

/** 内联单页拉节点：闭合于 /nodes 的模板字面量 且 以 .get( 邻接调用（\s* 跨换行，链式 api
 *  行尾 + 次行 .get( 亦命中，frontend-refactor-batch-a 修复前曾整体绕过）。
 *  双判别点：① 反引号闭合排除动作端点（/nodes/${id}/start 等在 /nodes 后继续拼接）；
 *  ② .get( 邻接排除集合写端点（NodeFormModal 建节点 POST /nodes 同样闭合反引号，但非拉取）。 */
const INLINE_NODE_FETCH = /\.get\s*\(\s*`\/clusters\/\$\{[^}]+\}\/nodes`/

const CONSUMERS = [
  // 删除确认链路（R2-01：本轮补入的 5 个资源页）
  'src/views/StaticResourceList.vue',
  'src/views/DnsQueryList.vue',
  'src/views/ServerCertList.vue',
  'src/views/StreamProxyList.vue',
  'src/views/DnsUdpProxyList.vue',
  // 既有消费方
  'src/views/RouteList.vue',
  'src/components/PublishConfirmModal.vue',
  'src/views/CentralList.vue',
  'src/views/ClusterList.vue',
  // 本轮统一的下拉/对比/任务创建入口
  'src/views/EdgeClient.vue',
  'src/views/ConfigDiff.vue',
  'src/views/EdgeEnv.vue',
  'src/views/NodeTaskCenter.vue',
  'src/components/StreamProxyFormWizard.vue',
  // frontend-refactor-batch-a：集群详情弹窗节点列表收敛（弃内联单页拉取）
  'src/components/ClusterDetailModal.vue',
]

describe('删除/发布/连接测试拉节点必须走共享全量拉取工具（源码守卫）', () => {
  it('共享工具 fetchAllClusterNodes 存在于 useClusterUtils 且按分页循环实现', () => {
    const s = src('composables/useClusterUtils.ts')
    expect(s).toMatch(/export async function fetchAllClusterNodes/)
    expect(s).toMatch(/NODES_FETCH_PAGE_SIZE/)
  })

  it('扫描范围覆盖 views/ 与 components/ 的 .vue', () => {
    expect(SCANNED.length).toBeGreaterThan(50)
    expect(SCANNED.some((f) => f.startsWith('src/components/'))).toBe(true)
  })

  it('消费方均调用 fetchAllClusterNodes', () => {
    for (const f of CONSUMERS) {
      expect(readRel(f), `${f} 必须经 fetchAllClusterNodes 全量拉取节点`).toMatch(/fetchAllClusterNodes\s*[<(]/)
    }
  })

  it('全站 views/components 不再内联 api.get 拉 /clusters/{id}/nodes（无白名单）', () => {
    const offenders = SCANNED.filter((f) => INLINE_NODE_FETCH.test(readRel(f)))
    expect(offenders, `以下文件仍内联单页拉节点：\n${offenders.join('\n')}`).toEqual([])
  })
})
