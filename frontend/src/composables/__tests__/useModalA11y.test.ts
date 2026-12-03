/**
 * 内联弹窗可访问性 composable（modal-a11y-shell）。
 *
 * 背景：全站 41 个手写 `.modal-overlay` 壳里只有 GlobalSearch 处理 Esc；其余弹窗键盘关不掉、
 * 打开后焦点不进入弹窗。本 composable 把「Esc 关最上层 + 焦点进/出 + 栈清理」收敛为单点，
 * 各弹窗只需 1 行调用 + 模板 4 个属性（ref/tabindex/role/aria-modal）。
 */
import { describe, expect, it, vi } from 'vitest'
import { defineComponent, h, nextTick, ref } from 'vue'
import { mount } from '@vue/test-utils'
import { _modalA11yStackDepth, useModalA11y } from '../useModalA11y'

function makeModal(initial = false) {
  const onClose = vi.fn()
  const visible = ref(initial)
  const dialogEl = ref<HTMLElement | null>(null)
  const Comp = defineComponent({
    setup() {
      useModalA11y(() => visible.value, onClose, dialogEl)
      return () =>
        visible.value
          ? h(
              'div',
              { class: 'modal', ref: dialogEl, tabindex: -1, role: 'dialog', 'aria-modal': 'true' },
              h('button', { class: 'modal-close' }, 'x'),
            )
          : h('button', { class: 'trigger' }, 'open')
    },
  })
  return { Comp, visible, onClose, dialogEl }
}

function pressEsc() {
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
}

describe('useModalA11y', () => {
  it('弹窗可见时 Esc 触发关闭；不可见时不触发', async () => {
    const { Comp, visible, onClose } = makeModal(true)
    const wrapper = mount(Comp, { attachTo: document.body })
    await nextTick()
    pressEsc()
    expect(onClose).toHaveBeenCalledTimes(1)

    visible.value = false
    await nextTick()
    pressEsc()
    expect(onClose).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })

  it('嵌套：Esc 只关最上层，不误关下层', async () => {
    const outer = makeModal(true)
    const inner = makeModal(false)
    const Outer = mount(outer.Comp, { attachTo: document.body })
    const Inner = mount(inner.Comp, { attachTo: document.body })
    await nextTick()

    // 只开外层时 Esc 关外层
    pressEsc()
    expect(outer.onClose).toHaveBeenCalledTimes(1)
    expect(inner.onClose).not.toHaveBeenCalled()

    inner.visible.value = true
    await nextTick()
    pressEsc()
    // 内层最后打开 → 只关内层
    expect(inner.onClose).toHaveBeenCalledTimes(1)
    expect(outer.onClose).toHaveBeenCalledTimes(1)

    Outer.unmount()
    Inner.unmount()
  })

  it('打开时焦点进入弹窗，关闭后还原到打开前的焦点', async () => {
    const trigger = document.createElement('button')
    document.body.appendChild(trigger)
    trigger.focus()
    expect(document.activeElement).toBe(trigger)

    const { Comp, visible } = makeModal(false)
    const wrapper = mount(Comp, { attachTo: document.body })
    visible.value = true
    await nextTick()
    await nextTick()
    expect(document.activeElement?.getAttribute('role')).toBe('dialog')

    visible.value = false
    await nextTick()
    expect(document.activeElement).toBe(trigger)
    wrapper.unmount()
    trigger.remove()
  })

  it('onClose 传 null 时点本弹窗自己的 .modal-close（与 × 语义等价）', async () => {
    const onCloseSpy = vi.fn()
    const Comp = defineComponent({
      setup() {
        const dialogEl = ref<HTMLElement | null>(null)
        useModalA11y(() => true, null, dialogEl)
        return () =>
          h(
            'div',
            { class: 'modal', ref: dialogEl, tabindex: -1 },
            h('button', { class: 'modal-close', onClick: onCloseSpy }, 'x'),
          )
      },
    })
    const wrapper = mount(Comp, { attachTo: document.body })
    await nextTick()
    pressEsc()
    expect(onCloseSpy).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })

  it('卸载即出栈：已销毁弹窗不得再占用 Esc', async () => {
    const depthBefore = _modalA11yStackDepth()
    const a = makeModal(true)
    const wrapper = mount(a.Comp, { attachTo: document.body })
    await nextTick()
    expect(_modalA11yStackDepth()).toBe(depthBefore + 1)

    wrapper.unmount()
    expect(_modalA11yStackDepth()).toBe(depthBefore)

    pressEsc()
    expect(a.onClose).not.toHaveBeenCalled()
  })
})
