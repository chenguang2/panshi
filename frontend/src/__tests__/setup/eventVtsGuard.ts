/**
 * Vue 3.5 事件 invoker #9862 时间戳去重守卫的测试环境免疫（vitest-test-hygiene 批 2）。
 *
 * 机制（证据链见 openspec/changes/vitest-test-hygiene/tasks.md 批 1.1 与
 * docs/refactoring/vitest-flakiness-investigation-2026-12-07.md）：
 * runtime-dom `createInvoker` 在挂载瞬间打点 `invoker.attached = getNow()`；事件派发时守卫
 * `if (!e._vts) e._vts = Date.now(); else if (e._vts <= invoker.attached) return` ——
 * 当「mount → flushPromises → click」之间墙钟同 tick（WSL2 时钟粗粒度）或回跳时，
 * handler 被静默跳过：无告警、元素/绑定健康、断言踩空 → 全量轮换假红。
 *
 * 此处对所有派发事件预盖未来 `_vts`，使守卫恒不触发。测试环境下去重无意义
 * （VTU trigger 每次派发都创建新 Event 对象，不存在同对象重派发）。
 */
type VtsEvent = Event & { _vts?: number }
type PatchedDispatch = typeof EventTarget.prototype.dispatchEvent & { __vtsGuarded?: boolean }

const nativeDispatch = EventTarget.prototype.dispatchEvent as PatchedDispatch

if (!nativeDispatch.__vtsGuarded) {
  const guarded = function (this: EventTarget, event: Event) {
    ;(event as VtsEvent)._vts = Date.now() + 3_600_000 // 恒大于任何 invoker.attached（≤ 当前时刻）
    return nativeDispatch.call(this, event)
  } as PatchedDispatch
  guarded.__vtsGuarded = true
  EventTarget.prototype.dispatchEvent = guarded
}
