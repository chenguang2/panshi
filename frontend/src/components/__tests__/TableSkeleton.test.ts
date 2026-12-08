import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import CardGridSkeleton from '../CardGridSkeleton.vue'
import TableSkeleton from '../TableSkeleton.vue'

// 骨架族几何契约（feedback-components G7）：行高对齐真实表格、列宽确定性渐变、容器类复用。
describe('TableSkeleton', () => {
  it('默认 6 行 5 列：表头条 + 行条，行数/列数可配', () => {
    const w = mount(TableSkeleton)
    expect(w.findAll('.trow')).toHaveLength(6)
    expect(w.findAll('.thead .skel')).toHaveLength(5)
    expect(w.findAll('.trow')[0].findAll('.skel')).toHaveLength(5)

    const w4 = mount(TableSkeleton, { props: { rows: 4, cols: 3 } })
    expect(w4.findAll('.trow')).toHaveLength(4)
    expect(w4.findAll('.trow')[0].findAll('.skel')).toHaveLength(3)
  })

  it('列宽确定性（快照稳定，无 Math.random）', () => {
    const w = mount(TableSkeleton, { props: { rows: 2, cols: 5 } })
    const widths = w
      .findAll('.trow')[0]
      .findAll('.skel')
      .map((c) => c.attributes('style'))
    expect(widths).toEqual(
      w
        .findAll('.trow')[1]
        .findAll('.skel')
        .map((c) => c.attributes('style')),
    )
  })

  it('aria role=status 向读屏播报加载态', () => {
    const w = mount(TableSkeleton)
    expect(w.attributes('role')).toBe('status')
  })
})

describe('CardGridSkeleton', () => {
  it('默认 8 卡、count 可配；复用 .card-grid 容器类（#78 断点单点）', () => {
    const w = mount(CardGridSkeleton)
    expect(w.classes()).toContain('card-grid')
    expect(w.findAll('.sk-card')).toHaveLength(8)

    const w3 = mount(CardGridSkeleton, { props: { count: 3 } })
    expect(w3.findAll('.sk-card')).toHaveLength(3)
  })
})
