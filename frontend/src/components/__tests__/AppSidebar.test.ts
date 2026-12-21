import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createRouter, createWebHistory } from 'vue-router'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import AppSidebar from '../AppSidebar.vue'
import { useFeaturesStore } from '@/stores/features'

// db-switch-restart-completion：数据库状态接口 mock（其余用例不受影响——
// 未配置时 onMounted 的 try/catch 静默忽略，徽标行不渲染）
const dbApiMocks = {
  getDatabaseStatus: vi.fn(),
}

vi.mock('@/api/database', () => ({
  getDatabaseStatus: (...a: any[]) => dbApiMocks.getDatabaseStatus(...a),
}))

const mockStorage: Record<string, string> = {}

function mockLocalStorage() {
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => mockStorage[key] ?? null,
    setItem: (key: string, value: string) => {
      mockStorage[key] = value
    },
    removeItem: (key: string) => {
      delete mockStorage[key]
    },
    clear: () => {
      Object.keys(mockStorage).forEach((k) => delete mockStorage[k])
    },
    get length() {
      return Object.keys(mockStorage).length
    },
    key: (i: number) => Object.keys(mockStorage)[i] ?? null,
  })
}

describe('AppSidebar.vue', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    mockLocalStorage()
    localStorage.setItem('user', JSON.stringify({ id: 1, username: 'admin', role: 'admin' }))
  })

  const router = createRouter({
    history: createWebHistory(),
    routes: [{ path: '/', name: 'Dashboard', component: { template: '<div />' } }],
  })

  it('renders brand logo section', async () => {
    const wrapper = mount(AppSidebar, {
      global: { plugins: [router] },
    })
    await router.isReady()
    const logo = wrapper.find('.sidebar-logo')
    expect(logo.exists()).toBe(true)
    expect(wrapper.text()).toContain('磐')
  })

  it('renders navigation sections', async () => {
    const wrapper = mount(AppSidebar, {
      global: { plugins: [router] },
    })
    await router.isReady()
    expect(wrapper.text()).toContain('核心功能')
    expect(wrapper.text()).toContain('概览')
    expect(wrapper.text()).toContain('集群管理')
    expect(wrapper.text()).toContain('节点管理')
    expect(wrapper.text()).toContain('插件元数据')
  })

  it('renders system management for admin users', async () => {
    const wrapper = mount(AppSidebar, {
      global: { plugins: [router] },
    })
    await router.isReady()
    expect(wrapper.text()).toContain('系统管理')
  })

  it('renders 运维管理 section', async () => {
    const wrapper = mount(AppSidebar, {
      global: { plugins: [router] },
    })
    await router.isReady()
    expect(wrapper.text()).toContain('运维管理')
  })
})

describe('AppSidebar 分组折叠与活动项定位', () => {
  let scrollIntoViewSpy: ReturnType<typeof vi.spyOn>

  function makeRouter() {
    return createRouter({
      history: createWebHistory(),
      routes: [
        { path: '/', name: 'Dashboard', component: { template: '<div />' } },
        { path: '/tools', name: 'Tools', component: { template: '<div />' } },
        { path: '/nodes', name: 'NodeList', component: { template: '<div />' } },
      ],
    })
  }

  function findSection(wrapper: ReturnType<typeof mount>, title: string) {
    return wrapper.findAll('.sidebar-section').filter((w) => w.find('.sidebar-section-title').text() === title)[0]
  }

  // 注意：不用 isVisible()——jsdom 的 getComputedStyle 在 v-show 运行时切换后有缓存问题，
  // 断言 v-show 写入的 inline style 才是确定性的。
  function isCollapsed(wrapper: ReturnType<typeof mount>, title: string): boolean {
    const section = findSection(wrapper, title)
    return (section.find('.section-items').attributes('style') || '').includes('display: none')
  }

  beforeEach(() => {
    setActivePinia(createPinia())
    mockLocalStorage()
    localStorage.setItem('user', JSON.stringify({ id: 1, username: 'admin', role: 'admin' }))
    // features 未加载时 has() 全 false，feature 门控菜单项会被过滤空
    useFeaturesStore().$patch({ loaded: true })
    scrollIntoViewSpy = vi.fn((_options?: ScrollIntoViewOptions) => {})
    Element.prototype.scrollIntoView = scrollIntoViewSpy
  })

  it('首次访问默认仅展开活动项所在分组', async () => {
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    await nextTick()

    expect(isCollapsed(wrapper, '核心功能')).toBe(false)
    expect(isCollapsed(wrapper, '边缘网络')).toBe(true)
  })

  it('点击分组标题可折叠/展开并持久化到 localStorage', async () => {
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    await nextTick()

    expect(isCollapsed(wrapper, '边缘网络')).toBe(true)

    await findSection(wrapper, '边缘网络').find('.sidebar-section-title').trigger('click')
    await nextTick()
    expect(isCollapsed(wrapper, '边缘网络')).toBe(false)
    expect(JSON.parse(localStorage.getItem('sidebar.expandedSections') || '[]')).toContain('边缘网络')

    await findSection(wrapper, '边缘网络').find('.sidebar-section-title').trigger('click')
    await nextTick()
    expect(isCollapsed(wrapper, '边缘网络')).toBe(true)
    expect(JSON.parse(localStorage.getItem('sidebar.expandedSections') || '[]')).not.toContain('边缘网络')
  })

  it('路由切换自动展开活动分组并滚动定位高亮项', async () => {
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    scrollIntoViewSpy.mockClear()

    await r.push('/tools')
    await nextTick()
    await nextTick()

    expect(isCollapsed(wrapper, '运维管理')).toBe(false)
    expect(JSON.parse(localStorage.getItem('sidebar.expandedSections') || '[]')).toContain('运维管理')
    expect(scrollIntoViewSpy).toHaveBeenCalled()
    const call = scrollIntoViewSpy.mock.calls[0][0] as ScrollIntoViewOptions
    expect(call.block).toBe('nearest')
  })
})

