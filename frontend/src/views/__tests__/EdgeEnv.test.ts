import { describe, it, expect, vi, beforeEach } from 'vitest'
import { ref } from 'vue'
import { mount, flushPromises } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import { useFeaturesStore } from '@/stores/features'

const mockApiGet = vi.fn()
const mockApiPost = vi.fn()

vi.mock('@/api', () => ({
  default: {
    get: (...args: any[]) => mockApiGet(...args),
    post: (...args: any[]) => mockApiPost(...args),
  },
}))

const mockReadStream = vi.fn()
vi.mock('@/api/edgeEnv', () => ({
  readEdgeEnvStream: (...args: unknown[]) => mockReadStream(...args),
}))

const mockRouterReplace = vi.fn()
const mockOnBeforeRouteLeave = vi.fn()
vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {} }),
  useRouter: () => ({ replace: (...args: unknown[]) => mockRouterReplace(...args) }),
  onBeforeRouteLeave: (...args: unknown[]) => mockOnBeforeRouteLeave(...args),
}))

const mockMessage = { success: vi.fn(), warning: vi.fn(), error: vi.fn() }
vi.mock('ant-design-vue', () => ({
  message: mockMessage,
  Select: {
    name: 'ASelect',
    props: ['options', 'placeholder', 'showSearch', 'disabled'],
    template: '<span class="a-select-stub" />',
  },
}))

const installState = ref(false)
const mockInstallStart = vi.fn()
vi.mock('@/composables/useInstallStream', () => ({
  useInstallStream: () => ({
    installing: installState,
    start: (...args: unknown[]) => mockInstallStart(...args),
    cancel: vi.fn(),
    forceComplete: vi.fn(),
  }),
}))

const stubs = {
  PageHeader: { template: '<div class="page-header"><slot name="actions" /></div>', props: ['title', 'description'] },
  MonacoEditor: { template: '<div class="mock-editor" />' },
  VersionManagementModal: { template: '<div class="mock-version-modal" />' },
}

/** a-select 族桩（组件运行时经 app.use(Antd) 全局注册，测试按 PascalCase 注册解析 kebab 标签） */
const aSelectComps = {
  ASelect: {
    template: '<span class="a-select-stub"><slot /></span>',
    props: ['value', 'placeholder', 'showSearch', 'disabled', 'filterOption'],
  },
  ASelectOptGroup: { template: '<span class="a-opt-group">{{ label }}<slot /></span>', props: ['label'] },
  ASelectOption: { template: '<span class="a-opt"><slot /></span>', props: ['value'] },
}
const mountGlobal = { global: { stubs, components: aSelectComps } }

const MOCK_CLUSTERS = {
  items: [
    { id: 1, display_name: '生产集群', group_name: '线上' },
    { id: 2, display_name: '预发集群', group_name: '预发' },
    { id: 3, display_name: '测试集群', group_name: '' },
  ],
}

describe('EdgeEnv.vue', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') return Promise.resolve({ data: MOCK_CLUSTERS })
      return Promise.reject(new Error('unknown url: ' + url))
    })
  })

  it('renders page header', async () => {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    expect(wrapper.find('.page-header').exists()).toBe(true)
  })

  it('工作台布局：搜索框与原生节点下拉移除，节点由左侧节点栏卡片承载', async () => {
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') return Promise.resolve({ data: MOCK_CLUSTERS })
      if (url.startsWith('/clusters/1/nodes')) {
        return Promise.resolve({
          data: {
            items: [
              { id: 10, ip: '192.168.0.13', management_port: 16621, status: 1, edge_path: '/work/uapm/uap-edge' },
            ],
          },
        })
      }
      return Promise.reject(new Error('unknown url: ' + url))
    })
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    expect(wrapper.findAll('input[type="text"]').length).toBe(0)
    expect(wrapper.findAll('select').length).toBe(0)
    const vm = wrapper.vm as any
    vm.activeClusterId = 1
    await vm.onClusterChange()
    await flushPromises()
    expect(wrapper.findAll('.ee-node-card').length).toBe(1)
    expect(wrapper.text()).toContain('192.168.0.13:16621')
    expect(wrapper.text()).toContain('/work/uapm/uap-edge')
    wrapper.unmount()
  })

  it('集群分组以 optgroup 展示（线上/预发 + 未分组兜底）', async () => {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    const text = wrapper.text()
    expect(text).toContain('生产集群')
    expect(text).toContain('预发集群')
    expect(text).toContain('线上')
    expect(text).toContain('预发')
    expect(text).toContain('未分组')
  })
})

describe('EdgeEnv.vue publish node selection', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') return Promise.resolve({ data: MOCK_CLUSTERS })
      if (url.startsWith('/clusters/1/nodes')) {
        return Promise.resolve({
          data: {
            items: [
              { id: 10, ip: '10.0.0.1', management_port: 9180, status: 1 },
              { id: 11, ip: '10.0.0.2', management_port: 9180, status: 1 },
              { id: 12, ip: '10.0.0.3', management_port: 9180, status: 0 },
            ],
          },
        })
      }
      return Promise.reject(new Error('unknown url: ' + url))
    })
  })

  async function mountWithClusterAndNodes() {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    // 选中集群1
    const vm = wrapper.vm as any
    vm.activeClusterId = 1
    await vm.onClusterChange()
    await flushPromises()
    return wrapper
  }

  it('打开节点选择弹窗默认勾选全部在线节点，离线节点不勾选', async () => {
    const wrapper = await mountWithClusterAndNodes()
    const vm = wrapper.vm as any
    expect(vm.allNodes.length).toBe(3)
    vm.openNodeSelection()
    expect(vm.selectedPublishNodeIds).toEqual([10, 11])
    expect(vm.selectedPublishNodeIds).not.toContain(12)
    wrapper.unmount()
  })

  it('selectAllPublishNodes 仅作用于在线节点（离线不选入）', async () => {
    const wrapper = await mountWithClusterAndNodes()
    const vm = wrapper.vm as any
    vm.clearAllPublishNodes()
    vm.selectAllPublishNodes()
    expect(vm.selectedPublishNodeIds).toEqual([10, 11])
    expect(vm.selectedPublishNodeIds).not.toContain(12)
    wrapper.unmount()
  })

  it('clearAllPublishNodes deselects all', async () => {
    const wrapper = await mountWithClusterAndNodes()
    const vm = wrapper.vm as any
    vm.openNodeSelection()
    vm.clearAllPublishNodes()
    expect(vm.selectedPublishNodeIds.length).toBe(0)
    wrapper.unmount()
  })

  it('togglePublishNode 忽略离线节点、正常切换在线节点', async () => {
    const wrapper = await mountWithClusterAndNodes()
    const vm = wrapper.vm as any
    vm.clearAllPublishNodes()
    vm.togglePublishNode({ id: 12, status: 0 })
    expect(vm.selectedPublishNodeIds).toEqual([])
    vm.togglePublishNode({ id: 10, status: 1 })
    expect(vm.selectedPublishNodeIds).toEqual([10])
    vm.togglePublishNode({ id: 10, status: 1 })
    expect(vm.selectedPublishNodeIds).toEqual([])
    wrapper.unmount()
  })

  it('红字时机：弹窗打开不报错；确认时 0 选中才显示', async () => {
    const wrapper = await mountWithClusterAndNodes()
    const vm = wrapper.vm as any
    vm.openNodeSelection()
    await wrapper.vm.$nextTick()
    expect(wrapper.text()).not.toContain('请至少选择一个节点')
    vm.clearAllPublishNodes()
    await vm.executePublish()
    expect(mockInstallStart).not.toHaveBeenCalled()
    await wrapper.vm.$nextTick()
    expect(wrapper.text()).toContain('请至少选择一个节点')
    vm.openNodeSelection()
    await wrapper.vm.$nextTick()
    expect(wrapper.text()).not.toContain('请至少选择一个节点')
    wrapper.unmount()
  })

  it('弹窗显示后果说明行与在线台数计数', async () => {
    const wrapper = await mountWithClusterAndNodes()
    const vm = wrapper.vm as any
    vm.openNodeSelection()
    await wrapper.vm.$nextTick()
    const text = wrapper.text()
    expect(text).toContain('将把上述内容写入所选节点并执行 edge init/reload 生效')
    expect(text).toContain('在线 2 台')
    wrapper.unmount()
  })
})

describe('EdgeEnv.vue 部署进度 · 经中继 / 直连 标注', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') return Promise.resolve({ data: MOCK_CLUSTERS })
      if (url.startsWith('/clusters/1/nodes')) {
        return Promise.resolve({
          data: {
            items: [
              { id: 10, ip: '10.0.0.1', management_port: 9180, status: 1 },
              { id: 11, ip: '10.0.0.2', management_port: 9180, status: 1 },
            ],
          },
        })
      }
      return Promise.reject(new Error('unknown url: ' + url))
    })
  })

  /** 挂载并启动一次部署，返回捕获到的 SSE handlers */
  async function startDeploy() {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    const vm = wrapper.vm as any
    vm.activeClusterId = 1
    vm.selectedPublishNodeIds = [10, 11]
    void vm.executePublish()
    await flushPromises()
    const handlers = mockInstallStart.mock.calls.at(-1)![2]
    return { wrapper, handlers }
  }

  const line = (e: Record<string, unknown>) => JSON.stringify(e)

  it('node_start 带 route → 节点行尾部渲染（经中继）/（直连）', async () => {
    const { wrapper, handlers } = await startDeploy()
    handlers.onLine(line({ type: 'node_start', ip: '10.0.0.1', index: 1, total: 2, route: 'relay' }))
    handlers.onLine(line({ type: 'node_start', ip: '10.0.0.2', index: 2, total: 2, route: 'direct' }))
    await wrapper.vm.$nextTick()
    const text = wrapper.text()
    expect(text).toContain('（经中继）')
    expect(text).toContain('（直连）')
    wrapper.unmount()
  })

  it('node_done 带 route → 标注保留', async () => {
    const { wrapper, handlers } = await startDeploy()
    handlers.onLine(line({ type: 'node_start', ip: '10.0.0.1', index: 1, total: 1, route: 'relay' }))
    handlers.onLine(
      line({ type: 'node_done', ip: '10.0.0.1', status: 'success', route: 'relay', relay_via: 'jboss@192.168.0.13' }),
    )
    await wrapper.vm.$nextTick()
    expect(wrapper.text()).toContain('（经中继）')
    wrapper.unmount()
  })

  it('无 route 字段 → 不渲染任何路径标注（向后兼容）', async () => {
    const { wrapper, handlers } = await startDeploy()
    handlers.onLine(line({ type: 'node_start', ip: '10.0.0.1', index: 1, total: 1 }))
    handlers.onLine(line({ type: 'node_done', ip: '10.0.0.1', status: 'success' }))
    await wrapper.vm.$nextTick()
    const text = wrapper.text()
    expect(text).toContain('10.0.0.1')
    expect(text).not.toContain('（经中继）')
    expect(text).not.toContain('（直连）')
    wrapper.unmount()
  })
})

describe('EdgeEnv.vue 读取结果 · 经中继 / 直连 标注', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') return Promise.resolve({ data: MOCK_CLUSTERS })
      if (url.startsWith('/clusters/1/nodes')) {
        return Promise.resolve({
          data: { items: [{ id: 10, ip: '10.0.0.1', management_port: 9180, status: 1 }] },
        })
      }
      return Promise.reject(new Error('unknown url: ' + url))
    })
  })

  /** 挂载并启动一次读取，返回捕获到的 read-stream onEvent 回调 */
  async function startRead() {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    const vm = wrapper.vm as any
    vm.activeClusterId = 1
    await vm.onClusterChange()
    await flushPromises()
    vm.editorContent = ''
    void vm.startReadTemplate()
    await flushPromises()
    const onEvent = mockReadStream.mock.calls.at(-1)![2]
    return { wrapper, onEvent, vm }
  }

  it('content 带 route=relay → toast「…（经中继）」+ 弹窗自动关（决策点 A）', async () => {
    const { wrapper, onEvent, vm } = await startRead()
    onEvent({ type: 'content', content: 'deploy: {}', route: 'relay', relay_via: 'jboss@192.168.0.13' })
    await flushPromises()
    expect(mockMessage.success).toHaveBeenCalledWith('已载入 10.0.0.1 的当前配置（经中继）')
    expect(vm.readModalVisible).toBe(false)
    wrapper.unmount()
  })

  it('content 带 route=direct → toast「…（直连）」', async () => {
    const { wrapper, onEvent } = await startRead()
    onEvent({ type: 'content', content: 'deploy: {}', route: 'direct' })
    await flushPromises()
    expect(mockMessage.success).toHaveBeenCalledWith('已载入 10.0.0.1 的当前配置（直连）')
    wrapper.unmount()
  })

  it('content 无 route 字段 → toast 无路径后缀（向后兼容）', async () => {
    const { wrapper, onEvent } = await startRead()
    onEvent({ type: 'content', content: 'deploy: {}' })
    await flushPromises()
    expect(mockMessage.success).toHaveBeenCalledWith('已载入 10.0.0.1 的当前配置')
    wrapper.unmount()
  })
})

