/**
 * 侧边栏激活项解析（openspec: sidebar-active-route-derivation）。
 *
 * 2026-12-04 实测：`AppSidebar.vue` 的 `isActive()` 手抄 28 条 `route.name` 分支覆盖 32 个菜单项，
 * 漏掉 NodeList / ClickHouseConfig / RelayGateways / AuditLog → 这 4 页点击后侧边栏没有任何高亮，
 * 连带 `activeSectionTitle()` 返回 null（所在分组不自动展开）。本模块用「路径最长前缀」单规则取代手抄清单。
 */
import { describe, expect, it } from 'vitest'
import { resolveActiveRoute } from '../sidebarActive'

/** 与 AppSidebar.vue 当前菜单项路由完全同源（顺序也一致），新增菜单时同步此常量仅作测试基准 */
const MENU_ROUTES = [
  '/',
  '/central-management',
  '/clusters',
  '/nodes',
  '/upstreams',
  '/routes',
  '/plugin-configs',
  '/plugin-metadata',
  '/global-rules',
  '/static-resources',
  '/plugin-switches',
  '/ssl/ca',
  '/ssl/server',
  '/edge-env',
  '/stream-proxies',
  '/dns-proxies',
  '/dns-queries',
  '/metrics/dashboard',
  '/metrics',
  '/clickhouse-config',
  '/edge-client',
  '/edge-import',
  '/tools',
  '/edge-autostart',
  '/ansible-inventory',
  '/node-tasks',
  '/relay-gateways',
  '/database-management',
  '/db-migration',
  '/backup-management',
  '/audit-log',
  '/users',
] as const

describe('resolveActiveRoute · 回归：四个曾漏登记的菜单项', () => {
  it.each([
    ['/nodes', '节点管理'],
    ['/clickhouse-config', 'ClickHouse 配置'],
    ['/relay-gateways', '中继区域管理'],
    ['/audit-log', '审计日志'],
  ])('%s 解析为自身（%s）', (route) => {
    expect(resolveActiveRoute(MENU_ROUTES, route)).toBe(route)
  })
})

describe('resolveActiveRoute · 每个菜单项都独占解析为自身', () => {
  it.each(MENU_ROUTES)('%s', (route) => {
    const resolved = resolveActiveRoute(MENU_ROUTES, route)
    expect(resolved).toBe(route)
    const winners = MENU_ROUTES.filter((r) => resolveActiveRoute(MENU_ROUTES, route) === r)
    expect(winners).toHaveLength(1)
  })
})

describe('resolveActiveRoute · 根路径仅精确命中', () => {
  it("'/' 解析为 '/'", () => {
    expect(resolveActiveRoute(MENU_ROUTES, '/')).toBe('/')
  })

  it('子路径不会被根路径吞掉', () => {
    expect(resolveActiveRoute(MENU_ROUTES, '/nodes')).not.toBe('/')
    expect(resolveActiveRoute(MENU_ROUTES, '/metrics/dashboard')).not.toBe('/')
  })
})

describe('resolveActiveRoute · 详情页沿用列表项', () => {
  it('/node-tasks/42 → /node-tasks', () => {
    expect(resolveActiveRoute(MENU_ROUTES, '/node-tasks/42')).toBe('/node-tasks')
  })
})

describe('resolveActiveRoute · 前缀相近互不抢', () => {
  it('/metrics/dashboard → /metrics/dashboard（最长前缀）', () => {
    expect(resolveActiveRoute(MENU_ROUTES, '/metrics/dashboard')).toBe('/metrics/dashboard')
  })

  it('/metrics → /metrics', () => {
    expect(resolveActiveRoute(MENU_ROUTES, '/metrics')).toBe('/metrics')
  })

  it('同级更长前缀优先，与数组顺序无关', () => {
    const routes = ['/a', '/a/b', '/c']
    expect(resolveActiveRoute(routes, '/a/b/c')).toBe('/a/b')
    expect(resolveActiveRoute([...routes].reverse(), '/a/b/c')).toBe('/a/b')
  })
})

describe('resolveActiveRoute · 输入稳健性', () => {
  it('忽略 query 与 hash', () => {
    expect(resolveActiveRoute(MENU_ROUTES, '/nodes?cluster_id=3')).toBe('/nodes')
    expect(resolveActiveRoute(MENU_ROUTES, '/routes#top')).toBe('/routes')
  })

  it('忽略尾斜杠（根路径除外）', () => {
    expect(resolveActiveRoute(MENU_ROUTES, '/nodes/')).toBe('/nodes')
    expect(resolveActiveRoute(MENU_ROUTES, '/')).toBe('/')
  })

  it('无匹配返回 null', () => {
    expect(resolveActiveRoute(MENU_ROUTES, '/gone')).toBeNull()
    expect(resolveActiveRoute(MENU_ROUTES, '/nodesx')).toBeNull()
  })
})
