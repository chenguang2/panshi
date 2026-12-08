import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

// ⌘K 动作层守卫（frontend-power-features D-1）：动作集中注册表单点 +
// GlobalSearch 双段渲染 + 既有键盘行为不回退。
const root = process.cwd()
const read = (rel: string) => readFileSync(resolve(root, rel), 'utf-8')

describe('⌘K 命令面板动作层', () => {
  it('注册表单点存在且为 actions 唯一来源', () => {
    const src = read('src/utils/commandRegistry.ts')
    expect(src).toContain('export function collectCommands')
    expect(src).toContain('export function filterCommands')
    expect(src).toContain("section: 'pages' | 'actions'")
  })

  it('GlobalSearch 消费注册表并双段渲染（页面/动作段头 + 计数）', () => {
    const gs = read('src/components/GlobalSearch.vue')
    expect(gs).toContain('collectCommands')
    expect(gs).toContain('filterCommands')
    expect(gs).toMatch(/label: '页面'/)
    expect(gs).toMatch(/label: '动作'/)
    expect(gs).toMatch(/gs-section-header/)
  })

  it('既有键盘行为不回退（↑↓ 跨段循环 / Enter 执行 / Ctrl+K 呼出）', () => {
    const gs = read('src/components/GlobalSearch.vue')
    expect(gs).toMatch(/@keydown\.down\.prevent="move\(1\)"/)
    expect(gs).toMatch(/@keydown\.up\.prevent="move\(-1\)"/)
    expect(gs).toMatch(/@keydown\.enter\.prevent="go\(activeIndex\)"/)
    expect(gs).toMatch(/e\.key\.toLowerCase\(\) === 'k'/)
    // 阶梯 2100 不回退（toastOverlayZIndex 同源断言）
    expect(gs).toContain('z-index: 2100')
  })

  it('动作执行分发：页面 push 路径、命令 run(push)', () => {
    const gs = read('src/components/GlobalSearch.vue')
    expect(gs).toMatch(/item\.kind === 'page'/)
    expect(gs).toMatch(/item\.cmd\.run\(\(path\) => void router\.push\(path\)\)/)
  })
})