describe('AppSidebar 数据迁移菜单项（db_migration 独立权限键）', () => {
  function makeRouter() {
    return createRouter({
      history: createWebHistory(),
      routes: [
        { path: '/', name: 'Dashboard', component: { template: '<div />' } },
        { path: '/db-migration', name: 'DbMigration', component: { template: '<div />' } },
      ],
    })
  }

  function findNavItem(wrapper: ReturnType<typeof mount>, label: string) {
    return wrapper.findAll('.nav-item').find((w) => w.find('.nav-label').text() === label)
  }

  beforeEach(() => {
    setActivePinia(createPinia())
    mockLocalStorage()
    // features 未加载时 has() 全 false，feature 门控菜单项会被过滤空
    useFeaturesStore().$patch({ loaded: true })
    Element.prototype.scrollIntoView = vi.fn((_options?: ScrollIntoViewOptions) => {})
  })

  it('持有 db_migration 权限的用户可见「数据迁移」入口', async () => {
    localStorage.setItem('user', JSON.stringify({ id: 2, username: 'op', role: 'user' }))
    localStorage.setItem('permissions', JSON.stringify(['db_migration']))
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    const item = findNavItem(wrapper, '数据迁移')
    expect(item).toBeDefined()
    expect(item!.attributes('href')).toBe('/db-migration')
  })

  it('无 db_migration 权限的普通用户不可见（即使持 database_management）', async () => {
    localStorage.setItem('user', JSON.stringify({ id: 3, username: 'viewer', role: 'user' }))
    localStorage.setItem('permissions', JSON.stringify(['database_management', 'clusters']))
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    expect(findNavItem(wrapper, '数据迁移')).toBeUndefined()
    expect(findNavItem(wrapper, '数据库管理')).toBeDefined()
  })
})

