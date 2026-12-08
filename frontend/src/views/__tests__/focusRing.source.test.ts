import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

// 焦点环守卫（feedback-components G8）：全局 :focus-visible accent 环；
// 反向验证 = 在内存中破坏规则确认守卫转红（不落盘）。
// 行首锚定 ^:focus-visible：区分于既有选择器限定规则（.adv-expand-icon/.f-chip.chip-status/
// .l5-band 的局部焦点样式，feedback-components 之前已存在）。
const root = process.cwd()
const css = readFileSync(resolve(root, 'src/style.css'), 'utf-8')

const GLOBAL_RULE = /^:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--accent\)[^}]*\}/m

describe('全局键盘焦点环（style.css 单点）', () => {
  it('全局规则存在且唯一（2px var(--accent) outline；鼠标点击不命中 :focus-visible）', () => {
    const hits = css.match(new RegExp(GLOBAL_RULE.source, 'gm')) ?? []
    expect(hits, '全局 :focus-visible 规则缺失或重复定义').toHaveLength(1)
  })

  it('反向验证：删除规则 / var 改字面量 hex 都转红', () => {
    const stripped = css.replace(GLOBAL_RULE, '')
    expect(GLOBAL_RULE.test(stripped), '删除规则后守卫必须转红').toBe(false)
    const corrupted = css.replace(GLOBAL_RULE, (m) => m.replace('var(--accent)', '#0088cc'))
    expect(GLOBAL_RULE.test(corrupted), 'token 改字面量后守卫必须转红（#101 红线）').toBe(false)
  })

  it('注释登记豁免核对约定（antd 双环逐类核对的面）', () => {
    const marker = css.indexOf('全局键盘焦点环')
    expect(marker, '缺守卫注释块').toBeGreaterThan(-1)
    const comment = css.slice(css.lastIndexOf('/*', marker), css.indexOf('*/', marker) + 2)
    expect(comment).toContain('a-button')
    expect(comment).toContain('豁免')
  })
})
