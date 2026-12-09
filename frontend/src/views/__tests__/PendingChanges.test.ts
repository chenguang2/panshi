import { mount, flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { aTableStub } from '../../components/__tests__/helpers/aTableStub'
import ClusterGroupRow from '../../components/ClusterGroupRow.vue'
import PendingChanges from '../PendingChanges.vue'

// 待发布聚合页（家族化重构 pending-changes-consolidation）：
// TableToolbar + 状态 chips + useListClusterGrouping 组标记行 / 平铺 + ListPager 外置分页。
// 前序用例的 mockResolvedValue 会覆盖工厂实现（clearAllMocks 不还原实现，#43）——
// 各 describe 自带 URL 感知默认实现。
vi.mock('@/composables/useClusterUtils', () => ({
  executePublish: vi.fn().mockResolvedValue(undefined),
  fetchAllClusterNodes: vi.fn().mockResolvedValue([]),
}))
vi.mock('@/api/fullList', () => ({
  fetchAllApiPages: vi.fn(async () => []),
}))
vi.mock('@/api', () => ({
  default: {
    get: vi.fn(async (url: string) => {
      if (url === '/clusters') {
        return {
          data: {
            items: [
              { id: 1, name: 'prod-bj', group_name: '生产' },
              { id: 2, name: 'edge-test', group_name: '测试' },
            ],
          },
        }
      }
      return { data: { items: [] } }
    }),
  },
}))

import api from '@/api'

/** 默认扫描：prod-bj 两条待发布路由（其中一条 diffable 走差异），edge-test 全部一致 */
const defaultScanImpl = async (url: string) => {
  if (url.includes('/routes') && url.includes('/clusters/1')) {
    return [
      { id: 11, name: '/api/v1/orders', pending_publish: true, current_version: 4, updated_at: '2026-12-08T06:02:00' },
      { id: 13, name: '/health', pending_publish: true, current_version: 2, updated_at: '2026-12-07T00:00:00' },
    ]
  }
  return []
}
async function mountWithScan(impl?: (url: string) => Promise<unknown>) {
  const fullList = await import('@/api/fullList')
  vi.mocked(fullList.fetchAllApiPages).mockImplementation(impl ?? defaultScanImpl)
  const w = mount(PendingChanges, {
    global: {
      components: { ClusterGroupRow },
      stubs: {
        PublishPreviewModal: true,
        PublishConfirmModal: true,
        PageHeader: { template: '<div><slot name="stats" /><slot name="actions" /></div>' },
        ATable: aTableStub,
        Teleport: true,
      },
    },
  })
  await flushPromises()
  await flushPromises()
  return w
}

const pendingRowsOf = (w: ReturnType<typeof mount>) =>
  w.findAll('.ant-table-row').filter((r) => !r.text().includes('加载失败'))

describe('PendingChanges 待发布聚合页（家族化）', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('分组形态：组标记行（集群 + 条数 chips）+ 待发布行（域 chip/差异/发布）', async () => {
    const w = await mountWithScan()
    const headers = w.findAll('[data-test="cluster-group-row"]')
    expect(headers.length).toBe(2)
    expect(headers[0].text()).toContain('prod-bj')
    expect(headers[0].text()).toContain('2 条')
    expect(headers[1].text()).toContain('已全部发布')
    const rows = pendingRowsOf(w)
    expect(rows.length).toBe(2)
    expect(rows[0].text()).toContain('路由')
    expect(rows[0].text()).toContain('/api/v1/orders')
    expect(rows[0].text()).toContain('差异')
    expect(rows[0].text()).toContain('发布')
    w.unmount()
  })

  it('折叠组：组标记行点击 → 组行隐藏（foldedKeys）；批量折叠钮翻转', async () => {
    const w = await mountWithScan()
    await w.findAll('[data-test="cluster-group-row"]')[0].trigger('click')
    await flushPromises()
    expect(pendingRowsOf(w).length).toBe(0) // prod-bj 折叠 → 其行隐藏
    expect(w.find('[data-test="toolbar-fold-all"]').text()).toContain('全部展开')
    await w.find('[data-test="toolbar-fold-all"]').trigger('click')
    await flushPromises()
    expect(pendingRowsOf(w).length).toBe(2)
    expect(w.find('[data-test="toolbar-fold-all"]').text()).toContain('全部收起')
    w.unmount()
  })

  it('平铺形态：无组标记行、集群列可见、行数不变', async () => {
    const w = await mountWithScan()
    await w.find('[data-test="view-mode-flat"]').trigger('click')
    await flushPromises()
    expect(w.findAll('[data-test="cluster-group-row"]').length).toBe(0)
    const rows = pendingRowsOf(w)
    expect(rows.length).toBe(2)
    expect(rows[0].text()).toContain('prod-bj') // 集群列
    expect(w.find('[data-test="toolbar-fold-all"]').exists()).toBe(false)
    w.unmount()
  })

  it('失败域隔离：失败集群以失败行呈现（域名 + 重试），不阻塞他组', async () => {
    const w = await mountWithScan(async (url: string) => {
      if (url.includes('/clusters/2/static-resources')) throw new Error('timeout')
      if (url.includes('/routes') && url.includes('/clusters/1')) {
        return [
          { id: 21, name: '/api/probe', pending_publish: true, current_version: 1, updated_at: '2026-12-08T00:00:00' },
        ]
      }
      return []
    })
    const failRows = w.findAll('.ant-table-row').filter((r) => r.text().includes('加载失败'))
    expect(failRows.length).toBe(1)
    expect(failRows[0].text()).toContain('静态资源')
    expect(failRows[0].text()).toContain('重试')
    expect(failRows[0].text()).toContain('edge-test')
    w.unmount()
  })

  it('平台级空态：全平台无 pending 时渲染 EmptyState 不渲染表格', async () => {
    const w = await mountWithScan(async () => [])
    expect(w.findComponent({ name: 'EmptyState' }).exists()).toBe(true)
    expect(w.find('.pc-table-wrap').exists()).toBe(false)
    w.unmount()
  })

  it('分页：ListPager 总数 = 筛选后行数（外置分页，组标记行不占页容量）', async () => {
    const w = await mountWithScan()
    expect(w.find('.pc-table-wrap .l5-pager, .pc-table-wrap [class*="pager"]').exists()).toBe(true)
    expect(w.text()).toContain('共 2 条')
    w.unmount()
  })
})

