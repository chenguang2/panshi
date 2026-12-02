import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

/** fullstack-refactor B2 守卫：中继两腿路径标注类型单点 = types/relay.ts 的
 * RelayRouteMeta（XL-08）。此前 route/route_state/route_detail/relay_via 在 5+ 处
 * 内联重复声明，新增腿字段时漂移（routeLabel 渲染与后端产出字段对齐依赖它）。 */

const read = (p: string) => readFileSync(resolve(process.cwd(), p), 'utf-8')

const CONSUMERS = [
  'src/composables/useClusterUtils.ts',
  'src/api/edgeEnv.ts',
  'src/api/edgeImport.ts',
  'src/views/EdgeEnv.vue',
  'src/views/EdgeClient.vue',
]

describe('中继路径标注类型单点（types/relay.ts RelayRouteMeta）', () => {
  it.each(CONSUMERS)('%s 消费 RelayRouteMeta', (f) => {
    expect(read(f)).toContain('RelayRouteMeta')
  })

  it('types/relay.ts 之外禁止内联声明 route_detail/route_state 字段', () => {
    const offenders = CONSUMERS.filter((f) => /route_detail\?: string|route_state\?: string/.test(read(f)))
    expect(offenders).toEqual([])
  })
})