describe('AppSidebar 备份与容灾 feature 门控（db_backup）', () => {
  function makeRouter() {
    return createRouter({
      history: createWebHistory(),
      routes: [
        { path: '/', name: 'Dashboard', component: { template: '<div />' } },
        { path: '/backup-management', name: 'BackupManagement', component: { template: '<div />' } },
      ],
    })
  }

  function findNavItem(wrapper: ReturnType<typeof mount>, label: string) {
    return wrapper.findAll('.nav-item').find((w) => w.find('.nav-label').text() === label)
  }

  beforeEach(() => {
    setActivePinia(createPinia())
    mockLocalStorage()
    useFeaturesStore().$patch({ loaded: true })
    Element.prototype.scrollIntoView = vi.fn((_options?: ScrollIntoViewOptions) => {})
  })

  it('feature 开启 + 持 db_backup 权限的普通用户可见「备份与容灾」', async () => {
    localStorage.setItem('user', JSON.stringify({ id: 4, username: 'backup_op', role: 'user' }))
    localStorage.setItem('permissions', JSON.stringify(['db_backup']))
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    const item = findNavItem(wrapper, '备份与容灾')
    expect(item).toBeDefined()
    expect(item!.attributes('href')).toBe('/backup-management')
  })

  it('featuresStore 无 db_backup（显式 false）时菜单项隐藏（即使持权限）', async () => {
    localStorage.setItem('user', JSON.stringify({ id: 5, username: 'backup_view', role: 'user' }))
    localStorage.setItem('permissions', JSON.stringify(['db_backup']))
    useFeaturesStore().$patch({ loaded: true, features: { db_backup: false } })
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    expect(findNavItem(wrapper, '备份与容灾')).toBeUndefined()
  })

  it('featuresStore 无 relay_gateway 时中继区域管理隐藏（即使持权限）', async () => {
    localStorage.setItem('user', JSON.stringify({ id: 6, username: 'relay_view', role: 'user' }))
    localStorage.setItem('permissions', JSON.stringify(['relay_gateway']))
    useFeaturesStore().$patch({ loaded: true, features: { relay_gateway: false } })
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    expect(findNavItem(wrapper, '中继区域管理')).toBeUndefined()
  })

  it('featuresStore 有 relay_gateway 且持权限时中继区域管理可见', async () => {
    localStorage.setItem('user', JSON.stringify({ id: 7, username: 'relay_view_on', role: 'user' }))
    localStorage.setItem('permissions', JSON.stringify(['relay_gateway']))
    useFeaturesStore().$patch({ loaded: true, features: { relay_gateway: true } })
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    const item = findNavItem(wrapper, '中继区域管理')
    expect(item).toBeDefined()
    expect(item!.attributes('href')).toBe('/relay-gateways')
  })
})

describe('AppSidebar 数据库徽标待重启态（db-switch-restart-completion）', () => {
  // a-tooltip 在 jsdom 未注册：用 stub 同时渲染 #title 与默认插槽，便于断言 tooltip 内容
  const tooltipStub = {
    template: '<div class="tooltip-wrap"><div class="tooltip-title"><slot name="title" /></div><slot /></div>',
  }

  function makeRouter() {
    return createRouter({
      history: createWebHistory(),
      routes: [{ path: '/', name: 'Dashboard', component: { template: '<div />' } }],
    })
  }

  function statusPayload(pendingRestart: boolean) {
    return {
      data: {
        active: {
          id: 'conn_1',
          type: 'sqlite',
          name: '本地 SQLite',
          display_address: './data/panshi.db',
        },
        connections_count: 1,
        version: 1,
        pending_restart: pendingRestart,
      },
    }
  }

  beforeEach(() => {
    setActivePinia(createPinia())
    mockLocalStorage()
    localStorage.setItem('user', JSON.stringify({ id: 1, username: 'admin', role: 'admin' }))
    useFeaturesStore().$patch({ loaded: true })
    Element.prototype.scrollIntoView = vi.fn((_options?: ScrollIntoViewOptions) => {})
    dbApiMocks.getDatabaseStatus.mockReset()
  })

  it('pending_restart=false：徽标文案不含待重启标记，tooltip 无旧库说明', async () => {
    dbApiMocks.getDatabaseStatus.mockResolvedValue(statusPayload(false))
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r], stubs: { 'a-tooltip': tooltipStub } } })
    await r.isReady()
    await flushPromises()

    const label = wrapper.find('.sidebar-db-text')
    expect(label.exists()).toBe(true)
    expect(label.text()).toContain('SQLite')
    expect(label.text()).not.toContain('待重启')
    expect(wrapper.find('.tooltip-title').text()).not.toContain('数据仍来自旧库')
    expect(wrapper.find('.sidebar-db-dot.pending').exists()).toBe(false)
  })

  it('pending_restart=true：徽标追加（待重启），tooltip 说明数据仍来自旧库，状态点警示色', async () => {
    dbApiMocks.getDatabaseStatus.mockResolvedValue(statusPayload(true))
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r], stubs: { 'a-tooltip': tooltipStub } } })
    await r.isReady()
    await flushPromises()

    expect(wrapper.find('.sidebar-db-text').text()).toContain('（待重启）')
    expect(wrapper.find('.tooltip-title').text()).toContain('切换待重启生效，数据仍来自旧库')
    expect(wrapper.find('.sidebar-db-dot.pending').exists()).toBe(true)
  })
})