// ── F1-NEW-07：入口守卫（未选集群 / 节点时不发起 SSE） ──

describe('EdgeEnv.vue 入口守卫 · 未选集群/节点不发起 SSE', () => {
  const responses = new Map<string, { data: unknown }>()

  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    responses.clear()
    responses.set('/clusters', { data: MOCK_CLUSTERS })
    responses.set('/clusters/1/nodes', {
      data: { items: [{ id: 10, ip: '10.0.0.1', management_port: 9180, status: 1 }] },
    })
    mockApiGet.mockImplementation((url: string) => {
      const hit = responses.get(url)
      if (!hit) return Promise.reject(new Error(`unexpected GET: ${url}`))
      return Promise.resolve(hit)
    })
  })

  async function mountPage() {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    await wrapper.vm.$nextTick()
    return wrapper
  }

  it('startReadTemplate：未选集群或未选节点时不发起读取 SSE', async () => {
    const wrapper = await mountPage()
    const vm = wrapper.vm as any
    // 两者都未选（挂载后的初始态）
    await vm.startReadTemplate()
    expect(mockReadStream).not.toHaveBeenCalled()
    // 仅选节点、集群仍为空
    vm.selectedNodeId = 10
    await vm.startReadTemplate()
    expect(mockReadStream).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('limitHint：编辑内容缺 http.admin 上限时提示 pack 基线 32MB 并预告自动补齐', async () => {
    // 平台上限 132（features store 由 main.ts 启动时加载；测试内直接置位）
    const { useFeaturesStore } = await import('@/stores/features')
    const features = useFeaturesStore()
    features.limits = { static_zip_max_mb: 132 }
    features.loaded = true
    const wrapper = await mountPage()
    const vm = wrapper.vm as any
    // 编辑器与状态条都在「已选集群且有节点」的卡片分支内（设计：编辑页收成一张卡）
    vm.activeClusterId = 1
    vm.nodes = [
      { id: 1, ip: '192.168.0.13', management_port: 16621, status: 1, edge_path: '/work/jboss/uapm-2/uap-edge' },
    ]
    vm.allNodes = vm.nodes
    vm.editorContent =
      'deploy:\n  http:\n    client_max_body_size: 132m\n    admin:\n      listen:\n        - addr: 0.0.0.0:16621\n'
    await wrapper.vm.$nextTick()
    const hint = vm.limitHint
    expect(hint).toBeTruthy()
    expect(hint.sufficient).toBe(false)
    expect(hint.willAutoFill).toBe(true)
    expect(hint.text).toContain('pack 默认 32MB')
    // 断言反转（edge-env-page-parity）：提示由「状态条小字」改为「编辑器上方整条警示」
    const strip = wrapper.find('[data-test="edge-limit-hint"]')
    expect(strip.exists()).toBe(true)
    expect(strip.classes()).toContain('ee-warn-bar')
    expect(strip.text()).toContain('pack 默认 32MB')
    // 对齐后不再警示
    vm.editorContent = vm.editorContent.replace(
      '        - addr: 0.0.0.0:16621\n',
      '        - addr: 0.0.0.0:16621\n      client_max_body_size: 132m\n',
    )
    await wrapper.vm.$nextTick()
    expect(vm.limitHint.sufficient).toBe(true)
    // 匹配后整条警示不渲染（而不是退化成灰色小字）
    expect(wrapper.find('[data-test="edge-limit-hint"]').exists()).toBe(false)
    // 状态条常驻口径胶囊
    const chip = wrapper.find('[data-test="edge-limit-chip"]')
    expect(chip.exists()).toBe(true)
    expect(chip.classes()).toContain('ok')
    expect(chip.text()).toBe('上限 132MB / 平台 132MB')
    wrapper.unmount()
  })

  it('executePublish：未选集群或未选节点时不发起部署 SSE', async () => {
    const wrapper = await mountPage()
    const vm = wrapper.vm as any
    // 集群未选
    vm.selectedPublishNodeIds = [10]
    vm.editorContent = 'deploy: {}'
    await vm.executePublish()
    expect(mockInstallStart).not.toHaveBeenCalled()
    // 集群已选但节点选择为空
    vm.activeClusterId = 1
    vm.selectedPublishNodeIds = []
    await vm.executePublish()
    expect(mockInstallStart).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('onPublishClick：未选集群或编辑器为空时不进入发布流程', async () => {
    const wrapper = await mountPage()
    const vm = wrapper.vm as any
    // 未选集群：直接返回
    vm.onPublishClick()
    await wrapper.vm.$nextTick()
    expect(vm.publishDiffVisible).toBe(false)
    expect(mockInstallStart).not.toHaveBeenCalled()
    // 选了集群但编辑器为空：提示告警，不弹 diff
    vm.activeClusterId = 1
    vm.editorContent = ''
    vm.onPublishClick()
    await wrapper.vm.$nextTick()
    expect(vm.alertVisible).toBe(true)
    expect(vm.publishDiffVisible).toBe(false)
    expect(mockInstallStart).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('onPublishClick：listen 端口越界时不进入发布流程且提示端口非法（edge-env-port-validation）', async () => {
    const wrapper = await mountPage()
    const vm = wrapper.vm as any
    vm.activeClusterId = 1
    vm.allNodes = [{ id: 10, ip: '10.0.0.1', management_port: 9180, status: 1 }]
    vm.editorContent = [
      'deploy:',
      '  prefix: edge',
      '  http:',
      '    edge:',
      '      listen:',
      '        - addr: 0.0.0.0:99999',
      '    admin:',
      '      listen:',
      '        - addr: 0.0.0.0:16620',
    ].join('\n')
    vm.onPublishClick()
    await wrapper.vm.$nextTick()
    expect(vm.alertVisible).toBe(true)
    expect(vm.alertContent).toContain('端口非法')
    expect(vm.alertContent).toContain('1-65535')
    expect(vm.publishDiffVisible).toBe(false)
    expect(mockInstallStart).not.toHaveBeenCalled()
    // 合法内容不受影响（钉住不误伤）
    vm.alertVisible = false
    vm.editorContent = vm.editorContent.replace('99999', '16610')
    vm.onPublishClick()
    await wrapper.vm.$nextTick()
    expect(vm.publishDiffVisible).toBe(true)
    wrapper.unmount()
  })
})

// ── 组2：发布反馈与状态语义（P0-1 前端侧 / Q1 重试分流 / 2.5 无节点置灰） ──

describe('EdgeEnv.vue 发布 diff（LCS 引擎 + 摘要 + 基线说明）', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    installState.value = false
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') return Promise.resolve({ data: MOCK_CLUSTERS })
      if (url.startsWith('/clusters/1/nodes')) {
        return Promise.resolve({
          data: {
            items: [{ id: 10, ip: '10.0.0.1', management_port: 9180, status: 1 }],
          },
        })
      }
      return Promise.reject(new Error('unknown url: ' + url))
    })
  })

  /** 与其余用例同款的合法 edge.env 内容（过 validateFields） */
  const VALID =
    'deploy:\n  prefix: edge\n  http:\n    edge:\n      listen:\n        - addr: 0.0.0.0:9980\n    admin:\n      listen:\n        - addr: 0.0.0.0:9990\n'

  async function mountWithBaseline(baseline: string | null, editor: string) {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    const vm = wrapper.vm as any
    vm.activeClusterId = 1
    await vm.onClusterChange()
    await flushPromises()
    vm.selectedNodeId = 10
    if (baseline !== null) vm.contentSource = { label: '10.0.0.1', at: new Date().toISOString() }
    vm.savedContent = baseline ?? ''
    vm.editorContent = editor
    vm.onPublishClick()
    await flushPromises()
    return wrapper
  }

  it('diff 弹窗头部显示 +N −M 摘要与读取基线（7.3）', async () => {
    const changed = VALID.replace('prefix: edge\n', 'prefix: edge2\n')
    const wrapper = await mountWithBaseline(VALID, changed)
    const summary = wrapper.find('.ee-diff-summary')
    expect(summary.exists()).toBe(true)
    expect(summary.text()).toContain('+1 −1')
    expect(summary.text()).toContain('基线：10.0.0.1 的当前配置')
    wrapper.unmount()
  })

  it('从未读取（手输内容）：基线说明为「空（未读取节点配置）」，全部内容行计入 add', async () => {
    const editor = VALID + '# note one\n# note two\n'
    const wrapper = await mountWithBaseline(null, editor)
    const summary = wrapper.find('.ee-diff-summary')
    expect(summary.text()).toContain('基线：空（未读取节点配置）')
    const totalLines = editor.replace(/\n$/, '').split('\n').length
    expect(summary.text()).toContain(`+${totalLines} −0`)
    wrapper.unmount()
  })

  it('中间插一行只高亮该行，其后行不高亮（LCS 语义在组件层生效）', async () => {
    const inserted = VALID.replace('deploy:\n', 'deploy:\n# inserted mid\n')
    const wrapper = await mountWithBaseline(VALID, inserted)
    const changedRows = wrapper.findAll('.ee-diff-add, .ee-diff-del')
    expect(changedRows).toHaveLength(1)
    expect(changedRows[0].text()).toContain('# inserted mid')
    wrapper.unmount()
  })

  it('内容与基线一致：显示无变更提示且「继续选择节点」可用（7.4）', async () => {
    const wrapper = await mountWithBaseline(VALID, VALID)
    expect(wrapper.find('.ee-diff-empty').text()).toContain('与基线内容一致，无变更')
    const btn = wrapper.findAll('button').find((b) => b.text() === '继续选择节点')!
    expect(btn.attributes('disabled')).toBeUndefined()
    wrapper.unmount()
  })
})

