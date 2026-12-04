/**
 * 侧边栏激活项解析（openspec: sidebar-active-route-derivation）。
 *
 * 规则：当前路径与菜单项路径做**最长前缀**匹配，取代 `AppSidebar.vue` 原先手写的
 * `if (item.route === '…') return name === '…'` 路由名清单（2026-12-04 实测该清单 28 条分支
 * 覆盖 32 个菜单项，漏掉 NodeList / ClickHouseConfig / RelayGateways / AuditLog → 那 4 页
 * 侧边栏无任何高亮，且所在分组不自动展开）。判定输入改为菜单自己的 route 列表 → 新增页面零登记。
 *
 * 语义细节：
 * - `/` 仅在路径恰为 `/` 时命中（否则所有页面都会命中“概览”）；
 * - 其余命中条件为 `path === route` 或 `path` 以 `「route + /」` 开头（详情页如 `/node-tasks/42`
 *   自然沿用列表项 `/node-tasks`）；
 * - 多候选取最长者（`/metrics/dashboard` 不会被更短的 `/metrics` 抢走）；同长取字典序最小，
 *   保证同一输入恒得同一结果；
 * - 入参先剥离 `?query` / `#hash` 与尾斜杠，对调用方传参不挑剔。
 */

function normalizePath(path: string): string {
  const cut = path.split(/[?#]/, 1)[0] ?? ''
  if (!cut || cut === '/') return '/'
  return cut.replace(/\/+$/, '') || '/'
}

/**
 * 解析当前路径对应的菜单项路由（即该菜单项应处于激活态）。
 *
 * @param routes 菜单项路由全集（`NavItem.route`）
 * @param path   当前路由路径（`route.path`，允许带 query/hash 与尾斜杠）
 * @returns 命中的菜单项路由；无命中返回 null
 */
export function resolveActiveRoute(routes: readonly string[], path: string): string | null {
  const current = normalizePath(path)
  const candidates = routes
    .map((route) => normalizePath(route))
    .filter((route) => route !== '/' && (current === route || current.startsWith(route + '/')))

  if (current === '/') {
    return routes.some((route) => normalizePath(route) === '/') ? '/' : null
  }
  if (candidates.length === 0) return null

  return candidates.sort((a, b) => b.length - a.length || a.localeCompare(b))[0] ?? null
}
