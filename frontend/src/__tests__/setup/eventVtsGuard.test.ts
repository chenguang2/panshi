// 确定性守卫：冻结 Date.now 复现「挂载与点击同 tick」——守卫在场时 handler 必跑；
// 若 setup 补丁被移除，Vue #9862 守卫会静默跳过 handler，本测试必红。
import { describe, it, expect, vi, afterEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { defineComponent } from 'vue'
import './eventVtsGuard'

describe('eventVtsGuard（Vue #9862 守卫免疫）', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('墙钟冻结（同 tick 挂载 + 点击）仍触发 @click handler', async () => {
    const clicked = vi.fn()
    const Comp = defineComponent({
      template: '<button @click="clicked">x</button>',
      setup: () => ({ clicked }),
    })
    const spy = vi.spyOn(Date, 'now').mockReturnValue(1_000_000)
    try {
      const w = mount(Comp)
      await w.find('button').trigger('click')
      expect(clicked).toHaveBeenCalledTimes(1)
    } finally {
      spy.mockRestore()
    }
  })
})