describe('AppSidebar 证书管理分组（ssl-cert-management）', () => {
  function makeRouter() {
    return createRouter({
      history: createWebHistory(),
      routes: [
        { path: '/', name: 'Dashboard', component: { template: '<div />' } },
        { path: '/ssl/ca', name: 'CaCertList', component: { template: '<div />' } },
        { path: '/ssl/server', name: 'ServerCertList', component: { template: '<div />' } },
      ],
    })
  }

  function findNavItem(wrapper: ReturnType<typeof mount>, label: string) {
    return wrapper.findAll('.nav-item').find((w) => w.find('.nav-label').text() === label)
  }

  beforeEach(() => {
    setActivePinia(createPinia())
    mockLocalStorage()
    useFeaturesStore().$patch({ loaded: true })
    Element.prototype.scrollIntoView = vi.fn((_options?: ScrollIntoViewOptions) => {})
  })

  it('「证书管理」分组位于核心功能之后，含 CA 根证书/服务器证书两项', async () => {
    localStorage.setItem('user', JSON.stringify({ id: 11, username: 'cert_op', role: 'user' }))
    localStorage.setItem('permissions', JSON.stringify(['ssl_cert']))
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    const titles = wrapper.findAll('.sidebar-section-title').map((w) => w.text())
    const coreIdx = titles.indexOf('核心功能')
    const certIdx = titles.indexOf('证书管理')
    expect(certIdx).toBeGreaterThan(-1)
    // 批 9 后核心功能与证书管理之间插入「监控」组：断言放宽为「位于核心功能之后」
    expect(certIdx).toBeGreaterThan(coreIdx)
    const ca = findNavItem(wrapper, 'CA 根证书')
    const server = findNavItem(wrapper, '服务器证书')
    expect(ca).toBeDefined()
    expect(ca!.attributes('href')).toBe('/ssl/ca')
    expect(server).toBeDefined()
    expect(server!.attributes('href')).toBe('/ssl/server')
  })

  it('核心功能分组不再含「SSL 证书」旧入口', async () => {
    localStorage.setItem('user', JSON.stringify({ id: 12, username: 'cert_op2', role: 'user' }))
    localStorage.setItem('permissions', JSON.stringify(['ssl_cert']))
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    expect(findNavItem(wrapper, 'SSL 证书')).toBeUndefined()
  })

  it('featuresStore 无 ssl_cert（显式 false）时证书管理两项隐藏（即使持权限）', async () => {
    localStorage.setItem('user', JSON.stringify({ id: 13, username: 'cert_view', role: 'user' }))
    localStorage.setItem('permissions', JSON.stringify(['ssl_cert']))
    useFeaturesStore().$patch({ loaded: true, features: { ssl_cert: false } })
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    expect(findNavItem(wrapper, 'CA 根证书')).toBeUndefined()
    expect(findNavItem(wrapper, '服务器证书')).toBeUndefined()
  })
})

// ── 品牌配置化（branding-configuration D2）：侧边栏文案并入 brand_name ────────

describe('AppSidebar 品牌配置化（branding-configuration）', () => {
  function makeRouter() {
    return createRouter({
      history: createWebHistory(),
      routes: [{ path: '/', name: 'Dashboard', component: { template: '<div />' } }],
    })
  }

  beforeEach(() => {
    setActivePinia(createPinia())
    mockLocalStorage()
    localStorage.setItem('user', JSON.stringify({ id: 1, username: 'admin', role: 'admin' }))
    useFeaturesStore().$patch({ loaded: true })
    Element.prototype.scrollIntoView = vi.fn((_options?: ScrollIntoViewOptions) => {})
  })

  it('默认值下侧边栏显示「磐石 Gateway」+「v1.0」（D2：磐石 Admin → 磐石 Gateway 有意统一）', async () => {
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    expect(wrapper.find('.sidebar-logo-text').text()).toBe('磐石 Gateway')
    expect(wrapper.find('.sidebar-logo-version').text()).toBe('v1.0')
  })

  it('branding 配置值驱动侧边栏品牌文案与版本徽标', async () => {
    useFeaturesStore().$patch({
      branding: {
        system_name: '星门',
        brand_name: '星门 Gateway',
        product_name: 'Xingmen Gateway Admin',
        version: 'v2.1',
      },
    })
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    expect(wrapper.find('.sidebar-logo-text').text()).toBe('星门 Gateway')
    expect(wrapper.find('.sidebar-logo-version').text()).toBe('v2.1')
  })
})

