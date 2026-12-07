/**
 * 全量列表取数（openspec: page-size-policy 批 P0）。
 *
 * 把「单页 500/200 当全量」统一换成分页循环：`fetchAllApiPages('/ssl', params)` 逐页拉取后合并。
 * 语义委托 `utils/fetchAllPages`（total 驱动、聚合数校验、页数兜底、任一分页失败整体抛错）。
 *
 * 只用于**确实需要全集**的入口（卡片页全量呈现、下拉候选集、删除/批量目标清单、统计腿）；
 * 列表页服务端分页仍走各自的分页端点，不要用本工具。
 */
import api from '@/api'
import { pageSizeLimit } from '@/utils/pageSizeLimit'
import { fetchAllPages } from '@/utils/fetchAllPages'

interface PagedPayload<T> {
  items?: T[]
  total?: number
}

export interface FetchAllApiOptions {
  /** 错误文案主语（如「证书清单」） */
  label?: string
  /** 单次请求批量（默认与卡片页批量一致；后续由后端单页上限驱动） */
  pageSize?: number
}

/**
 * 逐页拉取某个分页端点直至取全。
 *
 * @param url   端点（如 `/ssl`、`/clusters`、`/clusters/1/routes`）
 * @param params 业务筛选参数（page / page_size 由本函数拼接并覆盖）
 * @param options 文案主语与批量
 */
export async function fetchAllApiPages<T = Record<string, unknown>>(
  url: string,
  params: Record<string, unknown> = {},
  options: FetchAllApiOptions = {},
): Promise<T[]> {
  return fetchAllPages<T>(
    async (page, pageSize) => {
      const res = await api.get(url, { params: { ...params, page, page_size: pageSize } })
      const data = res.data as PagedPayload<T> | T[] | undefined
      // 兼容裸数组端点（无分页包装）
      if (Array.isArray(data)) return { items: data, total: data.length }
      return { items: data?.items ?? [], total: data?.total }
    },
    { pageSize: options.pageSize ?? pageSizeLimit(), label: options.label ?? '清单' },
  )
}
