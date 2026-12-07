/**
 * 全量取数分页循环（openspec: page-size-policy 批 P0）。
 *
 * 背景（2026-12-04 实测）：`MAX_PAGE_SIZE=500` 被前端 34 处当作「全量」使用，而活动库集群 1 有
 * 1406 条路由 → 静态资源表单的路由下拉只提供前 500 条且无任何提示（`total=1406, items=500`）。
 * 本工具把「传输批量」与「数据全集」拆开：批量只用来说明每次请求多少条，全集由 total 驱动循环。
 */
import { describe, expect, it, vi } from 'vitest'
import { fetchAllPages } from '../fetchAllPages'

const range = (n: number, offset = 0) => Array.from({ length: n }, (_, i) => offset + i)

/** 按 total 切页的假后端：page 1-based、pageSize 固定 */
function pagedServer<T>(rows: T[], total?: number) {
  const calls: number[] = []
  const fetchPage = vi.fn(async (page: number, pageSize: number) => {
    calls.push(page)
    const start = (page - 1) * pageSize
    return {
      items: rows.slice(start, start + pageSize),
      ...(total === undefined ? {} : { total }),
    }
  })
  return { fetchPage, calls }
}

describe('fetchAllPages · 多页合并', () => {
  it('total=1200 / 批量 500 → 三页合并为 1200 条', async () => {
    const rows = range(1200)
    const { fetchPage, calls } = pagedServer(rows, 1200)
    const all = await fetchAllPages(fetchPage, { pageSize: 500 })
    expect(all).toHaveLength(1200)
    expect(all[0]).toBe(0)
    expect(all[1199]).toBe(1199)
    expect(calls).toEqual([1, 2, 3])
  })

  it('单页装下时不续拉', async () => {
    const { fetchPage, calls } = pagedServer(range(37), 37)
    const all = await fetchAllPages(fetchPage, { pageSize: 500 })
    expect(all).toHaveLength(37)
    expect(calls).toEqual([1])
  })

  it('批量大小透传给 fetcher', async () => {
    const { fetchPage } = pagedServer(range(10), 10)
    await fetchAllPages(fetchPage, { pageSize: 200 })
    expect(fetchPage).toHaveBeenCalledWith(1, 200)
  })
})

describe('fetchAllPages · 缺 total 的端点（防御性兼容）', () => {
  it('以短页终止', async () => {
    const { fetchPage, calls } = pagedServer(range(1000).concat(range(300, 1000)), undefined)
    // 上面构造：第 1 页 500、第 2 页 500、第 3 页 300 → 短页终止
    const all = await fetchAllPages(fetchPage, { pageSize: 500 })
    expect(all).toHaveLength(1300)
    expect(calls).toEqual([1, 2, 3])
  })

  it('整页整除时以空页终止', async () => {
    const { fetchPage, calls } = pagedServer(range(1000), undefined)
    const all = await fetchAllPages(fetchPage, { pageSize: 500 })
    expect(all).toHaveLength(1000)
    expect(calls).toEqual([1, 2, 3])
  })
})

describe('fetchAllPages · 失败与不一致', () => {
  it('任一页失败整体抛错（不返回部分结果）', async () => {
    const fetchPage = vi.fn(async (page: number) => {
      if (page === 2) throw new Error('network down')
      return { items: range(500), total: 1200 }
    })
    await expect(fetchAllPages(fetchPage, { pageSize: 500 })).rejects.toThrow('network down')
  })

  it('聚合数 ≠ total 抛错并带期望/实际', async () => {
    // 后端声称 1000 条，但第 2 页就返回空 → 只聚合到 500
    const fetchPage = vi.fn(async (page: number) =>
      page === 1 ? { items: range(500), total: 1000 } : { items: [], total: 1000 },
    )
    await expect(fetchAllPages(fetchPage, { pageSize: 500 })).rejects.toThrow(/期望 1000 条，实际 500 条/)
  })

  it('错误文案可定制主语', async () => {
    const fetchPage = vi.fn(async (page: number) =>
      page === 1 ? { items: range(500), total: 900 } : { items: [], total: 900 },
    )
    await expect(fetchAllPages(fetchPage, { pageSize: 500, label: '路由清单' })).rejects.toThrow(/路由清单拉取不完整/)
  })

  it('total 缺失且页数触顶时抛错（防死循环）', async () => {
    const fetchPage = vi.fn(async () => ({ items: range(500) }))
    await expect(fetchAllPages(fetchPage, { pageSize: 500, maxPages: 3 })).rejects.toThrow(/超过 3 页/)
  })
})
