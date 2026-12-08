import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

// token 地基守卫（frontend-token-foundation 批次①）
// 音阶/字体回退/暗色值集/z·动效 token 定义在 styles/theme.css，
// style.css 只消费（归并 + var 化 + 工具类）。改值必须连同本守卫与 openspec 一起改。
const root = resolve(__dirname, '../../..')
const theme = readFileSync(resolve(root, 'src/styles/theme.css'), 'utf-8')
const style = readFileSync(resolve(root, 'src/style.css'), 'utf-8')

describe('token 地基（frontend-token-foundation）', () => {
  it('排版音阶五档定义于 theme.css（15 值 → 5 档）', () => {
    expect(theme).toMatch(/--fs-label:\s*11px/)
    expect(theme).toMatch(/--fs-body:\s*12\.5px/)
    expect(theme).toMatch(/--fs-table:\s*13px/)
    expect(theme).toMatch(/--fs-title:\s*15px/)
    expect(theme).toMatch(/--fs-head:\s*17px/)
  })

  it('中文字体显式回退（--font-display/--font-body，现状 0 命中是缺口）', () => {
    for (const v of ['--font-display', '--font-body']) {
      const m = new RegExp(`${v}:[^;]+`).exec(theme)
      expect(m, `${v} 存在`).toBeTruthy()
      expect(m![0]).toContain("'PingFang SC'")
      expect(m![0]).toContain("'Microsoft YaHei'")
      expect(m![0]).toContain("'Noto Sans CJK SC'")
    }
  })

  it('浮层层级四档 token（z-ladder #94 语义不变，仅 token 化）', () => {
    expect(theme).toMatch(/--z-modal:\s*1000\b/)
    expect(theme).toMatch(/--z-antd-float:\s*2000\b/)
    expect(theme).toMatch(/--z-antd-popup:\s*2100\b/)
    expect(theme).toMatch(/--z-toast:\s*3000\b/)
  })

  it('动效分级 token（150/200/300ms + 统一缓动）', () => {
    expect(theme).toMatch(/--dur-fast:\s*150ms/)
    expect(theme).toMatch(/--dur-base:\s*200ms/)
    expect(theme).toMatch(/--dur-slow:\s*300ms/)
    expect(theme).toMatch(/--ease:\s*cubic-bezier\(/)
  })

  it('暗色值集 [data-theme="dark"]（D-1：本期只做 token 层就绪）', () => {
    const m = /\[data-theme='dark'\]\s*\{([\s\S]*?)\n\}/.exec(theme)
    expect(m, '暗色块存在').toBeTruthy()
    const dark = m![1]
    expect(dark).toMatch(/--bg:\s*oklch\(16%/)
    expect(dark).toMatch(/--surface:\s*oklch\(21%/)
    expect(dark).toMatch(/--fg:\s*oklch\(88%/)
    expect(dark).toMatch(/--muted:\s*oklch\(62%/)
    expect(dark).toMatch(/--border:\s*oklch\(30%/)
    expect(dark).toMatch(/--accent:\s*oklch\(68%/)
    // 语义色暗底 +10 明度点（success 65 / warning 72 / danger 65）
    expect(dark).toMatch(/--success:\s*oklch\(65%/)
    expect(dark).toMatch(/--warning:\s*oklch\(72%/)
    expect(dark).toMatch(/--danger:\s*oklch\(65%/)
  })

  it('style.css 归并到音阶：离散值与半像素值清零', () => {
    for (const banned of [
      'font-size: 9px',
      'font-size: 10px',
      'font-size: 10.5px',
      'font-size: 11.5px',
      'font-size: 12px',
      'font-size: 14px',
      'font-size: 16px',
    ]) {
      expect(style, `${banned} 应已归并`).not.toContain(banned)
    }
  })

  it('style.css 阶梯走 token（四档 var 化，双形态兼容见 toastOverlayZIndex）', () => {
    expect(style).toMatch(/\.ant-message\s*\{[^}]*z-index:\s*var\(--z-toast\)/)
    expect(style).toMatch(/\.ant-modal-wrap,[\s\S]*?z-index:\s*var\(--z-antd-float\)/)
    expect(style).toMatch(/\.ant-select-dropdown,[\s\S]*?z-index:\s*var\(--z-antd-popup\)/)
    expect(style).toMatch(/\.modal-overlay\s*\{[^}]*z-index:\s*var\(--z-modal\)/)
    // 局部堆叠小档（2/5/70）不属阶梯，保持字面量
    expect(style).toContain('z-index: 2')
  })

  it('style.css 动效统一 token + prefers-reduced-motion 降级', () => {
    expect(style).not.toMatch(/0\.12s/)
    expect(style).toMatch(/transition[^;]*var\(--dur-fast\)/)
    expect(style).toMatch(/transition[^;]*var\(--dur-base\)/)
    expect(style).toMatch(/@media\s*\(prefers-reduced-motion:\s*reduce\)/)
  })

  it('.tnum 数字工具类存在（table-anatomy 数字三件套的 CSS 侧原语）', () => {
    expect(style).toMatch(/\.tnum\s*\{[^}]*font-variant-numeric:\s*tabular-nums/)
  })
})