describe('EdgeEnv.vue 发布反馈与状态语义', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    installState.value = false
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') return Promise.resolve({ data: MOCK_CLUSTERS })
      if (url.startsWith('/clusters/1/nodes')) {
        return Promise.resolve({
          data: {
            items: [
              { id: 10, ip: '10.0.0.1', management_port: 9180, status: 1 },
              { id: 11, ip: '10.0.0.2', management_port: 9180, status: 1 },
            ],
          },
        })
      }
      return Promise.reject(new Error('unknown url: ' + url))
    })
  })

  /** 挂载、选集群并启动一次部署（编辑内容与基线不同），返回捕获的 SSE handlers */
  async function startDeployWithDirty() {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    const vm = wrapper.vm as any
    vm.activeClusterId = 1
    await vm.onClusterChange()
    await flushPromises()
    vm.savedContent = 'old-baseline'
    vm.editorContent = 'new-content: 1'
    vm.selectedPublishNodeIds = [10, 11]
    void vm.executePublish()
    await flushPromises()
    const handlers = mockInstallStart.mock.calls.at(-1)![2]
    return { wrapper, handlers, vm }
  }

  const line = (e: Record<string, unknown>) => JSON.stringify(e)

  it('complete all_failed：error toast、不出现成功语义、diff 基线不被污染', async () => {
    const { wrapper, handlers, vm } = await startDeployWithDirty()
    handlers.onLine(line({ type: 'node_start', ip: '10.0.0.1', index: 1, total: 2, route: 'direct' }))
    handlers.onLine(line({ type: 'node_done', ip: '10.0.0.1', status: 'failed', error: '无法连接' }))
    handlers.onLine(line({ type: 'node_done', ip: '10.0.0.2', status: 'failed', error: '无法连接' }))
    handlers.onLine(line({ type: 'complete', status: 'all_failed', node_results: [] }))
    await flushPromises()
    expect(mockMessage.success).not.toHaveBeenCalled()
    expect(mockMessage.error).toHaveBeenCalledWith('发布失败，未产生新版本')
    expect(vm.savedContent).toBe('old-baseline')
    wrapper.unmount()
  })

  it('complete partial：warning toast、基线更新为已发布内容', async () => {
    const { wrapper, handlers, vm } = await startDeployWithDirty()
    handlers.onLine(
      line({
        type: 'complete',
        status: 'partial',
        version: 31,
        node_results: [
          { ip: '10.0.0.1', status: 'success' },
          { ip: '10.0.0.2', status: 'failed', error: '无法连接' },
        ],
      }),
    )
    await flushPromises()
    expect(mockMessage.success).not.toHaveBeenCalled()
    expect(mockMessage.warning).toHaveBeenCalledWith('发布完成，1 个节点失败，请查看失败原因')
    expect(vm.savedContent).toBe('new-content: 1')
    wrapper.unmount()
  })

  it('complete all_success：success toast', async () => {
    const { wrapper, handlers } = await startDeployWithDirty()
    handlers.onLine(line({ type: 'complete', status: 'all_success', version: 31, node_results: [] }))
    await flushPromises()
    expect(mockMessage.success).toHaveBeenCalledWith('发布完成')
    expect(mockMessage.error).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('node_done 带 warning → 节点卡黄标提示 reload 异常（仍为成功）', async () => {
    const { wrapper, handlers } = await startDeployWithDirty()
    handlers.onLine(line({ type: 'node_start', ip: '10.0.0.1', index: 1, total: 2, route: 'direct' }))
    handlers.onLine(
      line({
        type: 'node_done',
        ip: '10.0.0.1',
        status: 'success',
        route: 'direct',
        warning: '配置已写入且 init 通过，reload 异常——变更可能未完全生效，请检查节点日志',
      }),
    )
    await flushPromises()
    const warnEl = wrapper.find('.ee-node-warning')
    expect(warnEl.exists()).toBe(true)
    expect(warnEl.text()).toContain('reload 异常')
    wrapper.unmount()
  })

  it('complete 无 version 键（全部失败）→ error toast（以 version 键判定，不依赖 status 字面量）', async () => {
    const { wrapper, handlers, vm } = await startDeployWithDirty()
    handlers.onLine(line({ type: 'node_done', ip: '10.0.0.1', status: 'failed', error: 'x' }))
    handlers.onLine(line({ type: 'complete', status: 'all_failed', node_results: [] }))
    await flushPromises()
    expect(mockMessage.error).toHaveBeenCalledWith('发布失败，未产生新版本')
    expect(vm.savedContent).toBe('old-baseline')
    wrapper.unmount()
  })

  it('发布进行中进度弹窗禁止关闭，完成后可关', async () => {
    const { wrapper, vm } = await startDeployWithDirty()
    installState.value = true
    vm.closePublishProgress()
    expect(vm.publishProgressVisible).toBe(true)
    installState.value = false
    vm.closePublishProgress()
    expect(vm.publishProgressVisible).toBe(false)
    wrapper.unmount()
  })

  it('重试失败节点：不 dirty 跳过 diff 直达节点选择（预填失败且在线的节点）', async () => {
    const { wrapper, handlers, vm } = await startDeployWithDirty()
    handlers.onLine(
      line({
        type: 'complete',
        status: 'partial',
        version: 31,
        node_results: [
          { ip: '10.0.0.1', status: 'success' },
          { ip: '10.0.0.2', status: 'failed', error: '无法连接' },
        ],
      }),
    )
    await flushPromises()
    expect(vm.isDirty).toBe(false)
    vm.retryFailedNodes()
    expect(vm.publishProgressVisible).toBe(false)
    expect(vm.publishDiffVisible).toBe(false)
    expect(vm.publishNodeModalVisible).toBe(true)
    expect(vm.selectedPublishNodeIds).toEqual([11])
    wrapper.unmount()
  })

  it('重试失败节点：dirty 时先展示 diff，确认后带预填进节点选择', async () => {
    const { wrapper, handlers, vm } = await startDeployWithDirty()
    handlers.onLine(
      line({
        type: 'complete',
        status: 'partial',
        version: 31,
        node_results: [
          { ip: '10.0.0.1', status: 'success' },
          { ip: '10.0.0.2', status: 'failed', error: '无法连接' },
        ],
      }),
    )
    await flushPromises()
    vm.editorContent = 'new-content: 2'
    vm.retryFailedNodes()
    expect(vm.publishDiffVisible).toBe(true)
    expect(vm.publishNodeModalVisible).toBe(false)
    vm.onShowNodeSelection()
    expect(vm.publishDiffVisible).toBe(false)
    expect(vm.publishNodeModalVisible).toBe(true)
    expect(vm.selectedPublishNodeIds).toEqual([11])
    wrapper.unmount()
  })

  it('重试预填过滤已离线节点；手动发布重置预填', async () => {
    const { wrapper, handlers, vm } = await startDeployWithDirty()
    handlers.onLine(
      line({
        type: 'complete',
        status: 'partial',
        version: 31,
        node_results: [
          { ip: '10.0.0.1', status: 'success' },
          { ip: '10.0.0.2', status: 'failed', error: '无法连接' },
        ],
      }),
    )
    await flushPromises()
    // 10.0.0.1 变离线
    vm.allNodes[0].status = 0
    vm.retryFailedNodes()
    expect(vm.selectedPublishNodeIds).toEqual([11])
    // 手动发布路径重置预填 → 默认全选在线
    vm.publishNodeModalVisible = false
    vm.editorContent = 'new-content: 3'
    vm.onPublishClick()
    vm.onShowNodeSelection()
    expect(vm.selectedPublishNodeIds).toEqual([11])
    wrapper.unmount()
  })

  it('集群无节点时「发布」按钮置灰', async () => {
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') return Promise.resolve({ data: MOCK_CLUSTERS })
      if (url.startsWith('/clusters/2/nodes')) return Promise.resolve({ data: { items: [] } })
      return Promise.reject(new Error('unknown url: ' + url))
    })
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    const vm = wrapper.vm as any
    vm.activeClusterId = 2
    await vm.onClusterChange()
    await flushPromises()
    const publishBtn = wrapper.findAll('button').find((b) => b.text() === '发布')
    expect(publishBtn).toBeDefined()
    expect(publishBtn!.attributes('disabled')).toBeDefined()
    wrapper.unmount()
  })
})

// ── 组3：未发布内容保护（切集群确认 / 离开守卫 / URL 同步） ──

describe('EdgeEnv.vue 未发布内容保护与 URL 同步', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    installState.value = false
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') return Promise.resolve({ data: MOCK_CLUSTERS })
      if (url.startsWith('/clusters/1/nodes')) {
        return Promise.resolve({
          data: { items: [{ id: 10, ip: '10.0.0.1', management_port: 9180, status: 1 }] },
        })
      }
      if (url.startsWith('/clusters/2/nodes')) {
        return Promise.resolve({
          data: { items: [{ id: 20, ip: '10.0.1.1', management_port: 9180, status: 1 }] },
        })
      }
      return Promise.reject(new Error('unknown url: ' + url))
    })
  })

  /** 挂载、选集群 1，并使编辑器处于 dirty 态 */
  async function mountDirty() {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    const vm = wrapper.vm as any
    vm.activeClusterId = 1
    await vm.onClusterChange()
    await flushPromises()
    vm.savedContent = 'base'
    vm.editorContent = 'changed'
    return { wrapper, vm }
  }

  it('dirty 切集群弹确认，取消则不切换且内容保留', async () => {
    const { wrapper, vm } = await mountDirty()
    void vm.onASelectClusterChange(2)
    await wrapper.vm.$nextTick()
    expect(vm.confirmVisible).toBe(true)
    vm.onConfirmCancel()
    await flushPromises()
    expect(vm.activeClusterId).toBe(1)
    expect(vm.editorContent).toBe('changed')
    wrapper.unmount()
  })

  it('dirty 切集群确认后切换、内容清空、URL 同步 cluster_id', async () => {
    const { wrapper, vm } = await mountDirty()
    void vm.onASelectClusterChange(2)
    await wrapper.vm.$nextTick()
    vm.onConfirmOk()
    await flushPromises()
    expect(vm.activeClusterId).toBe(2)
    expect(vm.editorContent).toBe('')
    expect(mockRouterReplace).toHaveBeenCalledWith({
      query: expect.objectContaining({ cluster_id: '2' }),
    })
    wrapper.unmount()
  })

  it('不 dirty 切集群不弹确认直接切换', async () => {
    const { wrapper, vm } = await mountDirty()
    vm.editorContent = vm.savedContent
    void vm.onASelectClusterChange(2)
    await flushPromises()
    expect(vm.confirmVisible).toBe(false)
    expect(vm.activeClusterId).toBe(2)
    wrapper.unmount()
  })

  it('dirty 切节点弹确认，取消则节点与内容均不变（同款受控回滚）', async () => {
    const { wrapper, vm } = await mountDirty()
    expect(vm.selectedNodeId).toBe(10)
    void vm.onNodeSelectChange({ target: { value: String(20) } })
    await wrapper.vm.$nextTick()
    expect(vm.confirmVisible).toBe(true)
    vm.onConfirmCancel()
    await flushPromises()
    expect(vm.selectedNodeId).toBe(10)
    expect(vm.editorContent).toBe('changed')
    wrapper.unmount()
  })

  it('confirmLeaveIfDirty：dirty 走确认，取消=false、确认=true；干净直接放行', async () => {
    const { wrapper, vm } = await mountDirty()
    let p = vm.confirmLeaveIfDirty()
    await wrapper.vm.$nextTick()
    expect(vm.confirmVisible).toBe(true)
    vm.onConfirmCancel()
    await expect(p).resolves.toBe(false)
    p = vm.confirmLeaveIfDirty()
    await wrapper.vm.$nextTick()
    vm.onConfirmOk()
    await expect(p).resolves.toBe(true)
    vm.editorContent = vm.savedContent
    await expect(vm.confirmLeaveIfDirty()).resolves.toBe(true)
    wrapper.unmount()
  })

  it('handleBeforeUnload：dirty 或发布中 preventDefault；干净不拦', async () => {
    const { wrapper, vm } = await mountDirty()
    const e1 = { preventDefault: vi.fn(), returnValue: '' as string }
    vm.handleBeforeUnload(e1)
    expect(e1.preventDefault).toHaveBeenCalled()
    installState.value = true
    const e2 = { preventDefault: vi.fn(), returnValue: '' as string }
    vm.handleBeforeUnload(e2)
    expect(e2.preventDefault).toHaveBeenCalled()
    installState.value = false
    vm.editorContent = vm.savedContent
    const e3 = { preventDefault: vi.fn(), returnValue: '' as string }
    vm.handleBeforeUnload(e3)
    expect(e3.preventDefault).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('发布中 confirmLeaveIfDirty 直接拦截并提示，不弹确认框', async () => {
    const { wrapper, vm } = await mountDirty()
    installState.value = true
    await expect(vm.confirmLeaveIfDirty()).resolves.toBe(false)
    expect(vm.alertVisible).toBe(true)
    installState.value = false
    wrapper.unmount()
  })
})

// ── 组4：视觉层级与工具栏收纳（P2-1/2/5/8 + Q4） ──

