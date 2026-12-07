/**
 * UserList.vue 真后端分页回归（数据截断修复 + user-list-console-restyle 分页条形态）。
 *
 * 背景：此前页面把 listUsers() 一次性拉回的数据做内存切片，后端默认只回
 * 20 条 → 第 21+ 个用户不可见。现改为 UpstreamList 同款真后端分页：
 * 请求带 page/page_size/keyword/role/status（空值不传），total 来自后端。
 * 分页条 = 外置 ListPager（与节点管理同款），表格 :pagination="false"。
 *
 * mock 规则（AGENTS #43）：URL 感知兜底实现（禁止 mockResolvedValueOnce 顺序链），
 * 响应形状取自真实后端 GET /api/v1/admin/users 的 curl 实测：
 * { total, items: [{ id, username, role, status, created_at, permissions, cluster_ids }] }
 * （真实响应无 page/page_size 字段，故不虚构）。
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountTracked as mount } from '@/__tests__/helpers/cleanupAfterEach'
import { setActivePinia, createPinia } from 'pinia'
import { useAuthStore } from '@/stores/auth'

const mockApiGet = vi.fn()
const mockApiPut = vi.fn()
const mockApiPost = vi.fn()
const mockApiDelete = vi.fn()

vi.mock('@/api', () => ({
  default: {
    get: (...args: any[]) => mockApiGet(...args),
    put: (...args: any[]) => mockApiPut(...args),
    post: (...args: any[]) => mockApiPost(...args),
    delete: (...args: any[]) => mockApiDelete(...args),
  },
}))

// ── 模拟后端 /admin/users：按参数过滤 + 真分页切片 ─────────────────────────
function makeUser(id: number, username: string, overrides: Record<string, any> = {}) {
  return {
    id,
    username,
    role: 'user',
    status: 1,
    created_at: '2026-07-22T00:50:15.983075',
    permissions: [],
    cluster_ids: [],
    ...overrides,
  }
}

const ALL_USERS = [
  ...Array.from({ length: 25 }, (_, i) => makeUser(i + 2, `page-user-${String(i + 1).padStart(2, '0')}`)),
  makeUser(99, 'disabled-user-1', { status: 0 }),
] // 26 个用户：25 启用 + 1 禁用（>20 触发截断场景）

function backendListUsers(params: Record<string, any> = {}) {
  let list = ALL_USERS
  if (params.keyword) list = list.filter((u) => u.username.includes(params.keyword))
  if (params.role) list = list.filter((u) => u.role === params.role)
  if (params.status !== undefined) list = list.filter((u) => u.status === params.status)
  const page = params.page ?? 1
  const size = params.page_size ?? 20
  return { total: list.length, items: list.slice((page - 1) * size, page * size) }
}

function backendStatusCounts(params: Record<string, any> = {}) {
  let list = ALL_USERS
  if (params.keyword) list = list.filter((u) => u.username.includes(params.keyword))
  if (params.role) list = list.filter((u) => u.role === params.role)
  const enabled = list.filter((u) => u.status === 1).length
  return {
    total: list.length,
    enabled,
    disabled: list.length - enabled,
    admin: list.filter((u) => u.role === 'admin').length,
    user: list.filter((u) => u.role !== 'admin').length,
  }
}

const stubs = {
  PageHeader: {
    template: '<div class="page-header"><slot name="stats" /><slot name="actions" /></div>',
    props: ['title', 'description'],
  },
  PageStatBadges: {
    props: ['items'],
    template:
      '<div class="mock-stats"><span v-for="(it, i) in items" :key="i" class="mock-stat">{{ it.value }} {{ it.label }}</span></div>',
  },
  ColumnConfigPopover: {
    props: ['allColumns', 'allActions', 'widthResettable'],
    template: '<div class="mock-col-config"><slot /></div>',
  },
  ListPager: {
    props: ['page', 'pageSize', 'total', 'unit'],
    emits: ['change'],
    template:
      '<div class="mock-pager"><span class="mock-pager-total">{{ total }}</span><button class="mock-pager-next" @click="$emit(\'change\', page + 1, pageSize)">next</button><select class="mock-pager-size" @change="$emit(\'change\', page, Number($event.target.value))"><option value="20">20</option><option value="50">50</option></select></div>',
  },
  AButton: {
    template: '<button class="mock-btn" @click="$emit(\'click\')"><slot /></button>',
    props: ['type', 'size', 'loading'],
  },
  ATable: {
    template:
      '<div class="mock-table"><template v-for="(item, idx) in dataSource" :key="item.id"><slot name="bodyCell" :column="{ key: \'index\' }" :record="item" :index="idx" /><slot name="bodyCell" :column="{ key: \'username\' }" :record="item" :index="idx" /><slot name="bodyCell" :column="{ key: \'role\' }" :record="item" :index="idx" /><slot name="bodyCell" :column="{ key: \'status\' }" :record="item" :index="idx" /><slot name="bodyCell" :column="{ key: \'permissions\' }" :record="item" :index="idx" /><slot name="bodyCell" :column="{ key: \'clusters\' }" :record="item" :index="idx" /><slot name="bodyCell" :column="{ key: \'created_at\' }" :record="item" :index="idx" /><slot name="bodyCell" :column="{ key: \'actions\' }" :record="item" :index="idx" /></template><slot /></div>',
    props: ['columns', 'dataSource', 'loading', 'pagination', 'rowKey', 'size'],
  },
  ADropdown: { template: '<div class="mock-dropdown"><slot /><slot name="overlay" /></div>', props: ['trigger'] },
  AMenu: { template: '<div class="mock-menu"><slot /></div>' },
  AMenuItem: { template: '<div class="mock-menuitem" @click="$emit(\'click\')"><slot /></div>' },
  AMenuDivider: { template: '<hr class="mock-menu-divider" />' },
  ATooltip: { template: '<span><slot name="title" /><slot /></span>' },
  ACheckbox: {
    template: '<input type="checkbox" :checked="checked" @change="$emit(\'update:checked\', $event.target.checked)" />',
    props: ['checked', 'indeterminate'],
  },
  ASwitch: {
    props: ['checked', 'loading'],
    emits: ['change'],
    template: '<button class="mock-switch" :class="{ on: checked }" @click="$emit(\'change\', !checked)" />',
  },
}

async function mountPage() {
  const UserList = (await import('../UserList.vue')).default
  const wrapper = mount(UserList, { global: { stubs } })
  await flushPromises()
  await wrapper.vm.$nextTick()
  return wrapper
}

function getTable(wrapper: Awaited<ReturnType<typeof mountPage>>) {
  return wrapper.findComponent(stubs.ATable)
}

function getPager(wrapper: Awaited<ReturnType<typeof mountPage>>) {
  return wrapper.findComponent(stubs.ListPager)
}

function lastListCallParams(): Record<string, any> | undefined {
  const calls = mockApiGet.mock.calls.filter(([url]) => url === '/admin/users')
  const last = calls[calls.length - 1]
  return last?.[1]?.params
}

describe('UserList.vue 真后端分页（外置 ListPager）', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    const authStore = useAuthStore()
    authStore.user = makeUser(1, 'admin', { role: 'admin' })
    vi.clearAllMocks()
    mockApiGet.mockImplementation((url: string, config?: { params?: Record<string, any> }) => {
      if (url === '/admin/users') {
        return Promise.resolve({ data: backendListUsers(config?.params) })
      }
      if (url === '/admin/users/status-counts') {
        return Promise.resolve({ data: backendStatusCounts(config?.params) })
      }
      if (url === '/clusters') {
        return Promise.resolve({
          data: { items: [{ id: 1, name: 'cluster-a', display_name: '集群A', group_name: '默认' }] },
        })
      }
      if (url === '/admin/users/me') {
        return Promise.resolve({ data: makeUser(1, 'admin', { role: 'admin' }) })
      }
      return Promise.reject(new Error('unknown url: ' + url))
    })
  })

  it('初始加载请求携带 page/page_size，空筛选项不传', async () => {
    await mountPage()
    expect(mockApiGet).toHaveBeenCalledWith('/admin/users', { params: { page: 1, page_size: 20 } })
  })

  it('total 来自后端：ListPager 承载全量计数（表格只渲染当前页 20 条）', async () => {
    const wrapper = await mountPage()
    const table = getTable(wrapper)
    // 表格 :pagination="false"（外置分页）
    expect(table.props('pagination')).toBe(false)
    expect(table.props('dataSource')).toHaveLength(20)
    // 计数由 chips「全部 N」+ ListPager 共同承载（#86：工具条不再有「共 N 个用户」）
    const pager = getPager(wrapper)
    expect(pager.props('total')).toBe(26)
    expect(pager.props('page')).toBe(1)
    expect(pager.props('pageSize')).toBe(20)
    const chips = wrapper.findAll('[data-test="status-chip-row"] .f-chip')
    expect(chips.length).toBe(3)
    expect(chips[0].text()).toContain('26')
    // 工具条不再有「共 N 个用户」计数文案
    expect(wrapper.text()).not.toContain('个用户')
  })

  it('翻页触发新请求并渲染第 2 页数据', async () => {
    const wrapper = await mountPage()
    await getPager(wrapper).find('.mock-pager-next').trigger('click')
    await flushPromises()
    expect(lastListCallParams()).toEqual({ page: 2, page_size: 20 })
    expect(getTable(wrapper).props('dataSource')).toHaveLength(6) // 26 - 20
    expect(getPager(wrapper).props('page')).toBe(2)
  })

  it('修改 pageSize 触发新请求（ListPager 尺寸选择写回 pageSize）', async () => {
    const wrapper = await mountPage()
    await flushPromises()
    await new Promise((r) => requestAnimationFrame(() => r(null)))
    await flushPromises()
    await getPager(wrapper).find('.mock-pager-size').setValue('50')
    await flushPromises()
    expect(lastListCallParams()).toEqual({ page: 1, page_size: 50 })
    expect(getTable(wrapper).props('dataSource')).toHaveLength(26)
  })

  it('关键词筛选：重置到第 1 页并携带 keyword（回车立即触发）', async () => {
    const wrapper = await mountPage()
    await getPager(wrapper).find('.mock-pager-next').trigger('click')
    await flushPromises()
    await wrapper.find('.search-input-wrap input').setValue('disabled')
    await wrapper.find('.search-input-wrap input').trigger('keyup.enter')
    await flushPromises()
    expect(lastListCallParams()).toEqual({ page: 1, page_size: 20, keyword: 'disabled' })
    expect(getTable(wrapper).props('dataSource')).toHaveLength(1)
  })

  it('角色筛选：携带 role 并重置页码（原生 l5-select）', async () => {
    const wrapper = await mountPage()
    const selects = wrapper.findAll('select.l5-select')
    expect(selects.length).toBe(1)
    await selects[0].setValue('admin')
    await flushPromises()
    expect(lastListCallParams()).toEqual({ page: 1, page_size: 20, role: 'admin' })
  })

  it('状态筛选：chips 点击携带数值型 status 并重置页码', async () => {
    const wrapper = await mountPage()
    const chips = wrapper.findAll('[data-test="status-chip-row"] .f-chip')
    const off = chips.find((c) => c.text().includes('禁用'))!
    await off.trigger('click')
    await flushPromises()
    expect(lastListCallParams()).toEqual({ page: 1, page_size: 20, status: 0 })
  })
})

describe('UserList.vue 非管理员路径', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    const authStore = useAuthStore()
    authStore.user = null // 非管理员：getMyProfile 兜底，不分页
    vi.clearAllMocks()
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') {
        return Promise.resolve({ data: { items: [] } })
      }
      if (url === '/admin/users/me') {
        return Promise.resolve({ data: makeUser(2, 'normal-user') })
      }
      return Promise.reject(new Error('unknown url: ' + url))
    })
  })

  it('非管理员走 getMyProfile，ListPager total=1，不调 listUsers；管理聚合（chips/徽标）不渲染', async () => {
    const wrapper = await mountPage()
    expect(mockApiGet).toHaveBeenCalledWith('/admin/users/me')
    expect(mockApiGet).not.toHaveBeenCalledWith('/admin/users', expect.anything())
    expect(getTable(wrapper).props('dataSource')).toHaveLength(1)
    expect(getPager(wrapper).props('total')).toBe(1)
    // 状态 chips 与页头徽标为管理聚合（isAdmin 才渲染）
    expect(wrapper.find('[data-test="status-chip-row"]').exists()).toBe(false)
    expect(wrapper.find('.mock-stats').exists()).toBe(false)
  })
})
