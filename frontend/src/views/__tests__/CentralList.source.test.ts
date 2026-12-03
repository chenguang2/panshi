// 统一管理（CentralList）节点表单状态守卫：与节点管理（NodeList）措辞/提示统一
// 统一规则（2026-10-04 用户确认）：节点维度 = 启用/禁用 + 同一条白名单后果提示；集群维度不动。
import { describe, it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

function src(): string {
  return readFileSync(resolve(process.cwd(), 'src/views/CentralList.vue'), 'utf-8')
}

describe('统一管理·节点单条表单（B2b-1 反转）', () => {
  it('面板不再内联节点表单：nodeFormRef / validateIP / handleNodeSubmit 绑定零残留', () => {
    const s = src()
    expect(s).not.toContain('nodeFormRef')
    expect(s).not.toContain('validateIP')
    expect(s).not.toContain('handleNodeSubmit')
    expect(s).not.toContain('<a-form')
  })
  it('状态分段「启用│禁用」+ 白名单后果提示迁至共享 NodeFormModal（唯一实现）', () => {
    const s = readFileSync(resolve(process.cwd(), 'src/components/NodeFormModal.vue'), 'utf-8')
    // modal-scroll-redesign ①：状态下拉退役，改「启用│禁用」分段选择（数值语义 1/0 不变）
    expect(s).toContain('node-form-status')
    expect(s).toContain('setStatus(1)')
    expect(s).toContain('setStatus(0)')
    expect(s).not.toContain('<a-select-option :value="1">启用</a-select-option>')
    expect(s).toContain('禁用的节点不进入中继网关流量白名单（不承载业务流量），但仍可执行节点任务与状态查询')
  })
})

describe('统一管理·卡片动作单循环一致（central-management-parity 断言反转）', () => {
  it('唯一的卡片动作插槽（renderGroups 单循环）带完整动作集：更多 ▾ 收纳菜单', () => {
    const s = src()
    // 断言反转（#217）：分组/未分组双分支模板已收敛为 renderGroups 单循环（旧「两份拷贝只改
    // 一处」的坑被结构性消除——动作插槽全页唯一）；历史双分支守卫随模板退场。
    const cardActionBlocks = s
      .split('<template #actions>')
      .slice(1)
      .filter((b) => b.includes('viewClusterDetail'))
    expect(cardActionBlocks.length).toBe(1)
    for (const block of cardActionBlocks) {
      expect(block).toContain('更多 ▾')
      expect(block).toContain('onCardMenuClick($event, cluster)')
      expect(block).toContain('备份下载')
      expect(block).toContain('导出 Excel')
    }
  })
})

// ── 最大化面板切换动效（方案 A，2026-11-21）────────────────────────────────
// 红线：动效层绝不能带 :key（会让 7 个 Tab 子组件整体重挂载，丢滚动/选中态并重复拉取）；
// 动效只许动 opacity/transform；reduced-motion 必须降级为纯淡入；切换只用方向类，不影响布局。
describe('统一管理·最大化面板切换动效（方案 A）', () => {
  const s = () => src()

  /**
   * Tab 分支区（`.max-swap` 起点 → 紧随其后的第一个 `<ClusterFormModal`）。
   * 旧实现用 `<!-- Node Form Modal -->` 作结束标记，但该注释在模板中已不存在（indexOf 返回 -1 →
   * slice 到文件末尾），断言会被脚本段与其它合法 v-else-if 污染；改用真实存在的锚点。
   */
  function tabBody(): string {
    const text = s()
    const start = text.indexOf('class="max-swap"')
    expect(start, '缺少 .max-swap 包裹层').toBeGreaterThan(-1)
    const end = text.indexOf('<ClusterFormModal', start)
    expect(end, 'Tab 分支区未正确收口').toBeGreaterThan(start)
    return text.slice(start, end)
  }

  /** 动效段（.max-swap 规则起点 → .dtabs 之前的全部 CSS） */
  function animSection() {
    const text = src()
    const start = text.indexOf('.max-swap {')
    expect(start, '缺少切换动效段（.max-swap 规则）').toBeGreaterThan(-1)
    const end = text.indexOf('.dtabs {', start)
    expect(end, '动效段未正确收口').toBeGreaterThan(start)
    return text.slice(start, end)
  }

  /**
   * 七个 scoped Tab 的挂载形态断言（对 prettier 断行宽容）：标签内须同时出现
   * `:key="maximizedCluster.id"`（切集群重挂载）+ `:scoped-cluster-id` + `@refresh`。
   * 注意：别写成整行 toContain —— 超过 120 列后 prettier 会把标签拆成多行。
   */
  function expectScopedTab(body: string, comp: string): void {
    const re = new RegExp(
      `<${comp}\\s+[\\s\\S]{0,160}?:key="maximizedCluster\\.id"[\\s\\S]{0,80}?:scoped-cluster-id="maximizedCluster\\.id"[\\s\\S]{0,60}?@refresh="loadClusters"`,
    )
    expect(body, `<${comp}> 挂载形态不符（缺 :key / scopedClusterId / @refresh）`).toMatch(re)
  }

  it('动效包裹层 .max-swap 不带 :key（Tab 子组件不得整体重挂载）', () => {
    const text = s()
    const tagStart = text.indexOf('class="max-swap"')
    expect(tagStart, '缺少 .max-swap 包裹层').toBeGreaterThan(-1)
    const tagStartAt = text.lastIndexOf('<', tagStart)
    const tagEnd = text.indexOf('>', tagStart)
    const tag = text.slice(tagStartAt, tagEnd)
    expect(tag).toContain('ref="swapEl"')
    expect(tag).toContain(':class="swapClass"')
    expect(tag, '.max-swap 禁止 :key（会重挂载 Tab 子组件）').not.toContain(':key')
    // 七个 Tab 分支原样搬入包裹层（结构未丢）；七个 Tab 全部 = 对应独立页组件的 scoped 形态
    for (const comp of [
      'UpstreamList',
      'RouteList',
      'PluginConfigList',
      'GlobalRuleList',
      'StaticResourceList',
      'PluginMetadataList',
      'NodeList',
    ]) {
      expect(tabBody(), `缺少 <${comp}>`).toContain(`<${comp}`)
    }
    // 旧面板专属组件（components/PluginMetadata.vue / views/clusters/ClusterStaticResources.vue）不得回流
    expect(text).not.toContain('components/PluginMetadata.vue')
    expect(text).not.toMatch(/<PluginMetadata\s/)
    expect(text).not.toContain('views/clusters/ClusterStaticResources.vue')
    expect(text).not.toMatch(/<ClusterStaticResources\s/)
  })

  it('Tab 分支一律显式 v-if（不得裸 v-else，也不得混入 v-else-if 串联）', () => {
    // 2026-11-22（面板插件组 Tab 实测）：上游/路由/插件组/全局规则已改为独立 `v-if` 容器，
    // 节点 Tab 若仍写裸 `v-else`，它会挂到 globalPlugins 的 `v-else-if` 上 →
    // 除 globalRules/globalPlugins/staticResources 外的每个 Tab 下方都叠渲染一块节点表格。
    // 2026-11-22（插件元数据批）：七 Tab 全部收敛为独立 `v-if`，正文不得再出现任何 v-else / v-else-if 分支。
    const body = tabBody()
    expect(body, 'Tab 分支禁止裸 v-else（须写 activeTab 显式条件）').not.toMatch(/<div\s+v-else\s+class="tab-content"/)
    expect(body, 'Tab 分支禁止 v-else-if 串联（条件须各自独立成 v-if）').not.toContain('v-else-if')
    // 七个 Tab 分支均带显式条件
    for (const key of [
      'upstreams',
      'routes',
      'pluginConfigs',
      'globalRules',
      'staticResources',
      'globalPlugins',
      'nodes',
    ]) {
      expect(body, `缺少 activeTab === '${key}' 的显式 v-if 分支`).toContain(
        `v-if="maximizedCluster.activeTab === '${key}'"`,
      )
    }
    // 插件元数据 Tab = PluginMetadataList 的 scoped 形态（面板不传 nodes/cluster-name 等旧 props）
    expectScopedTab(body, 'PluginMetadataList')
    expect(body).not.toContain(':nodes="maximizedCluster.nodes"')
    // 静态资源 Tab = StaticResourceList 的 scoped 形态（2026-11-22 A 推广最后一块；
    // 旧面板 props cluster/clusters/open-publish-modal/load-routes 随之退场）
    expectScopedTab(body, 'StaticResourceList')
    expect(body).not.toContain(':load-routes="loadRoutes"')
    expect(body).not.toContain(':open-publish-modal="openPublishModal"')
  })

  it('三个关键帧齐备：方向滑入两条 + 切 Tab 淡入', () => {
    const a = animSection()
    expect(a).toContain('@keyframes maxInNext')
    expect(a).toContain('@keyframes maxInPrev')
    expect(a).toContain('@keyframes maxTabFade')
    expect(a).toContain('@keyframes maxHueFade')
    expect(a).toContain('@keyframes maxIdent')
    // 2026-11-22 加强：切集群 400ms（二次加强，原 320ms）位移 40px、同缓动；切 Tab 仍 140ms；方向类按 dir-next / dir-prev 区分
    expect(a).toMatch(
      /\.max-swap\.fx-cluster\.dir-next \{[\s\S]*?animation: maxInNext 400ms cubic-bezier\(0\.22, 1, 0\.36, 1\)/,
    )
    expect(a).toMatch(
      /\.max-swap\.fx-cluster\.dir-prev \{[\s\S]*?animation: maxInPrev 400ms cubic-bezier\(0\.22, 1, 0\.36, 1\)/,
    )
    expect(a).toMatch(/\.max-swap\.fx-tab \{[\s\S]*?animation: maxTabFade 140ms/)
    expect(a).toMatch(/@keyframes maxInNext \{\s*from \{[^}]*translate3d\(40px, 0, 0\)/)
    expect(a).toMatch(/@keyframes maxInPrev \{\s*from \{[^}]*translate3d\(-40px, 0, 0\)/)
  })

  it('切集群时内容区色相短暂过渡（maxHueFade：--cc 16% → surface，不常驻着色）', () => {
    const a = animSection()
    // 色相过渡挂在 .tab-content 上（内容区），取自 .max-panel 注入的 --cc（集群色相）并回落 surface
    // 2026-11-22 二次加强：混比 10% → 16%、时长 320ms → 400ms（用户裁决加强一档）
    expect(a).toMatch(/\.max-swap\.fx-cluster \.tab-content \{[\s\S]*?animation: maxHueFade 400ms/)
    // 混色空间必须是 oklab：in oklch 时白底 hue powerless，8 个集群色相全塌成同一浅粉（2026-11-22 真机裁决）
    expect(a).toMatch(
      /@keyframes maxHueFade \{\s*from \{[^}]*color-mix\(in oklab, var\(--cc, var\(--accent\)\) 16%, var\(--surface\)\)/,
    )
    expect(a).not.toMatch(/color-mix\(in oklch/)
    expect(a).toMatch(/@keyframes maxHueFade \{[^@]*?to \{\s*background-color: var\(--surface\)/)
  })

  it('清类时机 ≥ 最长动画时长（400ms → SWAP_CLEAR_MS 420ms，防动画截断）', () => {
    const text = s()
    // 2026-11-22 二次加强：最长动画 320ms → 400ms，清类常量随之上调 340 → 420（必须 ≥ 400，否则动画被截断）
    expect(text).toContain('const SWAP_CLEAR_MS = 420')
    expect(text).toMatch(/\}, SWAP_CLEAR_MS\)/)
  })

  it('七个 Tab 子组件各带 :key="maximizedCluster.id"（切集群重挂载 → 重新加载内容）', () => {
    // 缺陷（2026-11-22 用户实测）：七个 scoped 页只读 props、不 watch scopedClusterId，
    // 无 key 时 minibar 切集群会复用实例 → 挂载期加载逻辑不再执行，内容停在旧集群。
    const body = tabBody()
    for (const comp of [
      'UpstreamList',
      'RouteList',
      'PluginConfigList',
      'GlobalRuleList',
      'StaticResourceList',
      'PluginMetadataList',
      'NodeList',
    ]) {
      expectScopedTab(body, comp)
    }
  })

  it('reduced-motion 降级为纯淡入（关闭位移、身份区动画与色相过渡）', () => {
    const a = animSection()
    const start = a.indexOf('@media (prefers-reduced-motion: reduce)')
    expect(start, '缺少 prefers-reduced-motion 块').toBeGreaterThan(-1)
    const block = a.slice(start)
    expect(block).toContain('maxReducedFade 90ms')
    expect(block).toContain('.max-ident')
    expect(block).toContain('animation: none !important')
    expect(block).toContain('.mini-item')
    // 新增的色相过渡在减动效分支下一并关掉
    expect(block).toContain('.max-swap.fx-cluster .tab-content')
  })

  it('动效只动 opacity/transform，不含布局属性动画', () => {
    const a = animSection()
    for (const prop of ['height:', 'margin:', 'top:', 'left:']) {
      expect(a.includes(prop), `动效段不得出现布局属性 ${prop}`).toBe(false)
    }
  })

  it('切 Tab 仅在 activeTab 真变化时播放（开同页签不重播）', () => {
    const text = s()
    expect(text).toMatch(/const changed = cluster\.activeTab !== key[\s\S]*?if \(changed\) void playSwap\('tab'\)/)
    // 集群切换方向按 mini-bar 下标判定（末→首回落 prev，不循环）
    expect(text).toMatch(/return to > from \? 'next' : 'prev'/)
    expect(text).toContain('void swapEl.value.offsetWidth')
  })
})
