import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

// EmptyState 接线守卫（feedback-components G9）：试点页空态必须走组件，
// 禁回退 antd 默认插画 / 手写 empty5 死标记。
const root = process.cwd()
const read = (rel: string) => readFileSync(resolve(root, rel), 'utf-8')

const WIRED = [
  'src/views/RouteList.vue',
  'src/views/UpstreamList.vue',
  'src/views/NodeList.vue',
  'src/views/StreamProxyList.vue',
]

describe('EmptyState 接线（试点四页）', () => {
  it.each(WIRED)('%s 空态走 <EmptyState 组件', (file) => {
    expect(read(file), `${file} 缺少 <EmptyState`).toContain('<EmptyState')
  })

  it('表格三页 #emptyText 槽内消费（槽名契约 #57）', () => {
    for (const file of WIRED.slice(0, 3)) {
      const src = read(file)
      const slot = /<template #emptyText>([\s\S]*?)<\/template>/.exec(src)
      expect(slot, `${file} 缺 #emptyText 槽`).toBeTruthy()
      expect(slot![1], `${file} #emptyText 槽内必须是 <EmptyState`).toContain('<EmptyState')
    }
  })

  it('旧空态死标记不回流（empty5 markup / sp-empty 内联 SVG 已删；.empty5 CSS 留给 NotFoundView）', () => {
    for (const file of WIRED.slice(0, 3)) {
      expect(read(file), `${file} 残留 empty5 旧标记`).not.toContain('class="empty5"')
    }
    const sp = read('src/views/StreamProxyList.vue')
    expect(sp, 'StreamProxyList 残留旧内联 SVG 空态').not.toContain('sp-empty-icon')
  })
})
