/**
 * 分页单页上限解析（openspec: page-size-policy 批 P1 / design D5）。
 *
 * 后端 22 个分页端点的上限由 `features.yaml limits.page_size_max` 决定（缺省 500），
 * 前端全量取数的单次批量必须与它同源：批量大于上限会被后端 422，
 * 小批量又会多打请求。这里读取 features store 的运行时值，未加载/缺键回退常量。
 */
import { PAGE_SIZE_CARD_GRID } from '@/constants'
import { useFeaturesStore } from '@/stores/features'

/** 当前部署的单页上限（条）。无 Pinia 上下文（单测/非组件）时回退 500。 */
export function pageSizeLimit(): number {
  try {
    const store = useFeaturesStore()
    const value = store.limitOf('page_size_max', PAGE_SIZE_CARD_GRID)
    return typeof value === 'number' && value > 0 ? value : PAGE_SIZE_CARD_GRID
  } catch {
    return PAGE_SIZE_CARD_GRID
  }
}
