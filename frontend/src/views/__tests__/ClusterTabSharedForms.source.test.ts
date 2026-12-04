// B1 表单共用源码守卫（docs/refactoring/shared-core-plan-2026-11-21.md 3.1）
// 最大化面板的三个 Tab（上游 / 路由 / 插件组）表单必须引用共享表单组件，
// 不得再出现面板自写的内联表单块（a-form / a-form-item / modal-overlay / Teleport 表单）。
// 违反即回到「两套表单两套校验」的分叉状态，这是本批次要消除的根因。
import { describe, it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

/** 读 src/views/clusters 下的旧面板组件——该目录已随 A 推广清理整体删除（frontend-refactor-batch-a 迁走本守卫后删空目录），
 *  仅用于「不得回流」断言：读取抛错（ENOENT）即旧面板组件未回流。 */
function src(file: string): string {
  return readFileSync(resolve(process.cwd(), 'src/views/clusters', file), 'utf-8')
}

const INLINE_FORM_MARKERS = ['<a-form', 'a-form-item', 'class="modal-overlay"', '<Teleport']

// 2026-11-21（shared-core-plan A 试点上游批）：面板上游 Tab 不再有自写表格/表单宿主，
// 直接渲染 UpstreamList 的 scoped 形态 → 上游断言对象由 clusters/ClusterUpstreams.vue 迁移到 views/UpstreamList.vue。
const upstreamPage = () => readFileSync(resolve(process.cwd(), 'src/views/UpstreamList.vue'), 'utf-8')
// 2026-11-22（路由批）：路由 Tab 同上改为渲染 RouteList 的 scoped 形态。
const routePage = () => readFileSync(resolve(process.cwd(), 'src/views/RouteList.vue'), 'utf-8')
// 2026-11-22（A 推广首个卡片类资源）：全局规则 Tab 同上改为渲染 GlobalRuleList 的 scoped 形态。
const globalRulePage = () => readFileSync(resolve(process.cwd(), 'src/views/GlobalRuleList.vue'), 'utf-8')
// 2026-11-22（A 推广第 2 个卡片类资源）：插件组 Tab 同上改为渲染 PluginConfigList 的 scoped 形态。
const pluginConfigPage = () => readFileSync(resolve(process.cwd(), 'src/views/PluginConfigList.vue'), 'utf-8')
// 2026-11-22（A 推广第 3 个卡片类资源）：插件元数据 Tab 同上改为渲染 PluginMetadataList 的 scoped 形态。
const pluginMetadataPage = () => readFileSync(resolve(process.cwd(), 'src/views/PluginMetadataList.vue'), 'utf-8')

describe('面板 Tab 表单共用守卫（B1）', () => {
  it('上游 Tab：引用共享 UpstreamFormModal；scoped 下集群预选并锁定', () => {
    const s = upstreamPage()
    expect(s).toContain('<UpstreamFormModal')
    expect(s).toContain("import UpstreamFormModal from '@/components/UpstreamFormModal.vue'")
    expect(s).toContain(':default-cluster-id="scopedClusterId"')
    expect(s).toContain(':lock-cluster="isScoped"')
    // scoped 单元素集群清单（与 B1 三个 Tab 同构）
    expect(s).toContain("return [{ id, name: c?.name ?? '', display_name: c?.display_name }]")
  })

  it('路由 Tab：引用共享 RouteFormModal，带 defaultClusterId 单集群上下文', () => {
    // 2026-11-22（shared-core-plan 路由批）：面板路由 Tab 不再有自写表格/表单宿主，
    // 直接渲染 RouteList 的 scoped 形态 → 断言对象由 clusters/ClusterRoutes.vue 迁移到 views/RouteList.vue。
    const s = routePage()
    expect(s).toContain('<RouteFormModal')
    expect(s).toContain(':clusters="formClusterOptions"')
    expect(s).toContain(':default-cluster-id="isScoped ? scopedClusterId : defaultClusterId"')
    expect(s).toContain(':lock-cluster="isScoped"')
    expect(s).toContain("import RouteFormModal from '@/components/RouteFormModal.vue'")
  })

  it('全局规则 Tab：引用共享 PluginEntityFormModal（global_rule）+ 预选并锁定当前集群', () => {
    // 2026-11-21 用户实测：面板「添加全局规则」集群默认未选中 → 补 defaultClusterId + lockCluster
    // 2026-11-22（A 推广·卡片类资源批）：面板全局规则 Tab 不再有自写卡片/表单宿主，
    // 直接渲染 GlobalRuleList 的 scoped 形态 → 断言对象由 clusters/ClusterGlobalRules.vue 迁移到 views/GlobalRuleList.vue。
    const s = globalRulePage()
    expect(s).toContain('<PluginEntityFormModal')
    expect(s).toContain('resource-type="global_rule"')
    expect(s).toContain(':clusters="formClusterOptions"')
    expect(s).toContain(':default-cluster-id="isScoped ? scopedClusterId : null"')
    expect(s).toContain(':lock-cluster="isScoped"')
    expect(s).toContain("import PluginEntityFormModal from '@/components/PluginEntityFormModal.vue'")
  })

  it('插件组 Tab：引用共享 PluginEntityFormModal（plugin_config + 发布引导）', () => {
    // 2026-11-22（A 推广·第 2 个卡片类资源批）：面板插件组 Tab 不再有自写卡片/表单宿主，
    // 直接渲染 PluginConfigList 的 scoped 形态 → 断言对象由 clusters/ClusterPluginConfigs.vue 迁移到 views/PluginConfigList.vue。
    const s = pluginConfigPage()
    expect(s).toContain('<PluginEntityFormModal')
    expect(s).toContain('resource-type="plugin_config"')
    expect(s).toContain('with-publish-guide')
    expect(s).toContain(':clusters="formClusterOptions"')
    expect(s).toContain(':default-cluster-id="isScoped ? scopedClusterId : null"')
    expect(s).toContain(':lock-cluster="isScoped"')
    expect(s).toContain("import PluginEntityFormModal from '@/components/PluginEntityFormModal.vue'")
  })

  it('PluginConfigList.vue（插件组 Tab 唯一宿主）不再包含内联表单块（a-form / a-form-item / modal-overlay / Teleport）', () => {
    const s = pluginConfigPage()
    for (const marker of INLINE_FORM_MARKERS) {
      expect(s, `PluginConfigList.vue 不应再出现 ${marker}`).not.toContain(marker)
    }
  })

  it('插件元数据 Tab：引用共享 PluginMetadataCreateModal + 预选并锁定当前集群（创建入口唯一）', () => {
    // 2026-11-22（A 推广·第 3 个卡片类资源批）：面板插件元数据 Tab 不再有自写卡片/表单宿主，
    // 直接渲染 PluginMetadataList 的 scoped 形态 → 断言对象由 components/PluginMetadata.vue
    // 迁移到 views/PluginMetadataList.vue（旧组件已删除，不得回流）。
    const s = pluginMetadataPage()
    expect(s).toContain('<PluginMetadataCreateModal')
    expect(s).toContain("import PluginMetadataCreateModal from '@/components/PluginMetadataCreateModal.vue'")
    expect(s).toContain(':clusters="formClusterOptions"')
    expect(s).toContain(':default-cluster-id="isScoped ? scopedClusterId : null"')
    expect(s).toContain(':lock-cluster="isScoped"')
    // 唯一宿主同样不自持内联表单块
    for (const marker of INLINE_FORM_MARKERS) {
      expect(s, `PluginMetadataList.vue 不应再出现 ${marker}`).not.toContain(marker)
    }
    expect(() => readFileSync(resolve(process.cwd(), 'src/components/PluginMetadata.vue'), 'utf-8')).toThrow()
  })

  it('RouteList.vue（路由 Tab 唯一宿主）同样不自持内联表单块', () => {
    const s = routePage()
    for (const marker of INLINE_FORM_MARKERS) {
      expect(s, `RouteList.vue 不应再出现 ${marker}`).not.toContain(marker)
    }
  })

  it('UpstreamList.vue（上游 Tab 唯一宿主）同样不自持内联表单块', () => {
    const s = upstreamPage()
    for (const marker of INLINE_FORM_MARKERS) {
      expect(s, `UpstreamList.vue 不应再出现 ${marker}`).not.toContain(marker)
    }
  })

  it('clusters/ClusterUpstreams.vue 不得回流（上游 Tab 只允许渲染 UpstreamList 的 scoped 形态）', () => {
    expect(() => src('ClusterUpstreams.vue')).toThrow()
  })

  it('三个 Tab 只做「关闭 + 刷新 + 发布引导」，提交逻辑留在共享组件内', () => {
    // 面板不再有自写提交函数（handleXxxSubmit / 提交时拼 payload 的 api.post/api.put 调用）
    const upstreams = upstreamPage()
    const routes = routePage()
    const pluginConfigs = pluginConfigPage()
    expect(upstreams).not.toContain('handleUpstreamSubmit')
    expect(upstreams).not.toContain('/upstreams`, submitData')
    expect(routes).not.toContain('handleRouteSubmit')
    expect(pluginConfigs).not.toContain('handlePluginConfigSubmit')
    // 三处都有 saved / publish-requested 接线
    for (const s of [upstreams, routes, pluginConfigs]) {
      expect(s).toContain('@saved=')
      expect(s).toContain('@publish-requested=')
    }
  })
})

// ── 节点 Tab 表单共用守卫（B2b-1）：与 B1 三个 Tab 同口径 ──
// 2026-11-21（shared-core-plan A 试点）：面板节点 Tab 不再有自写表格/表单宿主，
// 直接渲染 NodeList 的 scoped 形态 → 断言对象由 clusters/ClusterNodes.vue 迁移到 views/NodeList.vue。
describe('节点 Tab 表单共用守卫（B2b-1 / A 试点迁移）', () => {
  const nodeList = () => readFileSync(resolve(process.cwd(), 'src/views/NodeList.vue'), 'utf-8')

  it('引用共享 NodeFormModal；scoped 下集群预选并锁定（页面形态仍可跨集群选择）', () => {
    const s = nodeList()
    expect(s).toContain('<NodeFormModal')
    expect(s).toContain(':clusters="formClusterOptions"')
    expect(s).toContain(':default-cluster-id="scopedClusterId"')
    expect(s).toContain(':lock-cluster="isScoped"')
    expect(s).toContain("import NodeFormModal from '@/components/NodeFormModal.vue'")
    // scoped 单元素集群清单（与 B1 三个 Tab 同构）
    expect(s).toContain("return [{ id, name: c?.name ?? '', display_name: c?.display_name }]")
  })

  it('单条表单模板不得回流：无 a-form / a-form-item / nodeForm 模型 / handleNodeSubmit / validateIP', () => {
    const s = nodeList()
    expect(s).not.toContain('<a-form')
    expect(s).not.toContain('a-form-item')
    expect(s).not.toMatch(/\bnodeForm\b/)
    expect(s).not.toContain('handleNodeSubmit')
    expect(s).not.toContain('validateIP')
    expect(s).not.toContain('handleImportSubmit')
    expect(s).not.toContain('parseTextToRows')
  })

  it('保存/关闭只做列表刷新，提交逻辑不在宿主重写', () => {
    const s = nodeList()
    expect(s).toContain('@saved="onFormSaved"')
    expect(s).toContain('@close="closeFormModal"')
    // 单条提交的 POST/PUT 只剩在共享组件内
    expect(s).not.toContain('createNode')
    expect(s).not.toContain('updateNode')
  })
})

// ── 节点批量导入共用守卫（B2b-2）：两侧超集合并进 NodeBatchImportModal ──
const BATCH_IMPORT_LEAK_MARKERS = [
  'parseIpList',
  'parseNodeCsv',
  'buildNodeCsvTemplate',
  'validateNodeImportRow',
  'nodeImportRows',
  'nodes/batch',
]

describe('节点批量导入共用守卫（B2b-2 / A 试点迁移）', () => {
  const COMPONENT_PATH = resolve(process.cwd(), 'src/components/NodeBatchImportModal.vue')
  const nodeList = () => readFileSync(resolve(process.cwd(), 'src/views/NodeList.vue'), 'utf-8')

  it('唯一宿主 NodeList：页面形态在弹窗内选集群、scoped 形态由上下文锁定集群', () => {
    const s = nodeList()
    expect(s).toContain('<NodeBatchImportModal')
    expect(s).toContain(':clusters="isScoped ? [] : clusters"')
    expect(s).toContain(':cluster-id="scopedClusterId"')
    expect(s).toContain(':cluster-name="scopedClusterName"')
    expect(s).toContain(':lock-cluster="isScoped"')
    // 保存成功回调收敛到 onBatchImported（= 刷新列表 + emit('refresh') 通知面板重载徽标，2026-11-22）
    expect(s).toContain('@saved="onBatchImported"')
    expect(s).toContain("import NodeBatchImportModal from '@/components/NodeBatchImportModal.vue'")
    // 两个入口都在（页头形态 + 面板工具条紧凑钮共用同一开关函数）
    expect(s).toContain('openBatchImport')
  })

  it('clusters/ClusterNodes.vue 不得回流（节点 Tab 只允许渲染 NodeList 的 scoped 形态）', () => {
    expect(() => src('ClusterNodes.vue')).toThrow()
  })

  it('NodeList 不再自持批量导入逻辑（解析/校验/模板/提交零回流）', () => {
    const s = nodeList()
    for (const marker of BATCH_IMPORT_LEAK_MARKERS) {
      expect(s, `NodeList.vue 不应再出现 ${marker}`).not.toContain(marker)
    }
    expect(s).not.toContain('handleImportSubmit')
    expect(s).not.toContain('parseTextToRows')
    expect(s).not.toContain('submitNodeBatchImport')
  })

  it('共享组件承担解析/校验/提交单点，预览列覆盖两侧并集', () => {
    const component = readFileSync(COMPONENT_PATH, 'utf-8')
    expect(component).toContain("from '@/utils/nodeImport'")
    expect(component).toContain('validateNodeImportRow')
    expect(component).toContain('requestNodeBatchCreate')
    // 载荷构造只在 composable 单点，组件不得直写 POST
    expect(component).not.toContain('api.post(')
    for (const head of ['IP', '服务端口', '管理端口', 'Edge 路径', 'Nginx 安装目录', '状态', '原因']) {
      expect(component, `预览表应含列 ${head}`).toContain(`<th>${head}</th>`)
    }
    // 默认值可编辑（面板能力保留）
    for (const cls of [
      'batch-import-default-service-port',
      'batch-import-default-management-port',
      'batch-import-default-edge-path',
      'batch-import-default-openresty-path',
    ]) {
      expect(component).toContain(cls)
    }
  })
})