// ── central-management-ux-review-fixes 批 9：菜单信息架构重组 ────────────────
// 综合（杂物抽屉）解散：统一管理→核心功能（概览后），指标总览/查询/ClickHouse 配置→新「监控」组；
// 中继区域管理→运维管理（运行时拓扑运维非平台管理）；系统管理与运维管理对调（管理面收尾）。

describe('AppSidebar 菜单信息架构（批 9）', () => {
  function makeRouter() {
    return createRouter({
      history: createWebHistory(),
      routes: [
        { path: '/', name: 'Dashboard', component: { template: '<div />' } },
        { path: '/central-management', name: 'CentralManagement', component: { template: '<div />' } },
        { path: '/metrics-overview', name: 'MetricsOverview', component: { template: '<div />' } },
        { path: '/relay-gateways', name: 'RelayGateways', component: { template: '<div />' } },
      ],
    })
  }

  function findNavItem(wrapper: ReturnType<typeof mount>, label: string) {
    return wrapper.findAll('.nav-item').find((w) => w.find('.nav-label').text() === label)
  }

  function sectionTitles(wrapper: ReturnType<typeof mount>) {
    return wrapper.findAll('.sidebar-section-title').map((w) => w.text().trim())
  }

  function sectionItemLabels(wrapper: ReturnType<typeof mount>, title: string) {
    const section = wrapper
      .findAll('.sidebar-section')
      .find((w) => w.find('.sidebar-section-title').text().trim() === title)
    return section ? section.findAll('.nav-label').map((w) => w.text().trim()) : []
  }

  beforeEach(() => {
    setActivePinia(createPinia())
    mockLocalStorage()
    localStorage.setItem('user', JSON.stringify({ id: 1, username: 'admin', role: 'admin' }))
    useFeaturesStore().$patch({ loaded: true })
  })

  it('组序：核心功能 → 证书管理 → 边缘网络 → 监控 → 运维管理 → 系统管理；「综合」解散（监控在边缘网络后，用户裁决）', async () => {
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    expect(sectionTitles(wrapper)).toEqual(['核心功能', '证书管理', '边缘网络', '监控', '运维管理', '系统管理'])
  })

  it('核心功能：概览之后是统一管理、待发布聚合（批次③ P-2）、再集群管理', async () => {
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    const labels = sectionItemLabels(wrapper, '核心功能')
    // frontend-power-features P-2：待发布聚合插在统一管理之后（发布工作流聚合视图贴邻聚合运维台）
    expect(labels.slice(0, 4)).toEqual(['概览', '统一管理', '待发布聚合', '集群管理'])
    expect(labels).toContain('静态资源')
  })

  it('监控组：指标总览（落地页在前）→ 指标查询 → ClickHouse 配置', async () => {
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    expect(sectionItemLabels(wrapper, '监控')).toEqual(['指标总览', '指标查询', 'ClickHouse 配置'])
  })

  it('中继区域管理归运维管理；系统管理不再含 ClickHouse 配置与中继区域管理', async () => {
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    expect(sectionItemLabels(wrapper, '运维管理')).toContain('中继区域管理')
    const sys = sectionItemLabels(wrapper, '系统管理')
    expect(sys).not.toContain('ClickHouse 配置')
    expect(sys).not.toContain('中继区域管理')
    expect(sys).not.toContain('插件开关')
    expect(sys).toContain('用户管理')
    expect(sys).toContain('数据库管理')
  })

  it('插件开关归核心功能（静态资源之后，用户裁决），permission=plugin_management + feature 门控', async () => {
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    const core = sectionItemLabels(wrapper, '核心功能')
    expect(core[core.length - 1]).toBe('插件开关')
    const item = findNavItem(wrapper, '插件开关')
    expect(item).toBeDefined()
    expect(item!.attributes('href')).toBe('/plugin-switches')
  })
})

