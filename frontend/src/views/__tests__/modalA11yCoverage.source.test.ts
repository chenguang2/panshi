// 弹窗可访问性覆盖率守卫（modal-a11y-shell，2026-12-03）
//
// 背景：全站手写 `.modal-overlay` 弹窗壳曾只有 GlobalSearch 处理 Esc，其余键盘关不掉、
// 无 role/aria-modal、打开后焦点不进入弹窗。composable 引入后必须**每个弹窗壳都接入**，
// 否则新弹窗会静默退回旧行为（与 #96「内联拉节点」同型：单点存在 ≠ 覆盖完整）。
//
// 口径：文件里出现 N 次 `class="modal-overlay"`，就必须出现 ≥N 次 `useModalA11y(` 调用
// （多弹窗文件如 EdgeClient / EdgeEnv / RelayGateways / UserList 各自逐个接入）。
import { describe, expect, it } from 'vitest'
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { resolve } from 'node:path'

const SRC = resolve(process.cwd(), 'src')

function collectVue(dir: string, out: string[] = []): string[] {
  for (const name of readdirSync(dir)) {
    const rel = `${dir}/${name}`
    if (statSync(rel).isDirectory()) {
      if (name === '__tests__') continue
      collectVue(rel, out)
    } else if (name.endsWith('.vue')) {
      out.push(rel)
    }
  }
  return out
}

const FILES = collectVue(SRC)

function countOf(text: string, needle: string): number {
  return text.split(needle).length - 1
}

describe('弹窗可访问性覆盖率（modal-a11y-shell）', () => {
  it('扫描范围覆盖全站 .vue', () => {
    expect(FILES.length).toBeGreaterThan(100)
  })

  it('每个 .modal-overlay 弹窗壳都接入了 useModalA11y', () => {
    const offenders: string[] = []
    for (const f of FILES) {
      const text = readFileSync(f, 'utf-8')
      const overlays = countOf(text, 'class="modal-overlay"')
      if (overlays === 0) continue
      const calls = countOf(text, 'useModalA11y(')
      if (calls < overlays) {
        offenders.push(`${f.replace(SRC + '/', '')}: ${overlays} 个弹窗壳，仅 ${calls} 处 useModalA11y`)
      }
    }
    expect(offenders, `未接入可访问性的弹窗：\n${offenders.join('\n')}`).toEqual([])
  })

  it('composable 契约保持：Esc 只关栈顶 + 支持 null 回退点 ×', () => {
    const s = readFileSync(resolve(SRC, 'composables/useModalA11y.ts'), 'utf-8')
    expect(s).toContain("if (e.key !== 'Escape') return")
    expect(s).toMatch(/stack\[stack\.length - 1\] !== id/)
    expect(s).toContain("querySelector<HTMLElement>('.modal-close')?.click()")
  })
})
