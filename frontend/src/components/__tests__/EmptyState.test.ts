import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import EmptyState from '../EmptyState.vue'

// EmptyState 空态三件套（feedback-components G9）：解剖原语 = .empty5（style.css 单点）；
// default 插槽 = 动作区（既有契约）；ctaText/#icon/role=status 为批次②扩展。
describe('EmptyState 空态三件套', () => {
  it('完整形态：icon/title/description/CTA 渲染，CTA 点击触发一次 action', async () => {
    const w = mount(EmptyState, {
      props: {
        icon: 'inbox',
        title: '暂无路由',
        description: '当前集群还没有配置任何转发路由',
        ctaText: '新建路由',
      },
    })
    expect(w.text()).toContain('暂无路由')
    expect(w.text()).toContain('当前集群还没有配置任何转发路由')
    const btn = w.find('.e-actions button')
    expect(btn.exists(), 'CTA 按钮存在').toBe(true)
    expect(btn.text()).toBe('新建路由')
    expect(btn.classes(), 'CTA 默认 secondary 档').toContain('btn-secondary')
    await btn.trigger('click')
    expect(w.emitted('action')).toHaveLength(1)
  })

  it('ctaVariant primary 切主按钮档', () => {
    const w = mount(EmptyState, { props: { title: '尚未创建', ctaText: '新建', ctaVariant: 'primary' } })
    expect(w.find('.e-actions button').classes()).toContain('btn-primary')
  })

  it('最小形态：只传 title，无描述与 CTA 占位', () => {
    const w = mount(EmptyState, { props: { title: '暂无数据' } })
    expect(w.text()).toContain('暂无数据')
    expect(w.find('.e-sub').exists()).toBe(false)
    expect(w.find('.e-actions').exists()).toBe(false)
    expect(w.find('button').exists()).toBe(false)
  })

  it('default 插槽动作区（既有契约：多按钮双形态宿主），有内容才渲染容器', () => {
    const w = mount(EmptyState, {
      props: { title: '没有符合条件路由' },
      slots: { default: '<button class="btn btn-secondary">清空筛选</button>' },
    })
    expect(w.find('.e-actions button').text()).toBe('清空筛选')
  })

  it('default 插槽只有注释时不渲染空动作容器（#55 同源坑）', () => {
    const w = mount(EmptyState, { props: { title: '暂无' }, slots: { default: '<!-- 注释 -->' } })
    expect(w.find('.e-actions').exists()).toBe(false)
  })

  it('#icon 具名槽替换默认 StrokeIcon（自定义 SVG 宿主）', () => {
    const w = mount(EmptyState, {
      props: { title: '暂无四层代理' },
      slots: { icon: '<svg class="custom-icon" data-test="custom" />' },
    })
    expect(w.find('[data-test="custom"]').exists()).toBe(true)
  })

  it('aria 语义：容器 role=status 向读屏播报空态', () => {
    const w = mount(EmptyState, { props: { title: '暂无数据' } })
    expect(w.attributes('role')).toBe('status')
  })
})
