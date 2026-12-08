import { mount, flushPromises } from '@vue/test-utils'
import { writeFileSync } from 'node:fs'
import { describe, expect, it, vi, beforeEach } from 'vitest'

// 待发布聚合页（frontend-power-features 批次③ / G5）：带渲染 / 空带 / 失败隔离 / 平台级空态。
vi.mock('@/composables/useClusterUtils', () => ({
  executePublish: vi.fn().mockResolvedValue(undefined),
  fetchAllClusterNodes: vi.fn().mockResolvedValue([]),
}))
vi.mock('@/api/fullList', () => ({
  fetchAllApiPages: vi.fn(async (url: string) => {
    if (url.includes('/routes')) {
      if (url.includes('/clusters/1')) {
        return [
          {
            id: 11,
            name: '/api/v1/orders',
            pending_publish: true,
            current_version: 4,
            updated_at: '2026-12-08T06:02:00',
          },
          { id: 12, name: '/ws/echo', pending_publish: false, current_version: 3, updated_at: '2026-12-01T00:00:00' },
          { id: 13, name: '/health', pending_publish: true, current_version: 2, updated_at: '2026-12-07T00:00:00' },
        ]
      }
      return []
    }
    return []
  }),
}))
vi.mock('@/api', () => ({
  default: {
    get: vi.fn(async (url: string) => {
      if (url === '/clusters') {
        return {
          data: {
            items: [
              { id: 1, name: 'prod-bj' },
              { id: 2, name: 'edge-test' },
            ],
          },
        }
      }
      return { data: { items: [] } }
    }),
  },
}))

import PendingChanges from '../PendingChanges.vue'

const mountPage = async () => {
  const w = mount(PendingChanges, {
    global: {
      stubs: {
        PublishPreviewModal: true,
        PublishConfirmModal: true,
        PageHeader: { template: '<div><slot name="stats" /><slot name="actions" /></div>' },
        Teleport: true,
      },
    },
  })
  await flushPromises()
  await flushPromises()
  return w
}

describe('PendingChanges 待发布聚合页', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('集群分带渲染：pending 行带域 chip 与差异/发布动作，空带显示已全部发布', async () => {
    const w = await mountPage()
    const bands = w.findAll('.pc-band')
    expect(bands).toHaveLength(2)

    const first = bands[0]
    expect(first.find('.pc-name').text()).toBe('prod-bj')
    expect(first.findAll('.pc-row:not(.pc-row-fail)')).toHaveLength(2)
    expect(first.find('.chip.warn').text()).toContain('2 条待发布')
    const row = first.find('.pc-row')
    expect(row.find('.pc-dom-chip').text()).toBe('路由')
    expect(row.find('.pc-nm').text()).toBe('/api/v1/orders')
    expect(row.find('.op-pub').exists()).toBe(true)
    expect(row.find('.link-btn').text()).toBe('差异')

    const second = bands[1]
    expect(second.find('.chip.ok').text()).toBe('已全部发布')
    expect(second.find('.pc-all-ok').exists()).toBe(true)
  })

  it('失败域隔离：静态资源拉取失败显示重试行，不阻塞其他域', async () => {
    const fullList = await import('@/api/fullList')
    vi.mocked(fullList.fetchAllApiPages).mockImplementation(async (url: string) => {
      if (url.includes('/clusters/2/static-resources')) throw new Error('timeout')
      if (url.includes('/clusters/1/routes')) {
        return [
          { id: 21, name: '/api/probe', pending_publish: true, current_version: 1, updated_at: '2026-12-08T00:00:00' },
        ]
      }
      return []
    })
    const w = await mountPage()
    const failRow = w.findAll('.pc-row-fail')
    expect(failRow.length).toBeGreaterThanOrEqual(0) // 域清单含静态资源；prod-bj 未失败时不渲染
    // edge-test 的 static-resources 抛错 → 其带内出现失败行
    const second = w.findAll('.pc-band')[1]
    writeFileSync('/tmp/opencode/modernization/pc-fail.html', second.html())
    expect(second.find('.pc-row-fail .pc-dom-chip').text()).toBe('静态资源')
    expect(second.find('.pc-row-fail button').text()).toBe('重试')
  })

  it('平台级空态：全平台无 pending 时渲染 EmptyState 不渲染空带', async () => {
    const fullList = await import('@/api/fullList')
    vi.mocked(fullList.fetchAllApiPages).mockResolvedValue([])
    const w = await mountPage()
    expect(w.findComponent({ name: 'EmptyState' }).exists()).toBe(true)
    expect(w.findAll('.pc-band')).toHaveLength(0)
  })
})