describe('EdgeEnv.vue 工具栏收纳与空态指引', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    installState.value = false
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') return Promise.resolve({ data: MOCK_CLUSTERS })
      if (url.startsWith('/clusters/1/nodes')) {
        return Promise.resolve({
          data: { items: [{ id: 10, ip: '10.0.0.1', management_port: 9180, status: 1 }] },
        })
      }
      if (url.startsWith('/clusters/2/nodes')) return Promise.resolve({ data: { items: [] } })
      return Promise.reject(new Error('unknown url: ' + url))
    })
  })

  it('按钮层级：发布=唯一主色，版本管理=次级，读取入口位于选中节点卡内（页头无读取按钮）', async () => {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    const headerButtons = wrapper.findAll('.page-header button')
    expect(headerButtons.find((b) => b.text().includes('读取节点配置'))).toBeUndefined()
    const publishBtn = headerButtons.find((b) => b.text() === '发布')
    expect(publishBtn).toBeDefined()
    expect(publishBtn!.classes()).toContain('btn-primary')
    const versionBtn = headerButtons.find((b) => b.text() === '版本管理')
    expect(versionBtn).toBeDefined()
    // 页头非主操作一律 secondary（#90）：ghost 无边框，用户实测读成「按钮缺边框」
    expect(versionBtn!.classes()).toContain('btn-secondary')
    expect(versionBtn!.classes()).not.toContain('btn-ghost')
    wrapper.unmount()
  })

  it('集群选中、内容为空 → 独立空态卡（不渲染结构化表单或编辑器）；有内容后默认结构化，切 YAML 页签渲染编辑器', async () => {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    const vm = wrapper.vm as any
    vm.activeClusterId = 1
    await vm.onClusterChange()
    await flushPromises()
    expect(wrapper.find('.ee-empty-card').exists()).toBe(true)
    expect(wrapper.find('.mock-editor').exists()).toBe(false)
    const text = wrapper.text()
    expect(text).toContain('在左侧选择集群与节点')
    expect(text).toContain('在左侧选中节点后点击「读取配置」载入当前配置')
    expect(text).toContain('在常用配置或 YAML 原文中修改')
    const VALID =
      'deploy:\n  http:\n    edge:\n      listen:\n        - addr: 0.0.0.0:16610\n    admin:\n      listen:\n        - addr: 0.0.0.0:16620\n'
    vm.editorContent = VALID
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.ee-structured').exists()).toBe(true)
    expect(wrapper.find('.mock-editor').exists()).toBe(false)
    const yamlTab = wrapper.findAll('button').find((b) => b.text().includes('YAML 原文'))!
    expect(yamlTab).toBeDefined()
    await yamlTab.trigger('click')
    expect(wrapper.find('.mock-editor').exists()).toBe(true)
    expect(wrapper.find('.ee-structured').exists()).toBe(false)
    wrapper.unmount()
  })

  it('无节点空态含「请先在集群管理中为该集群添加节点」引导', async () => {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    const vm = wrapper.vm as any
    vm.activeClusterId = 2
    await vm.onClusterChange()
    await flushPromises()
    expect(wrapper.text()).toContain('请先在集群管理中为该集群添加节点')
    wrapper.unmount()
  })

  it('集群下拉为共享 ClusterSelect（搜索逻辑移入组件，页面注入 clusters）', async () => {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const ClusterSelect = (await import('@/components/ClusterSelect.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    const clusterSelect = wrapper.findComponent(ClusterSelect)
    expect(clusterSelect.exists()).toBe(true)
    // 注入全量集群（页负责加载，组件负责展示与搜索——搜索匹配逻辑由 ClusterSelect.test.ts 钉死）
    expect(clusterSelect.props('clusters').length).toBeGreaterThan(0)
    expect(clusterSelect.props('allowAll')).toBe(false)
    wrapper.unmount()
  })
})

// ── 组5：编辑器状态条 + 4.3 读取自动关/失败保留/关闭 title ──

describe('EdgeEnv.vue 读取自动关与状态条', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    installState.value = false
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') return Promise.resolve({ data: MOCK_CLUSTERS })
      if (url.startsWith('/clusters/1/nodes')) {
        return Promise.resolve({
          data: { items: [{ id: 10, ip: '10.0.0.1', management_port: 9180, status: 1 }] },
        })
      }
      return Promise.reject(new Error('unknown url: ' + url))
    })
  })

  async function startRead() {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    const vm = wrapper.vm as any
    vm.activeClusterId = 1
    await vm.onClusterChange()
    await flushPromises()
    vm.editorContent = ''
    void vm.startReadTemplate()
    await flushPromises()
    const onEvent = mockReadStream.mock.calls.at(-1)![2]
    return { wrapper, onEvent, vm }
  }

  it('读取失败：弹窗保留现场不自动关', async () => {
    const { wrapper, onEvent, vm } = await startRead()
    onEvent({ type: 'error', message: 'SSH 连接失败' })
    await flushPromises()
    expect(vm.readModalVisible).toBe(true)
    expect(mockMessage.success).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('读取中「关闭」按钮 title 注明「关闭将中止读取」', async () => {
    const { wrapper } = await startRead()
    const closeBtn = wrapper.find('.modal-overlay .modal-close')
    expect(closeBtn.attributes('title')).toBe('关闭将中止读取')
    wrapper.unmount()
  })

  it('状态条：读取成功 → 「内容来自 10.0.0.1」+「读取于」', async () => {
    const { wrapper, onEvent } = await startRead()
    onEvent({ type: 'content', content: 'deploy: {}' })
    await flushPromises()
    const text = wrapper.text()
    expect(text).toContain('内容来自 10.0.0.1')
    expect(text).toContain('读取于')
    wrapper.unmount()
  })

  it('状态条 dirty 徽章两态：修改出现、基线对齐消失', async () => {
    const { wrapper, onEvent, vm } = await startRead()
    onEvent({ type: 'content', content: 'deploy: {}' })
    await flushPromises()
    expect(wrapper.text()).not.toContain('未发布修改')
    vm.editorContent = 'deploy: {x: 1}'
    await wrapper.vm.$nextTick()
    expect(wrapper.text()).toContain('● 未发布修改')
    vm.savedContent = vm.editorContent
    await wrapper.vm.$nextTick()
    expect(wrapper.text()).not.toContain('未发布修改')
    wrapper.unmount()
  })

  it('手动输入（无来源）→ 「未读取，手动输入」', async () => {
    const { wrapper, vm } = await startRead()
    vm.editorContent = 'manual: 1'
    await wrapper.vm.$nextTick()
    expect(wrapper.text()).toContain('未读取，手动输入')
    wrapper.unmount()
  })

  it('切集群后状态条消失', async () => {
    const { wrapper, onEvent, vm } = await startRead()
    onEvent({ type: 'content', content: 'deploy: {}' })
    await flushPromises()
    expect(wrapper.text()).toContain('内容来自 10.0.0.1')
    vm.editorContent = vm.savedContent
    await vm.onClusterChange()
    await flushPromises()
    expect(wrapper.text()).not.toContain('内容来自 10.0.0.1')
    wrapper.unmount()
  })
})

describe('EdgeEnv 集群切换接线（bug fix 2026-11-12：值先于事件契约）', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') return Promise.resolve({ data: MOCK_CLUSTERS })
      if (url.startsWith('/clusters/1/nodes'))
        return Promise.resolve({ data: { items: [{ id: 10, ip: '10.0.0.1', management_port: 9180, status: 1 }] } })
      if (url.startsWith('/clusters/2/nodes'))
        return Promise.resolve({ data: { items: [{ id: 20, ip: '10.0.0.2', management_port: 9180, status: 1 }] } })
      return Promise.reject(new Error('unknown url: ' + url))
    })
  })

  async function mountPage() {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    return wrapper
  }

  /** 模拟 ClusterSelect 真实 emit 序列：值先于事件（组件契约，AGENTS #74 同款消费方路径） */
  async function pickCluster(wrapper: any, id: number) {
    const cs = wrapper.findComponent({ name: 'ClusterSelect' })
    expect(cs.exists()).toBe(true)
    await cs.vm.$emit('update:modelValue', id)
    await cs.vm.$emit('change', id)
    await flushPromises()
  }

  const nodesCalls = () => mockApiGet.mock.calls.filter(([u]) => String(u).includes('/nodes'))

  it('选集群必须触发节点加载（回归：去重守卫比较 v-model 已更新值导致恒早退）', async () => {
    const wrapper = await mountPage()
    expect(nodesCalls().length).toBe(0)
    await pickCluster(wrapper, 1)
    expect(nodesCalls().length).toBeGreaterThan(0)
    expect(wrapper.vm.nodes).toHaveLength(1)
    wrapper.unmount()
  })

  it('切换到另一集群：加载新集群节点', async () => {
    const wrapper = await mountPage()
    await pickCluster(wrapper, 1)
    await pickCluster(wrapper, 2)
    expect((wrapper.vm.nodes as any[])[0].id).toBe(20)
    wrapper.unmount()
  })

  it('dirty 状态取消切换：v-model 显式回弹到已加载集群，且不发新集群请求', async () => {
    const wrapper = await mountPage()
    await pickCluster(wrapper, 1)
    ;(wrapper.vm as any).editorContent = '未保存内容'
    expect((wrapper.vm as any).isDirty).toBe(true)
    await pickCluster(wrapper, 2)
    // 确认弹窗出现 → 取消
    expect((wrapper.vm as any).confirmVisible).toBe(true)
    ;(wrapper.vm as any).onConfirmCancel()
    await flushPromises()
    expect((wrapper.vm as any).activeClusterId).toBe(1)
    expect((wrapper.vm as any).nodes[0].id).toBe(10)
    expect(nodesCalls().filter(([u]) => String(u).includes('/clusters/2/nodes')).length).toBe(0)
    wrapper.unmount()
  })

  it('dirty 状态确认切换：正常加载新集群', async () => {
    const wrapper = await mountPage()
    await pickCluster(wrapper, 1)
    ;(wrapper.vm as any).editorContent = '未保存内容'
    await pickCluster(wrapper, 2)
    expect((wrapper.vm as any).confirmVisible).toBe(true)
    ;(wrapper.vm as any).onConfirmOk()
    await flushPromises()
    expect((wrapper.vm as any).activeClusterId).toBe(2)
    expect((wrapper.vm as any).nodes[0].id).toBe(20)
    wrapper.unmount()
  })
})

describe('EdgeEnv 集群切换模式统一（源码守卫：与全站直接重载同构，防 #76 模式回潮）', () => {
  it('ClusterSelect 必须为 :value 受控（显示值=已加载集群），禁止 v-model + 去重守卫', async () => {
    const { readFileSync } = await import('node:fs')
    const { resolve } = await import('node:path')
    const source = readFileSync(resolve(process.cwd(), 'src/views/EdgeEnv.vue'), 'utf-8')
    const tagStart = source.indexOf('<ClusterSelect')
    const tagEnd = source.indexOf('/>', tagStart)
    const tag = source.slice(tagStart, tagEnd)
    // 值先于事件契约（AGENTS #76）：v-model 会让 @change 读到已更新值，去重守卫恒真吞掉加载
    expect(tag, 'EdgeEnv 的 ClusterSelect 禁止 v-model 绑定（回滚靠 :model-value 受控显示）').not.toContain('v-model')
    expect(tag, '显示值必须经声明 prop 绑 activeClusterId（:value 会落 attrs 透传、占位符消失）').toContain(
      ':model-value="activeClusterId"',
    )
    expect(tag).toContain('@change="onASelectClusterChange"')
    // 处理器内禁止对 picked 值做去重早退（antd change 只在值真变时发出，与全站直接重载同构）
    const fn = source.slice(
      source.indexOf('async function onASelectClusterChange'),
      source.indexOf('const editorContent'),
    )
    expect(fn, '禁止对 picked 值做去重早退（与全站直接重载同构）').not.toMatch(/if \(next === .+?\) return/)
  })
})

describe('EdgeEnv 集群下拉占位（bug fix 2026-11-12）', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') return Promise.resolve({ data: MOCK_CLUSTERS })
      return Promise.reject(new Error('unknown url: ' + url))
    })
  })

  it('初始态 modelValue 必须走声明 prop（:model-value）：内部 a-select value=undefined 才显示「请选择集群」占位', async () => {
    // :value 绑定的是未声明 prop → 落 attrs 透传给内部 a-select 的 value='' → 空选中项、占位符消失
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    const cs = wrapper.findComponent({ name: 'ClusterSelect' })
    expect(cs.exists()).toBe(true)
    const innerSelect = cs.findComponent(aSelectComps.ASelect)
    expect(innerSelect.props('value'), 'value 必须是 undefined（占位语义），而非空串透传').toBeUndefined()
    expect(innerSelect.props('placeholder')).toBe('请选择集群')
    wrapper.unmount()
  })
})

// ── edge-env-workbench-redesign：A+B 工作台（选项 1 节点栏） ──

