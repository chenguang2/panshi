/**
 * 负载均衡算法标签：单一事实源守卫 + 单元测试（stream-proxy-ewma-label）。
 *
 * 背景（2026-12-03 实况）：`ewma` 的中文文案曾在前端 8 处各写一份，
 * 一处「延迟最小」、其余裸写「EWMA」——用户在同一平台反复看到两种写法。
 * 现全部收口到 utils/loadBalanceLabel.ts，本文件钉死：
 *   ① 展示面 = 中文短名（ewma=延迟最小，四算法长度齐整）
 *   ② 配置下拉 = 延迟最小（EWMA）（保留缩写括注）
 *   ③ 任何 .vue 不得再出现大写「EWMA」字面量或自建 `ewma: '` 映射（EdgeClient 裸值透传除外）
 */
import { describe, it, expect } from 'vitest'
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'
import { loadBalanceLabel, loadBalanceOptionLabel, LOAD_BALANCE_DISPLAY_LABELS } from '../loadBalanceLabel'

const SRC = join(__dirname, '../..')

function walk(dir: string, acc: string[] = []): string[] {
  for (const name of readdirSync(dir)) {
    const full = join(dir, name)
    if (statSync(full).isDirectory()) {
      if (name === '__tests__' || name === 'node_modules') continue
      walk(full, acc)
    } else if (name.endsWith('.vue') || (name.endsWith('.ts') && !name.endsWith('.d.ts'))) {
      acc.push(full)
    }
  }
  return acc
}

describe('loadBalanceLabel：展示面短名', () => {
  it('ewma → 延迟最小（不再裸写 EWMA）', () => {
    expect(loadBalanceLabel('ewma')).toBe('延迟最小')
  })

  it('四算法展示名齐整（与上游页既有口径一致）', () => {
    expect(LOAD_BALANCE_DISPLAY_LABELS).toMatchObject({
      weighted_roundrobin: '加权轮询',
      roundrobin: '轮询',
      chash: '一致性哈希',
      ewma: '延迟最小',
      least_conn: '最少连接',
    })
  })

  it('未知值回退到页面各自 fallback（表格 "-"、DNS "轮询"）', () => {
    expect(loadBalanceLabel(undefined)).toBe('-')
    expect(loadBalanceLabel(undefined, '轮询')).toBe('轮询')
    expect(loadBalanceLabel('mystery', '轮询')).toBe('轮询')
  })
})

describe('loadBalanceOptionLabel：配置下拉口径', () => {
  it('ewma 选项保留缩写括注「延迟最小（EWMA）」', () => {
    expect(loadBalanceOptionLabel('ewma')).toBe('延迟最小（EWMA）')
  })

  it('其余算法与展示名一致（无冗余括注）', () => {
    expect(loadBalanceOptionLabel('weighted_roundrobin')).toBe('加权轮询')
    expect(loadBalanceOptionLabel('least_conn')).toBe('最少连接')
  })
})

describe('源码守卫：禁止第 9 份映射漂移', () => {
  const files = walk(SRC)

  it('任何 .vue 不得出现大写「EWMA」字面量（历史漂移形态）', () => {
    const offenders = files
      .filter((f) => f.endsWith('.vue'))
      .filter((f) => readFileSync(f, 'utf-8').includes('EWMA'))
      .map((f) => relative(SRC, f))
    expect(offenders, '改为 loadBalanceOptionLabel/loadBalanceLabel（utils/loadBalanceLabel）').toEqual([])
  })

  it('任何 .vue 不得自建 `ewma: …` 映射（映射唯一在 utils/loadBalanceLabel）', () => {
    const offenders = files
      .filter((f) => f.endsWith('.vue'))
      .filter((f) => /ewma:\s*['"]/.test(readFileSync(f, 'utf-8')))
      .map((f) => relative(SRC, f))
    expect(offenders, '删除本地映射，改用 utils/loadBalanceLabel').toEqual([])
  })

  it('EdgeClient 裸值透传表单豁免（Edge API 原始值，非平台标签）', () => {
    const edgeClient = files.find((f) => f.endsWith('views/EdgeClient.vue'))
    expect(edgeClient).toBeTruthy()
    expect(readFileSync(edgeClient!, 'utf-8')).toContain('<option value="ewma">ewma</option>')
  })
})
