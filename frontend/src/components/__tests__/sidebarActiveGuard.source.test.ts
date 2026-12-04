/**
 * 侧边栏激活判定守卫（openspec: sidebar-active-route-derivation）。
 *
 * 2026-12-04 实测缺陷：`isActive()` 手抄 28 条 `route.name` 分支覆盖 32 个菜单项，漏掉
 * NodeList / ClickHouseConfig / RelayGateways / AuditLog → 这 4 个菜单项点击后无高亮、
 * 所在分组不自动展开。本守卫把「菜单项清单」与「激活判定」绑死：直接解析组件源码里的
 * `route: '...'` 全集，逐项断言在该路径下解析出的激活项恰为自身——新增菜单自动被覆盖，
 * 无需在守卫或判定代码里登记。
 */
import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { resolveActiveRoute } from '../../utils/sidebarActive'

const SRC = resolve(__dirname, '../..')
const COMPONENT = readFileSync(resolve(SRC, 'components/AppSidebar.vue'), 'utf8')

const MENU_ROUTES = [...COMPONENT.matchAll(/^\s*route: '([^']+)',/gm)].map((m) => m[1]!)

describe('AppSidebar 菜单清单可被解析', () => {
  it('解析到全部菜单项路由（当前 32 项，防止正则失效导致守卫空转）', () => {
    expect(MENU_ROUTES.length).toBeGreaterThanOrEqual(30)
    expect(new Set(MENU_ROUTES).size).toBe(MENU_ROUTES.length)
  })
})

describe('每个菜单项在自身路径下恰为激活项', () => {
  it.each(MENU_ROUTES)('%s', (route) => {
    expect(resolveActiveRoute(MENU_ROUTES, route)).toBe(route)
    const winners = MENU_ROUTES.filter((candidate) => resolveActiveRoute(MENU_ROUTES, route) === candidate)
    expect(winners).toHaveLength(1)
  })
})

describe('激活判定不得回到手抄路由名清单', () => {
  it('AppSidebar.vue 不再出现 `if (item.route === …) return name === …` 分支链', () => {
    expect(COMPONENT).not.toMatch(/if \(item\.route === '[^']+'\) return name ===/)
  })

  it('isActive 由 resolveActiveRoute 推导', () => {
    expect(COMPONENT).toContain("from '@/utils/sidebarActive'")
    expect(COMPONENT).toContain('resolveActiveRoute(')
    const body = COMPONENT.slice(COMPONENT.indexOf('function isActive('))
    const fnBody = body.slice(0, body.indexOf('\n}\n'))
    expect(fnBody).toContain('activeRoute')
    expect(fnBody).not.toContain('route.name')
  })
})
