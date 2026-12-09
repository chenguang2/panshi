import { describe, expect, it, vi } from 'vitest'
import { collectCommands, filterCommands, type PaiCommand } from '../commandRegistry'

// ⌘K 动作层（feedback-components 批次③ / G4）：集中注册表单点，禁业务页散注册。
describe('commandRegistry', () => {
  const CLUSTERS = [
    { id: 1, name: 'prod-bj' },
    { id: 2, name: 'edge-test' },
  ]

  it('collectCommands：首批含暗色切换与待发布聚合页，section=actions', () => {
    const cmds = collectCommands(CLUSTERS)
    const ids = cmds.map((c) => c.id)
    expect(ids).toContain('action.theme-toggle')
    expect(ids).toContain('action.pending-changes')
    for (const c of cmds) expect(c.section).toBe('actions')
  })

  it('跳集群子页：每集群生成 路由/节点/上游 三条深链动作', () => {
    const cmds = collectCommands(CLUSTERS)
    const jumps = cmds.filter((c) => c.id.startsWith('action.cluster-'))
    expect(jumps).toHaveLength(CLUSTERS.length * 3)
    const route = jumps.find((c) => c.id === 'action.cluster-1-routes')
    expect(route?.title).toContain('prod-bj')
    expect(route?.keywords).toContain('prod-bj')
    // run 执行跳转（router 注入桩）
    const push = vi.fn()
    route?.run(push)
    // 深链约定：/{page}?cluster_id={id}（路由表只有扁平 children，/clusters/{id}/x 不存在）
    expect(push).toHaveBeenCalledWith('/routes?cluster_id=1')
  })

  it('filterCommands：title+keywords 大小写不敏感包含匹配', () => {
    const cmds = collectCommands(CLUSTERS)
    const hit = filterCommands(cmds, 'PROD')
    expect(hit.length).toBeGreaterThan(0)
    expect(hit.every((c) => (c.title + (c.keywords ?? '')).toLowerCase().includes('prod'))).toBe(true)
    expect(filterCommands(cmds, '暗色').length).toBe(1)
  })

  it('命令形状完整（id/title/section/run 可调用）', () => {
    const cmds = collectCommands(CLUSTERS)
    for (const c of cmds) {
      expect(typeof c.id).toBe('string')
      expect(c.title.length).toBeGreaterThan(0)
      expect(c.section).toBe('actions')
      expect(typeof c.run).toBe('function')
    }
  })

  it('类型冒烟：PaiCommand section 联合类型', () => {
    const c: PaiCommand = { id: 'x', title: 'x', section: 'actions', run: () => {} }
    expect(c.section).toBe('actions')
  })
})
