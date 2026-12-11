import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import RouteFormModal from '@/components/RouteFormModal.vue'

const mockApiGet = vi.fn()
const mockApiPost = vi.fn()
const mockApiPut = vi.fn()

vi.mock('@/api', () => ({
  default: {
    get: (...args: any[]) => mockApiGet(...args),
    post: (...args: any[]) => mockApiPost(...args),
    put: (...args: any[]) => mockApiPut(...args),
  },
}))

vi.mock('ant-design-vue', () => ({
  message: { warning: vi.fn(), success: vi.fn(), error: vi.fn() },
  Tooltip: { template: '<span><slot /></span>' },
}))

const stubs = {
  // 插件选择器内嵌 monaco/json-editor 链路，非本测试主题，整体 stub（与既有 RouteFormModal.test.ts 同款）
  PluginSelector: {
    template: '<div class="plugin-selector-stub" />',
    props: ['modelValue', 'plugins', 'upstreams'],
  },
  ASelect: { template: '<div><slot /></div>' },
  ASelectOption: { template: '<div><slot /></div>' },
  AInput: { template: '<div><slot /></div>' },
  AInputNumber: {
    template: '<input type="number" :value="value" @input="$emit(\'update:value\', $event)" />',
    props: ['value'],
  },
  AInputSearch: { template: '<div><slot /></div>' },
  AButton: { template: '<button :type="type" @click="$emit(\'click\')"><slot /></button>', props: ['type'] },
  ADivider: { template: '<div><slot /></div>' },
  ATag: { template: '<span><slot /></span>' },
}

afterEach(() => {
  document.body.querySelectorAll('.modal-overlay').forEach((el) => el.remove())
})

/** 50001-static 同款：带 2 条 vars */
function makeRouteWithVars() {
  return {
    id: 10,
    cluster_id: 1,
    name: '50001-static',
    uri: '/assets/*',
    methods: 'GET,POST',
    priority: 0,
    status: 1,
    upstream_id: 7,
    description: '',
    advanced_match_enabled: true,
    vars: [
      ['server_port', '==', '50001'],
      ['uri', '~~', '^/assets/.*\\.(css|txt)$'],
    ],
    enable_websocket: false,
    plugin_config_ids: [],
  }
}

/** 50001-config-js 同款：advanced 开启但 vars 为空（现网实况） */
function makeRouteWithoutVars() {
  return {
    id: 7,
    cluster_id: 1,
    name: '50001-config-js',
    uri: '/config.js',
    methods: 'GET,POST',
    priority: 0,
    status: 1,
    upstream_id: 7,
    description: '',
    advanced_match_enabled: true,
    vars: [],
    enable_websocket: false,
    plugin_config_ids: [],
  }
}

/** 带插件组选择的路由 */
function makeRouteWithPluginGroups() {
  return {
    ...makeRouteWithVars(),
    id: 11,
    name: 'route-with-pg',
    uri: '/pg',
    vars: [],
    advanced_match_enabled: false,
    plugin_config_ids: ['pg-uuid-1'],
  }
}

async function openModal(props: Record<string, unknown>) {
  const wrapper = mount(RouteFormModal, {
    props: { visible: false, editingRoute: null, clusters: [{ id: 1, name: 'c1' }], ...props },
    global: { stubs },
  })
  // visible watch 才触发回填，与真实打开方式一致
  await wrapper.setProps({ visible: true })
  await flushPromises()
  return wrapper
}

async function goToAdvancedTab(wrapper: ReturnType<typeof mount>) {
  const tab = wrapper.findAll('.tab-btn').find((b) => b.text().includes('高级匹配'))
  expect(tab, '未找到高级匹配 tab').toBeDefined()
  await tab!.trigger('click')
  await flushPromises()
}

function advancedRuleCount(wrapper: ReturnType<typeof mount>) {
  return wrapper.findAll('.match-rule').length
}

describe('RouteFormModal 会话状态复位（route-form-modal-state-reset）', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/plugins/builtin') return Promise.resolve({ data: { plugins: [] } })
      if (url.includes('/upstreams')) return Promise.resolve({ data: { items: [{ id: 7, name: 'up-1' }] } })
      if (url.includes('/plugin_configs')) {
        return Promise.resolve({
          data: {
            items: [
              { id: 1, edge_uuid: 'pg-uuid-1', name: 'pg-one', current_version: 1, plugins: {}, description: '' },
            ],
          },
        })
      }
      if (url.endsWith('/plugins')) return Promise.resolve({ data: { plugins: [] } })
      return Promise.reject(new Error('unexpected GET: ' + url))
    })
    mockApiPost.mockImplementation((url: string) => {
      if (url === '/clusters/1/routes') return Promise.resolve({ data: { id: 99 } })
      return Promise.reject(new Error('unexpected POST: ' + url))
    })
    mockApiPut.mockImplementation((url: string) => {
      if (/^\/clusters\/1\/routes\/\d+(\/plugins)?$/.test(url)) return Promise.resolve({ data: {} })
      return Promise.reject(new Error('unexpected PUT: ' + url))
    })
  })

  it('T1 先编辑带条件的路由，再编辑空 vars 路由：高级匹配不残留上一路由的条件', async () => {
    // 会话 1：编辑 50001-static（2 条 vars）
    const wrapper = await openModal({ editingRoute: makeRouteWithVars() })
    await goToAdvancedTab(wrapper)
    expect(advancedRuleCount(wrapper)).toBe(2)

    // 关闭（弹窗常驻 DOM，仅 display:none）
    await wrapper.setProps({ visible: false })
    await flushPromises()

    // 会话 2：编辑 50001-config-js（vars=[]）
    await wrapper.setProps({ editingRoute: makeRouteWithoutVars() })
    await wrapper.setProps({ visible: true })
    await flushPromises()
    await goToAdvancedTab(wrapper)

    // 修复前：残留 50001-static 的 2 条；修复后：0 条
    expect(advancedRuleCount(wrapper)).toBe(0)
  })

  it('T1b 会话内防误清守卫不受影响：同一路由回填后条件仍在', async () => {
    const wrapper = await openModal({ editingRoute: makeRouteWithVars() })
    await goToAdvancedTab(wrapper)
    expect(advancedRuleCount(wrapper)).toBe(2)
    // 同一路由仍在会话内（父组件重渲染传回同值），条件不得被清
    await flushPromises()
    expect(advancedRuleCount(wrapper)).toBe(2)
  })

  it('T2 编辑带插件组的路由后新建路由：plugin_config_ids 不残留', async () => {
    const wrapper = await openModal({ editingRoute: makeRouteWithPluginGroups() })
    await flushPromises()

    // 关闭 → 新建（editingRoute=null）
    await wrapper.setProps({ visible: false })
    await flushPromises()
    await wrapper.setProps({ editingRoute: null })
    await wrapper.setProps({ visible: true })
    await flushPromises()

    // 填基础必填项后提交
    const vm = wrapper.vm as any
    vm.form.name = 'new-route'
    vm.form.uri = '/new'
    vm.form.cluster_id = 1
    vm.form.upstream_id = 7
    vm.form.methods = ['GET']
    await wrapper.find('.btn-primary').trigger('click')
    await flushPromises()

    const postCalls = mockApiPost.mock.calls.map((c) => c[0] as string)
    expect(postCalls).toContain('/clusters/1/routes')
    const payload = mockApiPost.mock.calls.find((c) => c[0] === '/clusters/1/routes')?.[1]
    // 修复前：残留 ['pg-uuid-1']；修复后：[]
    expect(payload?.plugin_config_ids).toEqual([])
  })
})