describe('EdgeEnv.vue A+B 工作台', () => {
  const SAMPLE = `# 顶部注释
deploy:
  prefix: edge
  path: /work/a
  http:
    edge:
      listen:
        - addr: 0.0.0.0:16610
        - addr: 0.0.0.0:50000
          ssl: true   # HTTPS 端口
    admin:
      listen:
        - addr: 0.0.0.0:16620
      client_max_body_size: 16m   # 管理面上限
  stream:
    edge:
      listen:
        - addr: 0.0.0.0:53
          udp: true
        - addr: 0.0.0.0:8880
ex_plugins:
  plugin_demo: false
  gmssl: true  # 国密
ex_stream_plugins:
  plugin_demo: false
  dns_upstream: true
  dns_upstream-ww: true
unknown_section:
  keep: me
# 尾部注释
`

  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    installState.value = false
    const features = useFeaturesStore()
    features.limits = { static_zip_max_mb: 132 }
    features.loaded = true
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') return Promise.resolve({ data: MOCK_CLUSTERS })
      if (url.startsWith('/clusters/1/nodes')) {
        return Promise.resolve({
          data: {
            items: [
              { id: 10, ip: '10.0.0.1', management_port: 9180, status: 1, edge_path: '/work/a' },
              { id: 11, ip: '10.0.0.2', management_port: 9180, status: 1, edge_path: '/work/b' },
              { id: 12, ip: '10.0.0.3', management_port: 9180, status: 0, edge_path: '/work/c' },
            ],
          },
        })
      }
      return Promise.reject(new Error('unknown url: ' + url))
    })
  })

  async function mountWithNodes() {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    const vm = wrapper.vm as any
    vm.activeClusterId = 1
    await vm.onClusterChange()
    await flushPromises()
    return { wrapper, vm }
  }

  it('左侧节点栏：节点卡片显示 IP:端口、在线/离线与路径；无版本/同步徽标', async () => {
    const { wrapper } = await mountWithNodes()
    const cards = wrapper.findAll('.ee-node-card')
    expect(cards.length).toBe(3)
    expect(cards[0].text()).toContain('10.0.0.1:9180')
    expect(cards[0].text()).toContain('在线')
    expect(cards[0].text()).toContain('/work/a')
    expect(cards[2].classes()).toContain('offline')
    expect(cards[2].text()).toContain('离线')
    expect(cards[2].text()).toContain('/work/c')
    const text = wrapper.text()
    expect(text).not.toContain('已同步')
    expect(text).not.toContain('配置落后')
    expect(text).not.toContain('本会话读取')
    // 选中节点卡内显示显式读取按钮，仅选中项有
    expect(wrapper.findAll('.ee-node-read').length).toBe(1)
    expect(cards[0].find('.ee-node-read').exists()).toBe(true)
    // 点击节点卡内的选择按钮切换选中态
    await cards[1].find('.ee-node-select').trigger('click')
    await flushPromises()
    expect((wrapper.vm as any).selectedNodeId).toBe(11)
    expect(wrapper.findAll('.ee-node-card')[1].classes()).toContain('active')
    expect(wrapper.findAll('.ee-node-read').length).toBe(1)
    expect(wrapper.findAll('.ee-node-card')[1].find('.ee-node-read').exists()).toBe(true)
    wrapper.unmount()
  })

  it('离线节点点击读取：提示且不发起读取 SSE', async () => {
    const { wrapper, vm } = await mountWithNodes()
    await wrapper.findAll('.ee-node-select')[2].trigger('click')
    await flushPromises()
    expect(vm.selectedNodeId).toBe(12)
    const readBtn = wrapper.find('.ee-node-card.active .ee-node-read')
    expect(readBtn.exists()).toBe(true)
    expect(readBtn.text()).toContain('读取配置')
    await readBtn.trigger('click')
    await flushPromises()
    expect(mockReadStream).not.toHaveBeenCalled()
    expect(mockMessage.warning).toHaveBeenCalledWith(expect.stringContaining('离线'))
    wrapper.unmount()
  })

  it('读取成功后节点卡片显示本会话读取时间（HH:mm:ss），来源状态条同步；切集群清空记录', async () => {
    const { wrapper, vm } = await mountWithNodes()
    void vm.startReadTemplate()
    await flushPromises()
    const onEvent = mockReadStream.mock.calls.at(-1)![2]
    onEvent({ type: 'content', content: SAMPLE })
    await flushPromises()
    const cards = wrapper.findAll('.ee-node-card')
    expect(cards[0].text()).toMatch(/本会话读取 \d{2}:\d{2}:\d{2}/)
    expect(cards[1].text()).not.toContain('本会话读取')
    expect(cards[2].text()).not.toContain('本会话读取')
    expect(wrapper.text()).toContain('内容来自 10.0.0.1')
    // 再读取第二个节点，两个节点各自保留时间
    await cards[1].find('.ee-node-select').trigger('click')
    await flushPromises()
    void vm.startReadTemplate()
    await flushPromises()
    const onEvent2 = mockReadStream.mock.calls.at(-1)![2]
    onEvent2({ type: 'content', content: SAMPLE })
    await flushPromises()
    const cards2 = wrapper.findAll('.ee-node-card')
    expect(cards2[0].text()).toMatch(/本会话读取 \d{2}:\d{2}:\d{2}/)
    expect(cards2[1].text()).toMatch(/本会话读取 \d{2}:\d{2}:\d{2}/)
    // 切集群清空本会话记录
    vm.activeClusterId = 2
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') return Promise.resolve({ data: MOCK_CLUSTERS })
      if (url.startsWith('/clusters/2/nodes')) return Promise.resolve({ data: { items: [] } })
      return Promise.reject(new Error('unknown url: ' + url))
    })
    await vm.onClusterChange()
    await flushPromises()
    expect(wrapper.text()).not.toContain('本会话读取')
    wrapper.unmount()
  })

  it('有内容默认结构化页签：展示监听/上限/插件并支持增删、切换 SSL/UDP、插件开关', async () => {
    const { wrapper, vm } = await mountWithNodes()
    vm.editorContent = SAMPLE
    vm.savedContent = SAMPLE
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.ee-structured').exists()).toBe(true)
    expect(wrapper.find('.mock-editor').exists()).toBe(false)
    expect(wrapper.findAll('.ee-listen-row').length).toBe(5)
    const firstInput = wrapper.find('input[data-target="httpEdge"][data-index="0"]').element as HTMLInputElement
    expect(firstInput.value).toBe('0.0.0.0:16610')
    expect(wrapper.text()).toContain('HTTPS')
    expect(wrapper.text()).toContain('UDP')
    // 添加与删除监听
    await wrapper.find('[data-add-listen="httpEdge"]').trigger('click')
    expect(vm.editorContent).toContain('- addr: 0.0.0.0:8080')
    expect(wrapper.findAll('.ee-listen-row').length).toBe(6)
    const removeNew = wrapper
      .findAll('button.ee-remove-listen')
      .find(
        (b) =>
          (b.element as HTMLElement).dataset.target === 'httpEdge' && (b.element as HTMLElement).dataset.index === '2',
      )!
    expect(removeNew).toBeDefined()
    await removeNew.trigger('click')
    expect(vm.editorContent).not.toContain('0.0.0.0:8080')
    expect(wrapper.findAll('.ee-listen-row').length).toBe(5)
    // 切换 SSL 开关
    const sslInput = wrapper.find('input.ee-flag-input[data-target="httpEdge"][data-index="1"]')
    await sslInput.setValue(false)
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('ssl: false   # HTTPS 端口')
    // 切换插件开关
    const gmsslSwitch = wrapper.find('.ee-plugin-switch[data-plugin-group="ex_plugins"][data-plugin-name="gmssl"]')
    expect(gmsslSwitch.exists()).toBe(true)
    await gmsslSwitch.setValue(false)
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('gmssl: false  # 国密')
    wrapper.unmount()
  })

  it('上传上限就地提示与按平台对齐：警示条/检查项/上限胶囊联动', async () => {
    const { wrapper, vm } = await mountWithNodes()
    vm.editorContent = SAMPLE
    vm.savedContent = SAMPLE
    await wrapper.vm.$nextTick()
    expect(wrapper.find('[data-test="edge-limit-hint"]').exists()).toBe(true)
    expect(wrapper.find('[data-check="limit"]').classes()).toContain('warn')
    expect(wrapper.find('[data-check="yaml"]').classes()).toContain('ok')
    expect(wrapper.find('[data-check="required"]').classes()).toContain('ok')
    expect(wrapper.find('[data-check="ports"]').classes()).toContain('ok')
    const alignBtn = wrapper.find('.ee-align-limit')
    expect(alignBtn.exists()).toBe(true)
    expect(alignBtn.text()).toContain('132m')
    await alignBtn.trigger('click')
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('client_max_body_size: 132m   # 管理面上限')
    expect(wrapper.find('[data-test="edge-limit-hint"]').exists()).toBe(false)
    expect(wrapper.find('.ee-align-limit').exists()).toBe(false)
    expect(wrapper.find('[data-check="limit"]').classes()).toContain('ok')
    const chip = wrapper.find('[data-test="edge-limit-chip"]')
    expect(chip.exists()).toBe(true)
    expect(chip.classes()).toContain('ok')
    expect(chip.text()).toBe('上限 132MB / 平台 132MB')
    // 手动修改上限同步
    const limitInput = wrapper.find('.ee-limit-input')
    await limitInput.setValue('12m').catch(() => {})
    await limitInput.trigger('change')
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('client_max_body_size: 12m')
    expect(wrapper.find('[data-test="edge-limit-hint"]').exists()).toBe(true)
    wrapper.unmount()
  })

  it('结构化解析失败回落：保留原文并引导前往 YAML 原文', async () => {
    const { wrapper, vm } = await mountWithNodes()
    vm.editorContent = 'deploy: {}'
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.ee-struct-fallback').exists()).toBe(true)
    expect(wrapper.find('.ee-structured').exists()).toBe(false)
    await wrapper.find('.ee-goto-yaml').trigger('click')
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.mock-editor').exists()).toBe(true)
    expect(vm.editorContent).toBe('deploy: {}')
    wrapper.unmount()
  })

  it('右侧检查器：配置摘要、变更摘要、快速定位高亮与文件信息', async () => {
    const { wrapper, vm } = await mountWithNodes()
    vm.editorContent = SAMPLE
    vm.savedContent = SAMPLE
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.ee-inspector').exists()).toBe(true)
    expect(wrapper.find('.ee-sum-item[data-section="http"]').text()).toContain('2 项')
    expect(wrapper.find('.ee-sum-item[data-section="stream"]').text()).toContain('2 项')
    expect(wrapper.find('.ee-sum-item[data-section="plugins"]').text()).toContain('3 / 5')
    expect(wrapper.find('[data-test="edge-change-summary"]').text()).toContain('+0')
    expect(wrapper.find('.ee-file-info').text()).toContain('/work/a/edge.env')
    expect(wrapper.find('.ee-file-info').text()).toContain('10.0.0.1')
    // 变更摘要随编辑更新
    vm.editorContent = SAMPLE.replace('0.0.0.0:16610', '0.0.0.0:16611')
    await wrapper.vm.$nextTick()
    const summary = wrapper.find('[data-test="edge-change-summary"]').text()
    expect(summary).toContain('+1')
    expect(summary).toContain('−1')
    // 点击摘要条目切到结构化并高亮对应区块
    await wrapper.find('.ee-sum-item[data-section="stream"]').trigger('click')
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.ee-section[data-section="stream"]').classes()).toContain('ee-section-flash')
    wrapper.unmount()
  })

  // ── 大类卡与节折叠（edge-env-section-collapse：方案1 折叠按钮 + 大类卡定稿）──
  it('大类卡解剖：节内容全部包在卡体内、节头带折叠箭头，进页默认全展开', async () => {
    const { wrapper, vm } = await mountWithNodes()
    vm.editorContent = SAMPLE
    vm.savedContent = SAMPLE
    await wrapper.vm.$nextTick()
    const sec = wrapper.find('.ee-section[data-section="http"]')
    expect(sec.find('.ee-section-body').exists()).toBe(true)
    // 卡体包住全部小节（管理面监听、上传上限、include 都在卡内，不再漂浮在节外）
    expect(
      sec
        .findAll('.ee-section-body .ee-subhead')
        .map((s) => s.text())
        .join(' '),
    ).toContain('管理面监听')
    expect(sec.find('.ee-section-body .ee-limit-row').exists()).toBe(true)
    expect(sec.find('.ee-section-body [data-add-listen="httpAdmin"]').exists()).toBe(true)
    // 折叠箭头在卡片头标题上；默认未折叠
    expect(sec.find('.ee-section-head .ee-chev').exists()).toBe(true)
    expect(sec.classes()).not.toContain('collapsed')
    expect(wrapper.findAll('.ee-section.collapsed').length).toBe(0)
    wrapper.unmount()
  })

  it('节头点击折叠/再展开；折叠是纯呈现层——不写 editorContent、不产生未发布修改', async () => {
    const { wrapper, vm } = await mountWithNodes()
    vm.editorContent = SAMPLE
    vm.savedContent = SAMPLE
    await wrapper.vm.$nextTick()
    const sec = wrapper.find('.ee-section[data-section="http"]')
    await sec.find('.ee-section-head').trigger('click')
    expect(sec.classes()).toContain('collapsed')
    await sec.find('.ee-section-head').trigger('click')
    expect(sec.classes()).not.toContain('collapsed')
    expect(vm.editorContent).toBe(SAMPLE)
    expect(wrapper.find('[data-test="edge-change-summary"]').text()).toContain('+0')
    wrapper.unmount()
  })

  it('全部收起/展开：单颗上下文按钮，文案随状态切换，五个大类同步', async () => {
    const { wrapper, vm } = await mountWithNodes()
    vm.editorContent = SAMPLE
    vm.savedContent = SAMPLE
    await wrapper.vm.$nextTick()
    const btn = wrapper.find('[data-test="edge-collapse-all"]')
    expect(btn.exists()).toBe(true)
    expect(btn.text()).toBe('全部收起')
    await btn.trigger('click')
    expect(wrapper.findAll('.ee-section.collapsed').length).toBe(5)
    expect(wrapper.find('[data-test="edge-collapse-all"]').text()).toBe('全部展开')
    await wrapper.find('[data-test="edge-collapse-all"]').trigger('click')
    expect(wrapper.findAll('.ee-section.collapsed').length).toBe(0)
    expect(wrapper.find('[data-test="edge-collapse-all"]').text()).toBe('全部收起')
    wrapper.unmount()
  })

  it('右侧摘要定位联动：已折叠的目标节自动展开并闪烁高亮', async () => {
    const { wrapper, vm } = await mountWithNodes()
    vm.editorContent = SAMPLE
    vm.savedContent = SAMPLE
    await wrapper.vm.$nextTick()
    const sec = wrapper.find('.ee-section[data-section="stream"]')
    await sec.find('.ee-section-head').trigger('click')
    expect(sec.classes()).toContain('collapsed')
    await wrapper.find('.ee-sum-item[data-section="stream"]').trigger('click')
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.ee-section[data-section="stream"]').classes()).not.toContain('collapsed')
    expect(wrapper.find('.ee-section[data-section="stream"]').classes()).toContain('ee-section-flash')
    wrapper.unmount()
  })

  it('未加载内容 / YAML 页签 / 专家模式不显示「全部收起」按钮', async () => {
    const { wrapper, vm } = await mountWithNodes()
    await wrapper.vm.$nextTick()
    expect(wrapper.find('[data-test="edge-collapse-all"]').exists()).toBe(false)
    vm.editorContent = SAMPLE
    vm.savedContent = SAMPLE
    await wrapper.vm.$nextTick()
    expect(wrapper.find('[data-test="edge-collapse-all"]').exists()).toBe(true)
    vm.activeTab = 'yaml'
    await wrapper.vm.$nextTick()
    expect(wrapper.find('[data-test="edge-collapse-all"]').exists()).toBe(false)
    wrapper.unmount()
    // 专家模式（expert 页复用同组件）：折叠按钮不出现，由专家页自带工具条承担
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const expertWrapper = mount(EdgeEnv, { ...mountGlobal, props: { expert: true } })
    await flushPromises()
    const evm = expertWrapper.vm as any
    evm.editorContent = SAMPLE
    await expertWrapper.vm.$nextTick()
    expect(expertWrapper.find('[data-test="edge-collapse-all"]').exists()).toBe(false)
    expertWrapper.unmount()
  })
})

