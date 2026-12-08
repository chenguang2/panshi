import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

// 待发布聚合页守卫（frontend-power-features D-2/D-3）：路由/侧栏/权限键 + 纯前端聚合 + 共享工具。
const root = process.cwd()
const read = (rel: string) => readFileSync(resolve(root, rel), 'utf-8')

describe('待发布聚合页接线', () => {
  it('路由注册：/pending-changes + clusters 权限键（不新增键）', () => {
    const router = read('src/router/index.ts')
    expect(router).toMatch(/path: 'pending-changes'/)
    expect(router).toMatch(/name: 'PendingChanges'/)
    const seg = /path: 'pending-changes'[\s\S]*?meta: \{ permission: 'clusters' \}/.exec(router)
    expect(seg, 'meta.permission 必须复用 clusters 键').toBeTruthy()
  })

  it('navMeta 双映射登记（⌘K/面包屑同源）', () => {
    const nav = read('src/router/navMeta.ts')
    expect(nav).toContain("PendingChanges: '核心功能'")
    expect(nav).toContain("PendingChanges: '待发布聚合'")
  })

  it('侧栏核心功能组含待发布入口（统一管理之后）', () => {
    const sidebar = read('src/components/AppSidebar.vue')
    expect(sidebar).toContain("label: '待发布聚合'")
    expect(sidebar).toContain("route: '/pending-changes'")
  })

  it('页面纯前端聚合：共享分页拉取 + pending_publish 口径 + 发布单一入口', () => {
    const page = read('src/views/PendingChanges.vue')
    expect(page).toContain('fetchAllApiPages')
    // pending 口径：逐条读后端直出 pending_publish 字段（#264）
    expect(page).toMatch(/pending_publish !== true/)
    expect(page).toContain('executePublish')
    expect(page).toContain('PublishPreviewModal')
    expect(page).toContain('PublishConfirmModal')
    // 并发上限 4（D-3 懒加载节奏）
    expect(page).toMatch(/Math\.min\(4,/)
  })

  it('平台级空态走 EmptyState（G9 复用，全平台无 pending 不渲染空带）', () => {
    const page = read('src/views/PendingChanges.vue')
    expect(page).toContain('<EmptyState')
    expect(page).toMatch(/totalPending === 0/)
  })
})
