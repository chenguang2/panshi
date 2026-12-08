import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

// 长表单 TOC 守卫（frontend-power-features G13）：抽屉接线 + 阈值 + RouteFormModal 排除依据。
const root = process.cwd()
const read = (rel: string) => readFileSync(resolve(root, rel), 'utf-8')

describe('FormToc 接线（PluginEditorDrawer 表单模式）', () => {
  it('抽屉消费 FormToc 且字段块带 form-sec- 锚点', () => {
    const src = read('src/components/PluginEditorDrawer.vue')
    expect(src).toContain('<FormToc :items="formTocItems" />')
    expect(src).toMatch(/fieldAnchorId\(key\)/)
    expect(src).toMatch(/form-sec-/)
    // 仅表单模式（JSON 模式的 json-editor 分支不受影响）
    expect(src).toMatch(/v-else class="form-editor"/)
  })

  it('FormToc 组件契约：阈值 ≥6 条或 ≥2 屏、reduced-motion 降级、suspend 让位', () => {
    const toc = read('src/components/FormToc.vue')
    expect(toc).toMatch(/items\.length >= 6/)
    expect(toc).toMatch(/scrollHeight > c\.clientHeight \* 2/)
    expect(toc).toMatch(/prefers-reduced-motion/)
    expect(toc).toMatch(/suspendUntil = Date\.now\(\) \+ 800/)
  })

  it('RouteFormModal 为 Tab 制（四 Tab 已是分组导航），阈值内排除并留有依据注释', () => {
    const modal = read('src/components/RouteFormModal.vue')
    expect(modal).not.toContain('<FormToc')
    expect(modal).toMatch(/tab-bar/)
  })
})
