// 测试挂载清理（vitest-test-hygiene 批 2）：挂载过的 wrapper 在文件级 afterEach 统一
// unmount，消除「带 setInterval/防抖定时器的组件跨用例存活 → 幽灵调用污染后续断言窗口」。
// 机制背景见 docs/refactoring/vitest-flakiness-investigation-2026-12-07.md §二.4。
import { afterEach, vi } from 'vitest'
import { mount, type VueWrapper } from '@vue/test-utils'

const tracked: VueWrapper[] = []
let afterEachInstalled = false

function ensureAfterEach() {
  if (afterEachInstalled) return
  afterEachInstalled = true
  afterEach(() => {
    for (const w of tracked.splice(0)) {
      try {
        w.unmount()
      } catch {
        /* 用例已自行 unmount 时忽略 */
      }
    }
    vi.restoreAllMocks()
  })
}

/** mount 的可追踪替身：签名同 @vue/test-utils 的 mount，文件内 import 时取别名即可全量接管 */
export function mountTracked(...args: Parameters<typeof mount>) {
  ensureAfterEach()
  const w = mount(...args)
  tracked.push(w as VueWrapper)
  return w
}