describe('AppSidebar 待发布聚合 feature 门控（pending_changes）', () => {
  function makeRouter() {
    return createRouter({
      history: createWebHistory(),
      routes: [
        { path: '/', name: 'Dashboard', component: { template: '<div />' } },
        { path: '/pending-changes', name: 'PendingChanges', component: { template: '<div />' } },
      ],
    })
  }
  function findNavItem(wrapper: ReturnType<typeof mount>, label: string) {
    return wrapper.findAll('.nav-item').find((w) => w.find('.nav-label').text() === label)
  }
  beforeEach(() => {
    setActivePinia(createPinia())
    mockLocalStorage()
    Element.prototype.scrollIntoView = vi.fn((_options?: ScrollIntoViewOptions) => {})
  })

  it('feature 开启 + 持 clusters 权限 → 「待发布聚合」可见', async () => {
    localStorage.setItem('user', JSON.stringify({ id: 7, username: 'pc_view', role: 'user' }))
    localStorage.setItem('permissions', JSON.stringify(['clusters']))
    useFeaturesStore().$patch({ loaded: true, features: { pending_changes: true } })
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    const item = findNavItem(wrapper, '待发布聚合')
    expect(item).toBeDefined()
    expect(item!.attributes('href')).toBe('/pending-changes')
  })

  it('pending_changes 显式 false → 菜单项隐藏（即使持 clusters 权限）', async () => {
    localStorage.setItem('user', JSON.stringify({ id: 8, username: 'pc_off', role: 'user' }))
    localStorage.setItem('permissions', JSON.stringify(['clusters']))
    useFeaturesStore().$patch({ loaded: true, features: { pending_changes: false } })
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    expect(findNavItem(wrapper, '待发布聚合')).toBeUndefined()
  })
})

describe('AppSidebar edge.env 高级配置 feature 门控（edge_env_expert_mode）', () => {
  function makeRouter() {
    return createRouter({
      history: createWebHistory(),
      routes: [
        { path: '/', name: 'Dashboard', component: { template: '<div />' } },
        { path: '/edge-env', name: 'EdgeEnv', component: { template: '<div />' } },
        { path: '/edge-env/advanced', name: 'EdgeEnvAdvanced', component: { template: '<div />' } },
      ],
    })
  }
  function findNavItem(wrapper: ReturnType<typeof mount>, label: string) {
    return wrapper.findAll('.nav-item').find((w) => w.find('.nav-label').text() === label)
  }
  beforeEach(() => {
    setActivePinia(createPinia())
    mockLocalStorage()
    Element.prototype.scrollIntoView = vi.fn((_options?: ScrollIntoViewOptions) => {})
  })

  it('feature 显式 false 时不显示高级配置，即使有 edge_env 权限', async () => {
    localStorage.setItem('user', JSON.stringify({ id: 20, username: 'ops', role: 'user' }))
    localStorage.setItem('permissions', JSON.stringify(['edge_env']))
    useFeaturesStore().$patch({ loaded: true, features: { edge_env: true, edge_env_expert_mode: false } })
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    expect(findNavItem(wrapper, 'edge.env 配置')).toBeDefined()
    expect(findNavItem(wrapper, 'edge.env 高级配置')).toBeUndefined()
  })

  it('feature 未列出时按 opt-out 默认开启，显示高级配置', async () => {
    localStorage.setItem('user', JSON.stringify({ id: 23, username: 'ops', role: 'user' }))
    localStorage.setItem('permissions', JSON.stringify(['edge_env']))
    useFeaturesStore().$patch({ loaded: true, features: { edge_env: true } })
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    expect(findNavItem(wrapper, 'edge.env 高级配置')).toBeDefined()
  })

  it('feature 开启且持 edge_env 权限时显示高级配置并指向 /edge-env/advanced', async () => {
    localStorage.setItem('user', JSON.stringify({ id: 21, username: 'ops', role: 'user' }))
    localStorage.setItem('permissions', JSON.stringify(['edge_env']))
    useFeaturesStore().$patch({
      loaded: true,
      features: { edge_env: true, edge_env_expert_mode: true },
    })
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    const item = findNavItem(wrapper, 'edge.env 高级配置')
    expect(item).toBeDefined()
    expect(item!.attributes('href')).toBe('/edge-env/advanced')
  })

  it('feature 开启但无 edge_env 权限时不显示', async () => {
    localStorage.setItem('user', JSON.stringify({ id: 22, username: 'ops', role: 'user' }))
    localStorage.setItem('permissions', JSON.stringify([]))
    useFeaturesStore().$patch({
      loaded: true,
      features: { edge_env: true, edge_env_expert_mode: true },
    })
    const r = makeRouter()
    const wrapper = mount(AppSidebar, { global: { plugins: [r] } })
    await r.isReady()
    expect(findNavItem(wrapper, 'edge.env 高级配置')).toBeUndefined()
  })
})
