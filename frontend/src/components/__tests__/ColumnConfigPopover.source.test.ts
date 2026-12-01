// 全站列配置弹窗单一实现守卫（column-config-popover-unification，2026-12-01）
// 「选择显示列」弹层只允许存在于 ColumnConfigPopover.vue 一处；8 个消费方只挂共享组件。
// 防两条历史漂移线回流：页面内联 a-popover 弹层（三主列表页旧形态）、
// 手写弹层旧解剖（EdgeAutostart 320px/灰底虚线框，style.css .l5-popover 死代码块）。
import { describe, it, expect } from 'vitest'
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { resolve } from 'node:path'

const SRC = resolve(process.cwd(), 'src')

function walkVueFiles(dir: string): string[] {
  const out: string[] = []
  for (const name of readdirSync(dir)) {
    const full = resolve(dir, name)
    if (statSync(full).isDirectory()) out.push(...walkVueFiles(full))
    else if (name.endsWith('.vue')) out.push(full)
  }
  return out
}

const allVue = walkVueFiles(SRC)
const read = (p: string) => readFileSync(p, 'utf-8')
const comp = read(resolve(SRC, 'components/ColumnConfigPopover.vue'))

const CONSUMERS = [
  'views/NodeList.vue',
  'views/UpstreamList.vue',
  'views/RouteList.vue',
  'views/EdgeAutostart.vue',
  'views/UserList.vue',
  'views/AuditLog.vue',
  'views/NodeTaskCenter.vue',
  'views/RelayGateways.vue',
]

describe('列配置弹窗单一实现守卫', () => {
  it('「选择显示列」与拖宽提示全文只存在于 ColumnConfigPopover.vue 一处', () => {
    for (const marker of ['选择显示列', '拖动表头右缘可调整列宽']) {
      const holders = allVue.filter((f) => read(f).includes(marker))
      expect(holders, `${marker} 必须单点`).toEqual([resolve(SRC, 'components/ColumnConfigPopover.vue')])
    }
  })

  it('8 个消费方只挂共享组件，不复制触发按钮/弹层内容', () => {
    for (const rel of CONSUMERS) {
      const src = read(resolve(SRC, rel))
      expect(src, rel).toContain('<ColumnConfigPopover')
      expect(src, rel).not.toContain('<a-popover')
      expect(src, rel).not.toMatch(/列配置\s*<CaretDownOutlined/)
      expect(src, rel).not.toContain('class="pop-hint-line"') // 提示行在组件内单点
    }
  })

  it('组件基线解剖：placement/宽度/图标提示行/重置列宽/内建触发器', () => {
    expect(comp).toContain('placement="bottomRight"')
    expect(comp).toContain('min-width: 400px')
    expect(comp).toContain('class="pop-hint-line"')
    expect(comp).toContain('<StrokeIcon name="resizeH"')
    expect(comp).toContain('拖动表头右缘可调整列宽，拖动表头整格可调整列序')
    expect(comp).toMatch(/class="btn btn-primary btn-sm"[^>]*>重置列宽/)
    expect(comp).toMatch(/<slot>\s*<button type="button" class="btn btn-secondary btn-sm">/)
  })

  it('NodeList 传操作按钮勾选组（allActions），其余消费方传空数组', () => {
    expect(read(resolve(SRC, 'views/NodeList.vue'))).toMatch(
      /:all-actions="(inlineNodeActionOptions|nodeActionOptions)"/,
    )
    for (const rel of CONSUMERS.filter((r) => r !== 'views/NodeList.vue')) {
      expect(read(resolve(SRC, rel)), rel).toMatch(/:all-actions="\[\]"/)
    }
  })

  it('手写弹层时代残留全部退役：style.css 死块 + EdgeAutostart .as-pop-hint', () => {
    const css = readFileSync(resolve(process.cwd(), 'src/style.css'), 'utf-8')
    // 行首锚定的规则定义匹配：注释里提及类名（迁移说明）不算回流
    for (const dead of [
      '\\.l5-popover',
      '\\.pop-anchor',
      '\\.pop-sep',
      '\\.pop-foot',
      '\\.l5-check',
      '\\.l5-pop-label',
    ]) {
      expect(css, `style.css 不应再有规则 ${dead}`).not.toMatch(new RegExp(`^${dead}`, 'm'))
    }
    expect(css).not.toMatch(/\.pop-hint \{/) // 灰底虚线框提示（旧手写弹层时代）已退役；.pop-hint-line 是共享组件原语
    expect(read(resolve(SRC, 'views/EdgeAutostart.vue'))).not.toContain('as-pop-hint')
  })
})
