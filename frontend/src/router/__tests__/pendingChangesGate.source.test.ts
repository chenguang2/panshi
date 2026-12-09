import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

// 待发布聚合入口开关四层接线守卫（pending-changes-feature-gate / AGENTS #61）。
// 层① 后端白名单（端点级有意 N/A：本页无自有 API）；
// 层② 前端路由（featureRouteMap，静态 children 不得回流）；
// 层③ 侧栏菜单 feature 键；层④ ⌘K 动作声明 feature 并由消费者过滤。
const root = process.cwd()
const read = (rel: string) => readFileSync(resolve(root, rel), 'utf-8')

describe('pending-changes-feature-gate 四层接线守卫', () => {
  it('层① features.yaml + KNOWN_FEATURES 含 pending_changes', () => {
    const yaml = read('../backend/features.yaml')
    expect(yaml).toMatch(/pending_changes:\s*true/)
    const py = read('../backend/app/core/features.py')
    expect(py).toMatch(/KNOWN_FEATURES:[\s\S]*"pending_changes"/)
  })

  it('层② 路由在 featureRouteMap（键 pending_changes），静态 children 不得回流', () => {
    const router = read('src/router/index.ts')
    expect(router).toMatch(/pending_changes:\s*\{\s*\n\s*path:\s*'pending-changes'/)
    // 静态 Layout children 里不得再直接声明该路由（唯一登记点 = featureRouteMap）
    const staticChildren = router.split('featureRouteMap')[0]
    expect(staticChildren).not.toMatch(/path:\s*'pending-changes'/)
  })

  it('层③ 侧栏菜单项声明 feature: pending_changes', () => {
    const sidebar = read('src/components/AppSidebar.vue')
    const block = sidebar.slice(sidebar.indexOf("label: '待发布聚合'"))
    const item = block.slice(0, block.indexOf('},'))
    expect(item).toContain("feature: 'pending_changes'")
  })

  it('层④ ⌘K 动作声明 feature 且由消费者过滤（GlobalSearch）', () => {
    const registry = read('src/utils/commandRegistry.ts')
    expect(registry).toContain("feature: 'pending_changes'")
    expect(registry).toContain('filterCommandsByFeature')
    const search = read('src/components/GlobalSearch.vue')
    expect(search).toContain('filterCommandsByFeature(')
  })
})
