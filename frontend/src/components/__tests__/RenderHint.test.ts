/**
 * 数据量收窄提示（openspec: page-size-policy 批 P0 / design D3）。
 *
 * 历史文案「仅显示前 500 个」在改为分页循环取全量后为假；提示阈值改由 RENDER_HINT_THRESHOLD
 * 独立表达（与分页上限解耦），且数据已全部加载。
 */
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import RenderHint from '../RenderHint.vue'
import { RENDER_HINT_THRESHOLD } from '@/constants'

describe('RenderHint 数据量收窄提示', () => {
  it('未达阈值不渲染', () => {
    const w = mount(RenderHint, { props: { total: RENDER_HINT_THRESHOLD - 1 } })
    expect(w.find('.render-hint').exists()).toBe(false)
  })

  it('达到阈值渲染「已全部加载（共 N 条）」且不再是截断文案', () => {
    const w = mount(RenderHint, { props: { total: 1406, unit: '个' } })
    const text = w.find('.render-hint').text()
    expect(text).toContain('已全部加载（共 1406 个）')
    expect(text).toContain('建议用搜索或分组收窄')
    expect(text).not.toContain('仅显示前')
  })
})