describe('EdgeEnv.vue 日志轮转与受信地址设置', () => {
  const EXTRA_SAMPLE = `deploy:
  prefix: edge
  http:
    edge:
      listen:
        - addr: 0.0.0.0:16610
    admin:
      listen:
        - addr: 0.0.0.0:16620
  stream:
    edge:
      listen:
        - addr: 0.0.0.0:8880
ex_plugins:
  gmssl: true
ex_stream_plugins:
  dns_upstream: true
plugin_attr:
  log_rotate:
    interval: 1h
    rotate: 6
    compress: true
    compress_delay: true
    logs:
      logs/process.log:
        interval: 1d
        rotate: 30
  other_plugin:
    keep: me
edge:
  trusted:
    addrs:
      - 0.0.0.0/0
      - 10.0.0.0/8
`

  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    installState.value = false
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') return Promise.resolve({ data: MOCK_CLUSTERS })
      if (url.startsWith('/clusters/1/nodes'))
        return Promise.resolve({
          data: { items: [{ id: 10, ip: '10.0.0.1', management_port: 9180, status: 1, edge_path: '/work/a' }] },
        })
      return Promise.reject(new Error('unknown url: ' + url))
    })
  })

  async function mountWith(content: string) {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    const vm = wrapper.vm as any
    vm.activeClusterId = 1
    await vm.onClusterChange()
    await flushPromises()
    vm.editorContent = content
    vm.savedContent = content
    await wrapper.vm.$nextTick()
    return { wrapper, vm }
  }

  it('展示并编辑 log_rotate 全局字段、开关与按日志覆盖', async () => {
    const { wrapper, vm } = await mountWith(EXTRA_SAMPLE)
    expect(wrapper.find('.ee-section[data-section="logrotate"]').exists()).toBe(true)
    expect(wrapper.find('.ee-section[data-section="trusted"]').exists()).toBe(true)
    const intervalInput = wrapper.find('.ee-logrotate-interval')
    expect((intervalInput.element as HTMLInputElement).value).toBe('1h')
    await intervalInput.setValue('6h')
    await intervalInput.trigger('change')
    expect(vm.editorContent).toContain('    interval: 6h\n')
    await wrapper.find('.ee-logrotate-rotate').setValue('12')
    await wrapper.find('.ee-logrotate-rotate').trigger('change')
    expect(vm.editorContent).toContain('    rotate: 12\n')
    await wrapper.find('.ee-logrotate-compress').setValue(false)
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('    compress: false\n')
    await wrapper.find('.ee-logrotate-compress-delay').setValue(false)
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('    compress_delay: false\n')
    // 按日志覆盖
    expect(wrapper.findAll('.ee-log-path-input').length).toBe(1)
    await wrapper.find('.ee-log-interval-input').setValue('2h')
    await wrapper.find('.ee-log-interval-input').trigger('change')
    expect(vm.editorContent).toContain('      logs/process.log:\n        interval: 2h')
    await wrapper.find('.ee-log-rotate-input').setValue('7')
    await wrapper.find('.ee-log-rotate-input').trigger('change')
    expect(vm.editorContent).toContain('        rotate: 7\n')
    await wrapper.find('.ee-add-logrotate-log').trigger('click')
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('logs/app.log')
    expect(wrapper.findAll('.ee-log-path-input').length).toBe(2)
    // 改名路径
    const pathInputs = wrapper.findAll('.ee-log-path-input')
    await pathInputs[1].setValue('logs/error.log')
    await pathInputs[1].trigger('change')
    expect(vm.editorContent).toContain('logs/error.log')
    expect(vm.editorContent).not.toContain('logs/app.log')
    // 删除覆盖项
    const removeBtn = wrapper.findAll('.ee-remove-logrotate-log')[1]
    await removeBtn.trigger('click')
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).not.toContain('logs/error.log')
    expect(wrapper.findAll('.ee-log-path-input').length).toBe(1)
    // 其他配置保留
    expect(vm.editorContent).toContain('other_plugin:\n    keep: me')
  })

  it('受信地址展示、修改、添加、删除', async () => {
    const { wrapper, vm } = await mountWith(EXTRA_SAMPLE)
    const inputs = wrapper.findAll('.ee-trusted-input')
    expect(inputs.length).toBe(2)
    expect((inputs[0].element as HTMLInputElement).value).toBe('0.0.0.0/0')
    await inputs[1].setValue('192.168.0.0/16')
    await inputs[1].trigger('change')
    expect(vm.editorContent).toContain('      - 192.168.0.0/16')
    await wrapper.find('.ee-add-trusted').trigger('click')
    await wrapper.vm.$nextTick()
    expect(wrapper.findAll('.ee-trusted-input').length).toBe(3)
    expect(vm.editorContent).toContain('      - 127.0.0.1/32')
    await wrapper.findAll('.ee-remove-trusted')[2].trigger('click')
    await wrapper.vm.$nextTick()
    expect(wrapper.findAll('.ee-trusted-input').length).toBe(2)
    expect(vm.editorContent).not.toContain('127.0.0.1/32')
  })

  it('HTTP 自定义 include 展示、修改、添加、删除并保留注释/其他字段', async () => {
    const content = `deploy:
  prefix: edge
  http:
    edge:
      listen:
        - addr: 0.0.0.0:16610
    admin:
      listen:
        - addr: 0.0.0.0:16620
    custom:  # 自定义配置
      include:
        - site/nginx_server_81XX.conf
        - site/nginx_server_81XX.conf-2  # 第二份
      other_custom: keep
unknown_top: keep
`
    const { wrapper, vm } = await mountWith(content)
    const inputs = wrapper.findAll('.ee-custom-include-input')
    expect(inputs.length).toBe(2)
    expect((inputs[1].element as HTMLInputElement).value).toBe('site/nginx_server_81XX.conf-2')
    await inputs[0].setValue('site/a.conf')
    await inputs[0].trigger('change')
    expect(vm.editorContent).toContain('        - site/a.conf')
    expect(vm.editorContent).toContain('site/nginx_server_81XX.conf-2  # 第二份')
    expect(vm.editorContent).toContain('other_custom: keep')
    expect(vm.editorContent).toContain('  custom:  # 自定义配置')
    await wrapper.find('.ee-add-custom-include').trigger('click')
    await wrapper.vm.$nextTick()
    expect(wrapper.findAll('.ee-custom-include-input').length).toBe(3)
    expect(vm.editorContent).toContain('site/custom.conf')
    await wrapper.findAll('.ee-remove-custom-include')[2].trigger('click')
    await wrapper.vm.$nextTick()
    expect(wrapper.findAll('.ee-custom-include-input').length).toBe(2)
    expect(vm.editorContent).not.toContain('site/custom.conf')
  })

  it('插件开关：改名、删除、新增插件（含缺失分组创建、校验与取消）', async () => {
    const PLUGIN_SAMPLE = `deploy:
  prefix: edge
  http:
    edge:
      listen:
        - addr: 0.0.0.0:16610
    admin:
      listen:
        - addr: 0.0.0.0:16620
ex_plugins:
  plugin_demo: false  # 骨架插件
  custom_obj:
    enable: true
    priority: 2000
  custom_num: 1999   # 数字优先级
ex_stream_plugins:
  log_process: true
`
    const { wrapper, vm } = await mountWith(PLUGIN_SAMPLE)
    // 改名：保留值与注释
    const nameInputs = wrapper.findAll('.ee-plugin-name-input')
    expect(nameInputs.length).toBe(4)
    await nameInputs[0].setValue('plugin_demo-test1')
    await nameInputs[0].trigger('change')
    expect(vm.editorContent).toContain('  plugin_demo-test1: false  # 骨架插件')
    expect(vm.editorContent).not.toMatch(/^ {2}plugin_demo:/m)
    // 重名/非法改名被拒绝并恢复
    const firstAgain = wrapper.find('.ee-plugin-name-input[data-plugin-old-name="plugin_demo-test1"]')
    await firstAgain.setValue('custom_num')
    await firstAgain.trigger('change')
    expect(vm.editorContent).toContain('  plugin_demo-test1: false  # 骨架插件')
    expect(
      (wrapper.find('.ee-plugin-name-input[data-plugin-old-name="plugin_demo-test1"]').element as HTMLInputElement)
        .value,
    ).toBe('plugin_demo-test1')
    // 删除数字优先级项
    await wrapper
      .find('.ee-remove-plugin[data-plugin-group="ex_plugins"][data-plugin-name="custom_num"]')
      .trigger('click')
    expect(vm.editorContent).not.toContain('custom_num')
    expect(vm.editorContent).toContain('  custom_obj:\n    enable: true\n    priority: 2000')
    // 新增：输入插件名并按 Enter
    await wrapper.find('.ee-add-plugin[data-plugin-group="ex_plugins"]').trigger('click')
    await wrapper.vm.$nextTick()
    const pending = wrapper.find('.ee-plugin-pending-input')
    expect(pending.exists()).toBe(true)
    await pending.setValue('gmssl')
    await pending.trigger('keydown', { key: 'Enter' })
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('  gmssl: true')
    expect(wrapper.find('.ee-plugin-pending-input').exists()).toBe(false)
    // 新增：缺失 ex_stream_plugins? 已有；改用删除最后一项后分组消失再加回
    await wrapper
      .find('.ee-remove-plugin[data-plugin-group="ex_stream_plugins"][data-plugin-name="log_process"]')
      .trigger('click')
    expect(vm.editorContent).not.toContain('ex_stream_plugins:')
    await wrapper.find('.ee-add-plugin[data-plugin-group="ex_stream_plugins"]').trigger('click')
    await wrapper.vm.$nextTick()
    const pending2 = wrapper.find('.ee-plugin-pending-input')
    await pending2.setValue('dns_upstream')
    await pending2.trigger('keydown', { key: 'Enter' })
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('ex_stream_plugins:')
    expect(vm.editorContent).toContain('  dns_upstream: true')
    // 非法名不写入并保持待确认；Esc 取消
    await wrapper.find('.ee-add-plugin[data-plugin-group="ex_plugins"]').trigger('click')
    await wrapper.vm.$nextTick()
    const bad = wrapper.find('.ee-plugin-pending-input')
    await bad.setValue('bad name!')
    await bad.trigger('keydown', { key: 'Enter' })
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.ee-plugin-pending-error').text().length).toBeGreaterThan(0)
    expect(vm.editorContent).not.toContain('bad name')
    await wrapper.find('.ee-plugin-pending-input').trigger('keydown', { key: 'Escape' })
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.ee-plugin-pending-input').exists()).toBe(false)
  })

  it('未配置 log_rotate / trusted / custom include 时提供启用与添加入口', async () => {
    const base =
      'deploy:\n  http:\n    edge:\n      listen:\n        - addr: 0.0.0.0:16610\n    admin:\n      listen:\n        - addr: 0.0.0.0:16620\n'
    const { wrapper, vm } = await mountWith(base)
    const enableBtn = wrapper.find('.ee-enable-logrotate')
    expect(enableBtn.exists()).toBe(true)
    await enableBtn.trigger('click')
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('plugin_attr:\n  log_rotate:\n    enable: true\n    interval: 1h')
    expect(wrapper.find('.ee-logrotate-interval').exists()).toBe(true)
    expect(wrapper.findAll('.ee-trusted-input').length).toBe(0)
    await wrapper.find('.ee-add-trusted').trigger('click')
    await wrapper.vm.$nextTick()
    expect(wrapper.findAll('.ee-trusted-input').length).toBe(1)
    expect(vm.editorContent).toContain('edge:\n  trusted:\n    addrs:\n      - 127.0.0.1/32')
    expect(wrapper.findAll('.ee-custom-include-input').length).toBe(0)
    await wrapper.find('.ee-add-custom-include').trigger('click')
    await wrapper.vm.$nextTick()
    expect(wrapper.findAll('.ee-custom-include-input').length).toBe(1)
    expect(vm.editorContent).toContain('site/custom.conf')
    expect(vm.editorContent).toContain('custom:')
  })
})

