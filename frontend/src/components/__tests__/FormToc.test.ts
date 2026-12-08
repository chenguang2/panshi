import { mount } from '@vue/test-utils'
import { describe, expect, it, beforeEach, afterEach, vi } from 'vitest'
import FormToc from '../FormToc.vue'
import type { FormTocItem } from '../FormToc.vue'

// 长表单锚点 TOC（frontend-power-features G13）：阈值 / spy / 点击滚动 / 让位。
// jsdom 无布局 → scrollHeight/clientHeight 用 Object.defineProperty 打桩。
function makeContainer(opts: { scrollHeight?: number; clientHeight?: number } = {}): HTMLElement {
  const el = document.createElement('div')
  Object.defineProperty(el, 'scrollHeight', { value: opts.scrollHeight ?? 400, configurable: true })
  Object.defineProperty(el, 'clientHeight', { value: opts.clientHeight ?? 200, configurable: true })
  el.scrollTo = (() => {}) as unknown as typeof el.scrollTo
  document.body.appendChild(el)
  return el
}

function makeItems(n: number): FormTocItem[] {
  return Array.from({ length: n }, (_, i) => ({ id: `form-sec-${i}`, title: `分组 ${i + 1}` }))
}

const mountToc = async (items: FormTocItem[], container: HTMLElement) => {
  const w = mount(FormToc, { props: { items, container }, attachTo: document.body })
  await w.vm.$nextTick()
  return w
}

describe('FormToc 长表单锚点目录', () => {
  let container: HTMLElement
  beforeEach(() => {
    container = makeContainer()
  })
  afterEach(() => {
    container.remove()
  })

  it('阈值：条目数 ≥6 渲染；<6 且表体 <2 屏不渲染（短表单零噪音）', async () => {
    const six = await mountToc(makeItems(6), container)
    expect(six.find('.form-toc').exists()).toBe(true)
    six.unmount()

    Object.defineProperty(container, 'scrollHeight', { value: 300, configurable: true }) // <2×200
    const three = await mountToc(makeItems(3), container)
    expect(three.find('.form-toc').exists()).toBe(false)
    three.unmount()

    // <6 条目但表体 ≥2 屏 → 渲染
    Object.defineProperty(container, 'scrollHeight', { value: 500, configurable: true })
    const tall = await mountToc(makeItems(3), container)
    expect(tall.find('.form-toc').exists()).toBe(true)
    tall.unmount()
  })

  it('条目渲染与点击滚动（reduced-motion 未开启 → smooth）', async () => {
    const scrollTo = vi.fn()
    container.scrollTo = scrollTo as unknown as typeof container.scrollTo
    const w = await mountToc(makeItems(6), container)
    const btns = w.findAll('.toc-item')
    expect(btns).toHaveLength(6)
    // 目标锚点打进容器
    makeItems(6).forEach((it, i) => {
      const sec = document.createElement('div')
      sec.id = it.id
      Object.defineProperty(sec, 'offsetTop', { value: 100 * (i + 1), configurable: true })
      container.appendChild(sec)
    })
    await btns[2].trigger('click')
    expect(scrollTo).toHaveBeenCalledTimes(1)
    expect((scrollTo.mock.calls[0][0] as ScrollOptions).behavior).toBe('smooth')
  })

  it('scroll-spy：滚动后高亮当前分组；suspend() 让位期内不抢高亮', async () => {
    const w = await mountToc(makeItems(6), container)
    makeItems(6).forEach((it, i) => {
      const sec = document.createElement('div')
      sec.id = it.id
      Object.defineProperty(sec, 'offsetTop', { value: 100 * (i + 1), configurable: true })
      container.appendChild(sec)
    })
    Object.defineProperty(container, 'scrollTop', { value: 260, configurable: true, writable: true })
    container.dispatchEvent(new Event('scroll'))
    await w.vm.$nextTick()
    expect(w.find('.toc-item.on').text()).toContain('分组 3')

    // 让位：suspend 后滚动不改高亮
    ;(w.vm as unknown as { suspend: () => void }).suspend()
    Object.defineProperty(container, 'scrollTop', { value: 30, configurable: true, writable: true })
    container.dispatchEvent(new Event('scroll'))
    await w.vm.$nextTick()
    expect(w.find('.toc-item.on').text()).toContain('分组 3')
  })
})
