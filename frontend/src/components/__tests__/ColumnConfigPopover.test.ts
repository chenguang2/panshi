// ColumnConfigPopover 行为测试（column-config-popover-unification）
// 全站列配置弹窗单一实现：基线解剖 = 节点管理形态（AGENTS #79）
import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ColumnConfigPopover from '@/components/ColumnConfigPopover.vue'

const stubs = {
  // a-popover 桩：内联渲染 #title / #content 槽（真实 antd 弹层走 portal，jsdom 下取不到内容）
  APopover: {
    template:
      '<div class="mock-popover"><div class="mock-popover-title"><slot name="title" /></div><slot /><div class="mock-popover-content"><slot name="content" /></div></div>',
    props: ['open', 'trigger', 'placement'],
  },
  ACheckboxGroup: {
    name: 'MockCheckboxGroup',
    template: '<div class="mock-checkbox-group"><slot /></div>',
    props: ['value'],
    emits: ['update:value'],
  },
  ACheckbox: {
    name: 'MockCheckbox',
    template: '<label class="mock-checkbox"><slot /></label>',
    props: ['value', 'checked'],
    emits: ['update:checked'],
  },
  ADivider: { template: '<div class="mock-divider" />' },
}

const COLS = [
  { key: 'name', title: '名称' },
  { key: 'ip', title: 'IP 地址' },
]
const ACTIONS = [
  { key: 'start', title: '启动' },
  { key: 'stop', title: '停止' },
]

function mountPop(extra?: Record<string, unknown>) {
  const { slots, ...props } = extra ?? {}
  return mount(ColumnConfigPopover, {
    props: {
      allColumns: COLS,
      open: true,
      columns: ['name', 'ip'],
      actions: [],
      search: true,
      widthResettable: true,
      ...props,
    },
    slots: slots as Record<string, string> | undefined,
    global: { stubs },
  })
}

describe('ColumnConfigPopover 基线解剖', () => {
  it('标题「选择显示列」+ 显示字段勾选组渲染 allColumns', () => {
    const w = mountPop()
    expect(w.find('.mock-popover-title').text()).toContain('选择显示列')
    const checkboxes = w.findAllComponents({ name: 'MockCheckbox' }).map((c) => c.text().trim())
    expect(checkboxes.slice(0, 2)).toEqual(['名称', 'IP 地址'])
    // 「显示搜索框」开关独立于显示字段勾选组
    expect(checkboxes).toContain('显示搜索框')
  })

  it('无 allActions 时「操作按钮」区不渲染；传入时渲染操作按钮勾选组', () => {
    const none = mountPop()
    expect(none.find('.mock-popover-content').text()).not.toContain('操作按钮')
    const withActions = mountPop({ allActions: ACTIONS })
    const content = withActions.find('.mock-popover-content')
    expect(content.text()).toContain('操作按钮')
    expect(content.findAll('.mock-checkbox').map((c) => c.text().trim())).toEqual(
      expect.arrayContaining(['启动', '停止']),
    )
  })

  it('搜索区「显示搜索框」开关勾选态随 search 模型', () => {
    const w = mountPop({ search: false })
    const toggle = w.findAllComponents({ name: 'MockCheckbox' }).find((c) => c.text().includes('显示搜索框'))!
    expect(toggle.props('checked')).toBe(false)
  })

  it('图标提示行（pop-hint-line + resizeH）+ 全文含列序半句 + 左对齐重置列宽', () => {
    const w = mountPop()
    const hint = w.find('.pop-hint-line')
    expect(hint.exists()).toBe(true)
    expect(hint.find('svg').exists()).toBe(true) // StrokeIcon resizeH
    expect(hint.text()).toContain('拖动表头右缘可调整列宽，拖动表头整格可调整列序')
    const reset = w.findAll('button').find((b) => b.text() === '重置列宽')!
    expect(reset.classes()).toContain('btn-primary')
    expect(reset.classes()).toContain('btn-sm')
    // 提示行下方紧随重置按钮（节点管理基线：左对齐、非页脚右对齐）
    expect(reset.element.previousElementSibling).toBe(hint.element)
  })

  it('widthResettable=false 时不渲染提示行与重置列宽', () => {
    const w = mountPop({ widthResettable: false })
    expect(w.find('.pop-hint-line').exists()).toBe(false)
    expect(w.text()).not.toContain('重置列宽')
  })

  it('点击「重置列宽」emit reset-widths；勾选组变化 emit update:columns / update:actions', async () => {
    const w = mountPop({ allActions: ACTIONS })
    await w
      .findAll('button')
      .find((b) => b.text() === '重置列宽')!
      .trigger('click')
    expect(w.emitted('reset-widths')).toHaveLength(1)
    const groups = w.findAllComponents({ name: 'MockCheckboxGroup' })
    expect(groups.length).toBe(2) // 显示字段 + 操作按钮
    await groups[0]!.vm.$emit('update:value', ['name'])
    expect(w.emitted('update:columns')![0]![0]).toEqual(['name'])
    await groups[1]!.vm.$emit('update:value', ['start'])
    expect(w.emitted('update:actions')![0]![0]).toEqual(['start'])
  })

  it('内建触发器默认插槽（btn btn-secondary btn-sm + 列配置 + ▾）；slot 可覆盖', () => {
    const w = mountPop()
    const trigger = w.find('.mock-popover > button')
    expect(trigger.classes()).toEqual(expect.arrayContaining(['btn', 'btn-secondary', 'btn-sm']))
    expect(trigger.text()).toContain('列配置')
    expect(trigger.find('svg').exists()).toBe(true) // sliders + CaretDownOutlined
    const custom = mountPop({ slots: { default: '<button class="custom-trigger">覆盖钮</button>' } })
    expect(custom.find('.custom-trigger').exists()).toBe(true)
    expect(custom.find('.mock-popover > button.btn-secondary').exists()).toBe(false)
  })
})