describe('EdgeEnv.vue 专家页（独立页面）与普通页补全', () => {
  const EXPERT_SAMPLE = `# 顶部注释
deploy:
  prefix: edge
  worksite: edge_app
  http:
    edge:
      listen:
        - addr: 0.0.0.0:16610
        - addr: 0.0.0.0:50000
          ssl: true
    admin:
      listen:
        - addr: 0.0.0.0:16620
      client_max_body_size: 16m
  stream:
    edge:
      listen:
        - addr: 0.0.0.0:8880
ex_plugins:
  gmssl: true
  plugin_demo: 1234
ex_stream_plugins:
  dns_upstream: true
plugin_attr:
  log_rotate:
    enable: true
    interval: 1h
    rotate: 6
    compress: true
    compress_delay: true
    logs:
      logs/process.log:
        interval: 1d
        rotate: 30
  monitor:
    metric_prefix: edge_
  unknown_plugin:
    foo: bar
edge:
  trusted:
    addrs:
      - 0.0.0.0/0
  admin_key:
    - role: admin
      name: admin
      key: f9357106bff442f89d4de7169c37c61e
  admin_encrypt_salt: a16bc20453da220f
  admin_decrypt_salt: a16bc20453da220f
unknown_section:
  keep: me
`

  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    installState.value = false
    const features = useFeaturesStore()
    features.limits = { static_zip_max_mb: 132 }
    features.loaded = true
    mockApiGet.mockImplementation((url: string) => {
      if (url === '/clusters') return Promise.resolve({ data: MOCK_CLUSTERS })
      if (url.startsWith('/clusters/1/nodes')) {
        return Promise.resolve({
          data: { items: [{ id: 10, ip: '10.0.0.1', management_port: 9180, status: 1, edge_path: '/work/a' }] },
        })
      }
      return Promise.reject(new Error('unknown url: ' + url))
    })
  })

  async function mountExpert(content = EXPERT_SAMPLE) {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const PageHeaderStub = {
      props: ['title', 'description'],
      template: '<div class="page-header"><h1>{{ title }}</h1><slot name="stats" /><slot name="actions" /></div>',
    }
    const wrapper = mount(EdgeEnv, {
      props: { expert: true },
      global: {
        stubs: { ...mountGlobal.global.stubs, PageHeader: PageHeaderStub },
        components: mountGlobal.global.components,
      },
    })
    await flushPromises()
    const vm = wrapper.vm as any
    vm.activeClusterId = 1
    await vm.onClusterChange()
    await flushPromises()
    vm.editorContent = content
    vm.savedContent = content
    await wrapper.vm.$nextTick()
    return { wrapper, vm }
  }

  it('专家页标题/专家模式徽标/全部参数页签与 10 个分组渲染', async () => {
    const { wrapper } = await mountExpert()
    expect(wrapper.find('.page-header h1').text()).toBe('edge.env 高级配置')
    expect(wrapper.find('.page-header').text()).toContain('专家模式')
    expect(wrapper.findAll('.ee-tab').map((t) => t.text())).toEqual(
      expect.arrayContaining([expect.stringContaining('全部参数'), expect.stringContaining('YAML 原文')]),
    )
    expect(wrapper.find('.ee-expert').exists()).toBe(true)
    expect(wrapper.findAll('.expert-group').length).toBe(10)
    expect(wrapper.findAll('.expert-fields-card').length).toBe(10)
    expect(wrapper.find('select[data-field-path="deploy.http.edge.http2"]').exists()).toBe(true)
    expect(wrapper.find('input[data-field-path="deploy.dns.resolver_timeout"]').exists()).toBe(true)
    // 未配置字段显示默认占位，不写入 YAML
    expect(
      (wrapper.find('input[data-field-path="deploy.worker_rlimit_nofile"]').element as HTMLInputElement).value,
    ).toBe('')
    expect(wrapper.find('input[data-field-path="deploy.worker_rlimit_nofile"]').attributes('placeholder')).toContain(
      '默认：65535',
    )
    expect(wrapper.find('input[data-field-path="edge.admin_decrypt_salt"]').exists()).toBe(true)
  })

  it('专家页配置摘要展示高级配置分组（模块开关 + 10 组）并支持定位', async () => {
    const { wrapper } = await mountExpert()
    expect(wrapper.find('.ee-sum-item[data-section="expert-modules"]').exists()).toBe(true)
    expect(wrapper.find('.ee-sum-item[data-expert-group="deploy-base"]').text()).toContain('部署基础')
    expect(wrapper.find('.ee-sum-item[data-expert-group="http-edge"]').text()).toContain('HTTP 对外')
    expect(wrapper.find('.ee-sum-item[data-expert-group="edge-top"]').text()).toContain('顶层 edge')
    // 不应再出现普通页摘要项（HTTP 对外监听 / 自定义 include 等）
    expect(wrapper.find('.ee-sum-item[data-section="http"]').exists()).toBe(false)
    expect(wrapper.findAll('.ee-sum-item').length).toBe(11)
    // 点击分组项：展开并高亮
    await wrapper.find('.ee-sum-item[data-expert-group="deploy-base"]').trigger('click')
    await wrapper.vm.$nextTick()
    const group = wrapper.find('.expert-group[data-group="deploy-base"]')
    expect(group.classes()).not.toContain('collapsed')
    expect(group.classes()).toContain('expert-group-flash')
    // 模块开关项存在并可点击（不报错）
    await wrapper.find('.ee-sum-item[data-section="expert-modules"]').trigger('click')
  })

  it('专家页字段修改文本级写回并保留注释/未知项；非法值行内校验并拦截发布', async () => {
    const { wrapper, vm } = await mountExpert()
    const http2 = wrapper.find('select[data-field-path="deploy.http.edge.http2"]')
    await http2.setValue('on')
    await http2.trigger('change')
    expect(vm.editorContent).toContain('      http2: on\n')
    expect(vm.editorContent).toContain('# 顶部注释')
    expect(vm.editorContent).toContain('unknown_section:\n  keep: me')
    // 非法数值
    const workerInput = wrapper.find('input[data-field-path="deploy.worker_rlimit_nofile"]')
    await workerInput.setValue('-1')
    await wrapper.vm.$nextTick()
    expect(wrapper.find('[data-field-error="deploy.worker_rlimit_nofile"]').text()).toContain('非负整数')
    vm.onPublishClick()
    await wrapper.vm.$nextTick()
    expect(vm.alertVisible).toBe(true)
    expect(vm.alertContent).toContain('deploy.worker_rlimit_nofile')
  })

  it('专家页搜索过滤、自动展开与展开全部/收起全部', async () => {
    const { wrapper } = await mountExpert()
    const search = wrapper.find('input[aria-label="搜索配置项"]')
    await search.setValue('http2')
    await wrapper.vm.$nextTick()
    const visible = wrapper.findAll('.expert-group').filter((g) => (g.element as HTMLElement).style.display !== 'none')
    expect(visible.length).toBe(1)
    expect(visible[0].attributes('data-group')).toBe('http-edge')
    expect(wrapper.findAll('.expert-field').length).toBe(1)
    await search.setValue('')
    await wrapper.vm.$nextTick()
    await wrapper.find('[data-test="expert-collapse-all"]').trigger('click')
    expect(wrapper.findAll('.expert-group').every((g) => g.classes().includes('collapsed'))).toBe(true)
    await wrapper.find('[data-test="expert-expand-all"]').trigger('click')
    expect(wrapper.findAll('.expert-group').some((g) => g.classes().includes('collapsed'))).toBe(false)
  })

  // ── 大类卡（edge-env-expert-v3 定稿）：与 edge.env 配置页 v3 同款 ──
  it('专家分组大类卡：卡片头含标题行+描述第二行，描述不再游离在卡体', async () => {
    const { wrapper } = await mountExpert()
    const g = wrapper.find('.expert-group[data-group="deploy-base"]')
    expect(g.find('.expert-group-head .expert-group-headrow').exists()).toBe(true)
    const desc = g.find('.expert-group-head .expert-group-desc')
    expect(desc.exists()).toBe(true)
    expect(desc.text()).toContain('进程、日志、运行身份与业务名')
    // 卡体内不再有游离描述行（描述已移入卡片头）
    expect(g.find('.expert-group-body .expert-group-desc').exists()).toBe(false)
    // 头条点击折叠语义不变
    await g.find('.expert-group-head').trigger('click')
    expect(g.classes()).toContain('collapsed')
    await g.find('.expert-group-head').trigger('click')
    expect(g.classes()).not.toContain('collapsed')
  })

  it('string-list 字段渲染在表格盒内：未配置呈空态提示、盒底有添加行（与监听盒同构）', async () => {
    const { wrapper } = await mountExpert()
    const boxes = wrapper.findAll('.expert-list')
    expect(boxes.length).toBeGreaterThan(0)
    const box = boxes[0]
    // 行或空态提示二选一（取决于该字段是否已配置），内容都归盒
    expect(box.find('.ee-listen-row').exists() || box.find('.expert-list-empty').exists()).toBe(true)
    expect(box.find('.ee-add-btn').exists()).toBe(true)
    // 头条收起后 string-list 盒随卡体隐藏（collapsed 语义覆盖全部内容）
    const head = wrapper.find('.expert-group-head')
    await head.trigger('click')
    expect(wrapper.find('.expert-group.collapsed').exists()).toBe(true)
  })

  it('stream.admin.listen 按监听编辑器渲染：对象数组值不再显示 [object Object]', async () => {
    // 真实节点形态：deploy.stream.admin.listen 为 - addr: unix:… 对象数组
    // （曾按 string-list 渲染，String({addr}) 把输入框变成 [object Object]）
    const content = EXPERT_SAMPLE.replace(
      '  stream:\n    edge:\n      listen:\n        - addr: 0.0.0.0:8880\n',
      '  stream:\n    edge:\n      listen:\n        - addr: 0.0.0.0:8880\n    admin:\n      listen:\n        - addr: unix:conf/edge_stream_monitor.sock\n',
    )
    const { wrapper, vm } = await mountExpert(content)
    const input = wrapper.find('input[data-target="streamAdmin"][data-index="0"]')
    expect(input.exists()).toBe(true)
    expect((input.element as HTMLInputElement).value).toBe('unix:conf/edge_stream_monitor.sock')
    // 全页任何输入框不得出现 [object Object]
    const bad = wrapper
      .findAll('input')
      .filter((i) => (i.element as HTMLInputElement).value.includes('[object Object]'))
    expect(bad.length).toBe(0)
    // 添加/移除走监听编辑（新增默认 unix socket 地址）
    await wrapper.find('[data-add-listen="streamAdmin"]').trigger('click')
    expect(vm.editorContent).toContain('unix:logs/edge_stream_monitor.sock')
    const removeBtn = wrapper.find('button.ee-remove-listen[data-target="streamAdmin"][data-index="0"]')
    await removeBtn.trigger('click')
    expect(vm.editorContent).not.toContain('unix:conf/edge_stream_monitor.sock')
  })

  it('专家页模块开关：关闭写 NO 前缀并保留块内容、对应字段被阻止编辑，恢复后还原', async () => {
    const { wrapper, vm } = await mountExpert()
    expect(wrapper.findAll('.expert-module-switch').length).toBe(7)
    const streamSwitch = wrapper.find('.expert-module-switch[data-module="stream"]')
    expect((streamSwitch.element as HTMLInputElement).checked).toBe(true)
    await streamSwitch.setValue(false)
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('  NOstream:')
    expect(vm.editorContent).toContain('        - addr: 0.0.0.0:8880')
    expect(wrapper.find('.expert-field[data-path="deploy.stream.edge.listen"] .ee-field-blocked').text()).toContain(
      'NOstream',
    )
    // 重新启用
    const streamSwitch2 = wrapper.find('.expert-module-switch[data-module="stream"]')
    expect((streamSwitch2.element as HTMLInputElement).checked).toBe(false)
    await streamSwitch2.setValue(true)
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('  stream:')
    expect(vm.editorContent).not.toContain('NOstream')
    expect(wrapper.find('.expert-field[data-path="deploy.stream.edge.listen"] .ee-field-blocked').exists()).toBe(false)
    // 子模块 static 禁用
    const staticSwitch = wrapper.find('.expert-module-switch[data-module="httpStatic"]')
    expect((staticSwitch.element as HTMLInputElement).checked).toBe(false)
    await staticSwitch.setValue(true)
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('      static:')
    // 关闭 HTTP 模块：结构仍可解析、模块开关可再次开启
    const httpSwitch = wrapper.find('.expert-module-switch[data-module="http"]')
    await httpSwitch.setValue(false)
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('  NOhttp:')
    expect(wrapper.find('.expert-field[data-path="deploy.http.edge.http2"] .ee-field-blocked').text()).toContain(
      'NOhttp',
    )
    expect((wrapper.find('.expert-module-switch[data-module="httpEdge"]').element as HTMLInputElement).disabled).toBe(
      true,
    )
    const httpSwitch2 = wrapper.find('.expert-module-switch[data-module="http"]')
    await httpSwitch2.setValue(true)
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('  http:')
    expect(vm.editorContent).not.toContain('NOhttp')
  })

  it('专家页敏感项风险提示/脱敏/修改确认取消与确认', async () => {
    const { wrapper, vm } = await mountExpert()
    expect(wrapper.find('[data-test="expert-risk-banner"]').exists()).toBe(true)
    expect(wrapper.findAll('.expert-risk-badge').length).toBe(3)
    const salt = wrapper.find('input[data-field-path="edge.admin_decrypt_salt"]')
    expect(salt.attributes('type')).toBe('password')
    expect((salt.element as HTMLInputElement).value).toBe('a16bc20453da220f')
    // 取消恢复
    await salt.setValue('new-secret')
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.modal-overlay').text()).toContain('确认修改高风险安全配置？')
    await wrapper.find('.ee-risk-cancel').trigger('click')
    await wrapper.vm.$nextTick()
    expect((wrapper.find('input[data-field-path="edge.admin_decrypt_salt"]').element as HTMLInputElement).value).toBe(
      'a16bc20453da220f',
    )
    expect(vm.editorContent).not.toContain('new-secret')
    // 确认写回
    const salt2 = wrapper.find('input[data-field-path="edge.admin_decrypt_salt"]')
    await salt2.setValue('new-secret')
    await wrapper.vm.$nextTick()
    await wrapper.find('.ee-risk-confirm').trigger('click')
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('admin_decrypt_salt: new-secret')
    // 显示/隐藏切换
    const revealBtn = wrapper.find('.expert-field[data-path="edge.admin_decrypt_salt"] .ee-reveal-btn')
    expect(revealBtn.attributes('aria-label')).toBe('显示值')
    await revealBtn.trigger('click')
    await wrapper.vm.$nextTick()
    expect(wrapper.find('input[data-field-path="edge.admin_decrypt_salt"]').attributes('type')).toBe('text')
  })

  it('专家页密码字段未配置时显示默认密钥，点击显示可见默认值；admin_key 行支持显示切换', async () => {
    const content = EXPERT_SAMPLE.replace(
      '  admin_encrypt_salt: a16bc20453da220f\n  admin_decrypt_salt: a16bc20453da220f\n',
      '',
    )
    const { wrapper } = await mountExpert(content)
    const salt = wrapper.find('input[data-field-path="edge.admin_encrypt_salt"]')
    expect(salt.attributes('type')).toBe('password')
    expect((salt.element as HTMLInputElement).value).toBe('a16bc20453da220f')
    const reveal = wrapper.find('.expert-field[data-path="edge.admin_encrypt_salt"] .ee-reveal-btn')
    await reveal.trigger('click')
    await wrapper.vm.$nextTick()
    expect(wrapper.find('input[data-field-path="edge.admin_encrypt_salt"]').attributes('type')).toBe('text')
    expect((wrapper.find('input[data-field-path="edge.admin_encrypt_salt"]').element as HTMLInputElement).value).toBe(
      'a16bc20453da220f',
    )
    // admin_key key 行：密码态 → 点击显示
    const akey = wrapper.find('input.expert-akey-key')
    expect(akey.attributes('type')).toBe('password')
    await wrapper.find('.expert-akey-reveal').trigger('click')
    await wrapper.vm.$nextTick()
    expect(wrapper.find('input.expert-akey-key').attributes('type')).toBe('text')
    expect((wrapper.find('input.expert-akey-key').element as HTMLInputElement).value).toBe(
      'f9357106bff442f89d4de7169c37c61e',
    )
  })

  it('专家页未识别配置卡片列出路径并可前往 YAML 原文', async () => {
    const { wrapper } = await mountExpert()
    const card = wrapper.find('[data-test="expert-unknown-card"]')
    expect(card.exists()).toBe(true)
    expect(card.text()).toContain('unknown_section.keep')
    expect(card.text()).toContain('plugin_attr.unknown_plugin.foo')
    await card.find('button').trigger('click')
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.mock-editor').exists()).toBe(true)
  })

  it('专家页 admin_key 行修改/新增需确认，取消不写入、确认写入', async () => {
    const { wrapper, vm } = await mountExpert()
    const keyInput = wrapper.find('input.expert-akey-key')
    expect((keyInput.element as HTMLInputElement).value).toBe('f9357106bff442f89d4de7169c37c61e')
    await keyInput.setValue('new-admin-key')
    await wrapper.vm.$nextTick()
    await wrapper.find('.ee-risk-cancel').trigger('click')
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).not.toContain('new-admin-key')
    const keyInput2 = wrapper.find('input.expert-akey-key')
    await keyInput2.setValue('new-admin-key')
    await wrapper.vm.$nextTick()
    await wrapper.find('.ee-risk-confirm').trigger('click')
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('key: new-admin-key')
    // 新增行：确认后追加
    await wrapper.find('.ee-admin-key-add').trigger('click')
    await wrapper.vm.$nextTick()
    await wrapper.find('.ee-risk-confirm').trigger('click')
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('name: user1')
  })

  it('专家页插件高级写法：数字优先级可编辑、对象保留原文提示', async () => {
    const content = EXPERT_SAMPLE.replace(
      '  plugin_demo: 1234',
      '  plugin_demo: 1234\n  obj_plugin:\n    enable: true\n    priority: 2000',
    )
    const { wrapper, vm } = await mountExpert(content)
    const priorityInput = wrapper.find('input.expert-plugin-priority')
    expect(priorityInput.exists()).toBe(true)
    expect((priorityInput.element as HTMLInputElement).value).toBe('1234')
    await priorityInput.setValue('1500')
    await priorityInput.trigger('change')
    expect(vm.editorContent).toContain('  plugin_demo: 1500')
    expect(wrapper.text()).toContain('对象形态请在 YAML 原文编辑')
    expect(vm.editorContent).toContain('priority: 2000')
  })

  it('专家页插件：改名/删除/新增与校验（保留优先级与注释）', async () => {
    const content = EXPERT_SAMPLE.replace('  gmssl: true\n', '  gmssl: true  # 国密\n')
    const { wrapper, vm } = await mountExpert(content)
    const nameInputs = wrapper.findAll('.expert-plugin-row .expert-plugin-name-input')
    expect(nameInputs.length).toBe(3)
    // 改名 gmssl→gmssl2，保留行内注释
    const gmsslInput = wrapper.find('.expert-plugin-name-input[data-plugin-old-name="gmssl"]')
    await gmsslInput.setValue('gmssl2')
    await gmsslInput.trigger('change')
    expect(vm.editorContent).toContain('  gmssl2: true  # 国密')
    expect(vm.editorContent).not.toMatch(/^ {2}gmssl:/m)
    // 重名改名被拒绝并恢复
    const gmssl2Input = wrapper.find('.expert-plugin-name-input[data-plugin-old-name="gmssl2"]')
    await gmssl2Input.setValue('plugin_demo')
    await gmssl2Input.trigger('change')
    expect(
      (wrapper.find('.expert-plugin-name-input[data-plugin-old-name="gmssl2"]').element as HTMLInputElement).value,
    ).toBe('gmssl2')
    // 删除数字优先级插件
    await wrapper
      .find('.expert-plugin-remove[data-plugin-group="ex_plugins"][data-plugin-name="plugin_demo"]')
      .trigger('click')
    expect(vm.editorContent).not.toContain('plugin_demo: 1234')
    expect(vm.editorContent).toContain('  gmssl2: true  # 国密')
    // 新增四层插件
    await wrapper.find('.ee-add-plugin[data-plugin-group="ex_stream_plugins"]').trigger('click')
    await wrapper.vm.$nextTick()
    const pending = wrapper.find('.ee-plugin-pending-input')
    expect(pending.exists()).toBe(true)
    await pending.setValue('log_process')
    await pending.trigger('keydown', { key: 'Enter' })
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('  log_process: true')
    expect(wrapper.find('.ee-plugin-pending-input').exists()).toBe(false)
    // 非法名保留待确认行显示错误，Esc 取消
    await wrapper.find('.ee-add-plugin[data-plugin-group="ex_plugins"]').trigger('click')
    await wrapper.vm.$nextTick()
    const bad = wrapper.find('.ee-plugin-pending-input')
    await bad.setValue('bad name!')
    await bad.trigger('keydown', { key: 'Enter' })
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.expert-plugin-pending-error').text().length).toBeGreaterThan(0)
    expect(vm.editorContent).not.toContain('bad name')
    await wrapper.find('.ee-plugin-pending-input').trigger('keydown', { key: 'Escape' })
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.ee-plugin-pending-input').exists()).toBe(false)
  })

  it('普通页：高级插件写法显示提示而非关闭开关；日志轮转 enable 与按日志开关可编辑', async () => {
    const EdgeEnv = (await import('../EdgeEnv.vue')).default
    const wrapper = mount(EdgeEnv, mountGlobal)
    await flushPromises()
    const vm = wrapper.vm as any
    // 普通页无专家入口/模式切换
    expect(wrapper.text()).not.toContain('专家模式')
    expect(wrapper.text()).not.toContain('edge.env 高级配置')
    vm.activeClusterId = 1
    await vm.onClusterChange()
    await flushPromises()
    vm.editorContent = EXPERT_SAMPLE
    vm.savedContent = EXPERT_SAMPLE
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.ee-tab').text()).toBe('常用配置')
    // 高级插件写法提示，gear plugin switch count 只包含 boolean 键
    expect(wrapper.find('.ee-plugin-advanced').text()).toContain('1234')
    expect(wrapper.text()).toContain('请在 YAML 原文中编辑')
    expect(wrapper.findAll('.ee-plugin-switch').length).toBe(2)
    // 日志轮转全局 enable 与按日志开关
    const enableSwitch = wrapper.find('.ee-logrotate-enable')
    await enableSwitch.setValue(false)
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('    enable: false\n')
    const logEnable = wrapper.find('.ee-log-enable')
    await logEnable.setValue(false)
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('        enable: false')
    const logCompress = wrapper.find('.ee-log-compress')
    await logCompress.setValue(false)
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('        compress: false')
    const logCompressDelay = wrapper.find('.ee-log-compress-delay')
    await logCompressDelay.setValue(false)
    await wrapper.vm.$nextTick()
    expect(vm.editorContent).toContain('        compress_delay: false')
  })
})
