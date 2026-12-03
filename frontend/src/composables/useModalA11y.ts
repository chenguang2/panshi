import { nextTick, onBeforeUnmount, watch, type Ref } from 'vue'

/**
 * 内联弹窗的可访问性（modal-a11y-shell）：Esc 关闭 + 焦点进/出。
 *
 * 背景：全站 41 个手写 `.modal-overlay` 壳里只有 GlobalSearch 处理了 Esc，其余弹窗
 * 键盘无法关闭、打开后焦点仍留在触发按钮上。
 *
 * 契约：
 * - **只关最上层**：内部维护打开栈（后进先出），Esc 只对最后打开的弹窗生效，
 *   嵌套场景（表单上再开「选择集群」）不会一次关两层；
 * - **复用各弹窗自己的关闭函数**（调用方传入 `onClose`，通常就是 `×` 按钮的 handler），
 *   因此"有未保存内容先确认"的语义自动保留；
 * - 打开时把焦点移进弹窗（`dialogEl` 需带 `tabindex="-1"`），关闭时还原到打开前的焦点；
 * - 卸载时同步出栈并移除监听，避免 Esc 被已销毁的弹窗占位。
 *
 * 用法：
 * ```ts
 * const dialogEl = ref<HTMLElement | null>(null)
 * useModalA11y(() => props.visible, requestClose, dialogEl)
 * ```
 * 模板：`<div ref="dialogEl" tabindex="-1" role="dialog" aria-modal="true" class="modal">`
 */
/** 打开中的弹窗栈（模块级共享）：后进先出，Esc 只作用于栈顶 */
const stack: symbol[] = []

/** 关闭动作；传 null 时点本弹窗自己的 `.modal-close`（与 × 语义完全一致，覆盖 $emit 型弹窗） */
export function useModalA11y(
  visible: () => boolean,
  onClose: (() => void) | null,
  dialogEl?: Ref<HTMLElement | null>,
): void {
  const id = Symbol('modal-a11y')
  let lastFocused: HTMLElement | null = null

  function removeFromStack(): void {
    const idx = stack.indexOf(id)
    if (idx >= 0) stack.splice(idx, 1)
  }

  function syncStack(open: boolean): void {
    const idx = stack.indexOf(id)
    if (open) {
      if (idx < 0) stack.push(id)
    } else if (idx >= 0) {
      stack.splice(idx, 1)
    }
  }

  function onKeydown(e: KeyboardEvent): void {
    if (e.key !== 'Escape') return
    if (stack[stack.length - 1] !== id) return
    e.stopPropagation()
    if (onClose) onClose()
    else dialogEl?.value?.querySelector<HTMLElement>('.modal-close')?.click()
  }

  document.addEventListener('keydown', onKeydown)

  watch(
    visible,
    (open) => {
      syncStack(open)
      if (open) {
        lastFocused = (document.activeElement as HTMLElement | null) ?? null
        void nextTick(() => dialogEl?.value?.focus())
      } else if (lastFocused) {
        lastFocused.focus?.()
        lastFocused = null
      }
    },
    { immediate: true },
  )

  onBeforeUnmount(() => {
    document.removeEventListener('keydown', onKeydown)
    removeFromStack()
  })
}

/** 仅供测试：当前打开栈深度（防泄漏断言用） */
export function _modalA11yStackDepth(): number {
  return stack.length
}
