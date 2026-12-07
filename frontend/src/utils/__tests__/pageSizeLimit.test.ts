/**
 * 单页上限同源（openspec: page-size-policy 批 P1）。
 *
 * 后端上限 = features.yaml limits.page_size_max（缺省 500）。前端全量取数的批量必须同源：
 * 批量 > 上限 → 422；批量 < 上限 → 多打请求。显式传入的批量也一律被上限夹紧。
 */
import { beforeEach, describe, expect, it } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { pageSizeLimit } from '../pageSizeLimit'
import { fetchAllPages } from '../fetchAllPages'
import { useFeaturesStore } from '@/stores/features'

describe('pageSizeLimit 读取部署配置', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('features 未加载 → 回退 500', () => {
    expect(pageSizeLimit()).toBe(500)
  })

  it('features 已加载且配置 800 → 800', () => {
    const store = useFeaturesStore()
    store.loaded = true
    store.limits = { page_size_max: 800 }
    expect(pageSizeLimit()).toBe(800)
  })

  it('配置缺失键 → 回退 500', () => {
    const store = useFeaturesStore()
    store.loaded = true
    store.limits = {}
    expect(pageSizeLimit()).toBe(500)
  })
})

describe('fetchAllPages 批量与上限同源', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  function makeFetcher() {
    const calls: number[] = []
    const fetcher = async (page: number, pageSize: number) => {
      calls.push(pageSize)
      return { items: page === 1 ? [{ id: 1 }] : [], total: 1 }
    }
    return { fetcher, calls }
  }

  it('未显式指定批量 → 用部署上限', async () => {
    const store = useFeaturesStore()
    store.loaded = true
    store.limits = { page_size_max: 800 }
    const { fetcher, calls } = makeFetcher()
    await fetchAllPages(fetcher)
    expect(calls[0]).toBe(800)
  })

  it('显式批量大于上限 → 夹紧到上限（避免 422）', async () => {
    const store = useFeaturesStore()
    store.loaded = true
    store.limits = { page_size_max: 200 }
    const { fetcher, calls } = makeFetcher()
    await fetchAllPages(fetcher, { pageSize: 500 })
    expect(calls[0]).toBe(200)
  })

  it('显式批量小于上限 → 尊重调用方（少拉一点是合法诉求）', async () => {
    const store = useFeaturesStore()
    store.loaded = true
    store.limits = { page_size_max: 800 }
    const { fetcher, calls } = makeFetcher()
    await fetchAllPages(fetcher, { pageSize: 100 })
    expect(calls[0]).toBe(100)
  })
})
