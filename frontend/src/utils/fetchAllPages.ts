/**
 * 全量取数分页循环（openspec: page-size-policy 批 P0 / design D1）。
 *
 * 把「传输批量」与「数据全集」拆开：批量只决定单次请求多少条，全集由 `total` 驱动逐页拉取。
 * 取代「用单页 `page_size=500` 冒充全量」的写法——资源一旦超过单页上限，那种写法会**静默丢数据**
 * （2026-12-04 实测：集群 1 有 1406 条路由，静态资源表单的路由下拉只提供前 500 条，界面无提示）。
 *
 * 契约：
 * - `total` 可判定时以它为准；缺失/非数时以「空页或短页」终止（兼容没有 total 的端点）；
 * - 结束后若 `total` 存在且聚合数 ≠ total → 抛错（防对端分页抖动/权限裁剪导致的静默丢行）；
 * - `maxPages` 兜底（默认 200 页）——防对端 total 异常导致死循环；
 * - 任一页失败整体抛错，**不返回部分结果**。
 */

import { pageSizeLimit } from '@/utils/pageSizeLimit'

export interface PagedResult<T> {
  items: T[]
  total?: number
}

export interface FetchAllOptions {
  /** 单次请求批量（缺省 = 部署单页上限；显式值也会被上限夹紧，避免 422 / 反压后端） */
  pageSize?: number
  /** 页数兜底（默认 200 页） */
  maxPages?: number
  /** 错误文案主语，如「节点清单」/「路由清单」 */
  label?: string
}

const DEFAULT_MAX_PAGES = 200

/**
 * 逐页拉取并合并全部数据。
 *
 * @param fetchPage 拉取单页：`(page, pageSize) => Promise<{ items, total? }>`（page 从 1 开始）
 * @throws 任一页失败、聚合数与 total 不一致、页数超过 maxPages
 */
export async function fetchAllPages<T>(
  fetchPage: (page: number, pageSize: number) => Promise<PagedResult<T>>,
  options: FetchAllOptions = {},
): Promise<T[]> {
  // 批量与后端上限同源（page-size-policy P1）：显式批量也夹紧，防止配置调小后 422
  const limit = pageSizeLimit()
  const requested = options.pageSize ?? limit
  const pageSize = Math.max(1, Math.min(requested, limit))
  const maxPages = options.maxPages ?? DEFAULT_MAX_PAGES
  const label = options.label ?? '清单'

  const all: T[] = []
  let total: number | null = null

  for (let page = 1; ; page++) {
    if (page > maxPages) {
      throw new Error(`${label}拉取超过 ${maxPages} 页（已取 ${all.length} 条），请缩窄筛选条件后重试`)
    }
    const res = await fetchPage(page, pageSize)
    const items = (res?.items ?? []) as T[]
    if (typeof res?.total === 'number') total = res.total
    all.push(...items)

    // 终止条件：空页 / 已取满 total / 短页（且 total 未知）
    if (items.length === 0) break
    if (total !== null && all.length >= total) break
    if (total === null && items.length < pageSize) break
  }

  if (total !== null && all.length !== total) {
    throw new Error(`${label}拉取不完整（期望 ${total} 条，实际 ${all.length} 条），请重试`)
  }
  return all
}