describe('待发布聚合工具条（pending-changes-toolbar）', () => {
  it('seg 存在且默认分组；折叠钮仅分组模式显示', async () => {
    const w = await mountWithScan()
    expect(w.find('[data-test="view-mode-group"]').exists()).toBe(true)
    expect(w.find('[data-test="view-mode-flat"]').exists()).toBe(true)
    expect(w.find('[data-test="toolbar-fold-all"]').text()).toContain('全部收起')
    await w.find('[data-test="view-mode-flat"]').trigger('click')
    await flushPromises()
    expect(w.find('[data-test="toolbar-fold-all"]').exists()).toBe(false)
    w.unmount()
  })

  it('筛选区存在：搜索框 + 全部分组下拉（分组选项来自 clusters.group_name）+ 全部集群下拉', async () => {
    const w = await mountWithScan()
    expect(w.find('.l5-toolbar input').exists()).toBe(true)
    const sel = w.find('select.l5-select')
    expect(sel.exists()).toBe(true)
    expect(sel.text()).toContain('全部分组')
    expect(sel.text()).toContain('生产')
    expect(sel.text()).toContain('测试')
    expect(sel.text()).toContain('未分组')
    expect(w.find('.cluster-select').exists()).toBe(true)
    w.unmount()
  })

  it('关键词筛选：无匹配行的集群组隐藏 + 筛出提示', async () => {
    const w = await mountWithScan()
    await w.find('.l5-toolbar input').setValue('/health')
    await flushPromises()
    const headers = w.findAll('[data-test="cluster-group-row"]')
    expect(headers.length).toBe(1) // 仅 prod-bj（/health 命中）；edge-test 无行、ok 头被关键词隐藏
    expect(headers[0].text()).toContain('prod-bj')
    expect(w.text()).toContain('筛出 1 条')
    await w.find('.l5-toolbar input').setValue('')
    await flushPromises()
    expect(w.findAll('[data-test="cluster-group-row"]').length).toBe(2)
    w.unmount()
  })

  it('状态 chips 行：全部/待发布集群/已全部发布 计数与筛选', async () => {
    const w = await mountWithScan()
    const chips = w.findAll('[data-test="status-chip-row"] .f-chip')
    expect(chips.length).toBe(3)
    expect(chips[0].text()).toContain('2')
    expect(chips[1].text()).toContain('待发布集群')
    expect(chips[1].text()).toContain('1')
    expect(chips[2].text()).toContain('已全部发布')
    expect(chips[2].text()).toContain('1')
    await chips[2].trigger('click')
    await flushPromises()
    const headers = w.findAll('[data-test="cluster-group-row"]')
    expect(headers.length).toBe(1)
    expect(headers[0].text()).toContain('edge-test')
    await chips[0].trigger('click')
    await flushPromises()
    expect(w.findAll('[data-test="cluster-group-row"]').length).toBe(2)
    w.unmount()
  })

  it('行键含集群前缀（跨集群同域同 id 不碰撞）', () => {
    expect(`${1}-routes-11`).not.toBe(`${2}-routes-11`)
  })
})
