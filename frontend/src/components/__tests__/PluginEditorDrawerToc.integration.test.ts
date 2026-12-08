import { mount, flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

// PluginEditorDrawer × FormToc 集成验证（frontend-power-features G13）：
// ≥6 字段 schema 的表单模式 → FormToc 渲染且条目与字段锚点一一对应。
const SCHEMA: Record<string, unknown> = {
  limit: { type: 'number', description: '请求速率' },
  burst: { type: 'number', description: '突发容量' },
  key: { type: 'string', description: '限流键' },
  rejected_code: { type: 'number', description: '拒绝状态码' },
  policy: { type: 'string', description: '策略' },
  allow_degradation: { type: 'boolean', description: '允许降级' },
  group: { type: 'string', description: '分组' },
}

vi.mock('ant-design-vue', async (importOriginal) => {
  const mod = await importOriginal<typeof import('ant-design-vue')>()
  return mod
})

import PluginEditorDrawer from '../PluginEditorDrawer.vue'
import FormToc from '../FormToc.vue'

describe('PluginEditorDrawer 表单模式 × FormToc 集成', () => {
  it('≥6 字段 schema：FormToc 渲染且条目=字段锚点一一对应', async () => {
    const w = mount(PluginEditorDrawer, {
      attachTo: document.body,
      props: {
        open: true,
        plugin: { name: 'limit-req', config: {} } as never,
        pluginInfo: { name: 'limit-req', schema: SCHEMA } as never,
        upstreams: [],
      },
      global: {
        stubs: {
          'a-drawer': { template: '<div class="ant-drawer-body"><slot /></div>' },
          'a-form': { template: '<form><slot /></form>' },
          'a-select': { template: '<select />', props: ['value'] },
          'a-select-option': { template: '<option />' },
          'a-input': { template: '<input />', props: ['value'] },
          'a-input-number': { template: '<input />', props: ['value'] },
          'a-switch': { template: '<input type="checkbox" />', props: ['checked'] },
          'a-textarea': { template: '<textarea />', props: ['value'] },
          JsonEditorVue: true,
          InfoCircleOutlined: true,
        },
      },
    })
    await flushPromises()

    const toc = w.find('.form-toc')
    expect(toc.exists(), '≥6 字段 → TOC 渲染').toBe(true)
    const itemTitles = toc.findAll('.toc-item').map((b) => b.text())
    expect(itemTitles).toEqual(Object.keys(SCHEMA))

    // 锚点一一对应：字段块 id 与条目 id 同集
    const anchors = w.findAll('.form-editor-fields .field-block[id]').map((b) => b.attributes('id'))
    expect(anchors.length).toBe(Object.keys(SCHEMA).length)
    for (const t of itemTitles) {
      expect(anchors).toContain(`form-sec-${t.replace(/[^a-zA-Z0-9\u4e00-\u9fa5]/g, '-')}`)
    }
    w.unmount()
  })
})
