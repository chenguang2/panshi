<template>
  <nav v-if="visible" class="form-toc" aria-label="表单目录">
    <div class="form-toc-title">表单目录</div>
    <button
      v-for="item in items"
      :key="item.id"
      type="button"
      class="toc-item"
      :class="{ on: item.id === activeId }"
      @click="jump(item.id)"
    >
      {{ item.title }}
    </button>
  </nav>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

// 长表单锚点 TOC（frontend-power-features 批次③ / G13）：
// 右侧 sticky 目录 + scroll-spy 高亮 + 点击平滑滚动（reduced-motion 自动降级为即时跳转）。
// 阈值 = 条目数 ≥6 或容器滚动高 ≥2 屏（P-3 裁决）；阈值内不渲染（短表单零噪音）。
// 校验让位：宿主在校验定位滚动前调 suspend()，800ms 内 spy 不抢高亮（D3 共存约定）。
export interface FormTocItem {
  id: string
  title: string
}

const props = withDefaults(
  defineProps<{
    items: FormTocItem[]
    /** 滚动容器；缺省时向上找最近 .ant-drawer-body / .modal-body */
    container?: HTMLElement | null
  }>(),
  { container: null },
)

const containerEl = ref<HTMLElement | null>(null)
const activeId = ref('')
const visible = ref(false)
let suspendUntil = 0

function findContainer(): HTMLElement | null {
  if (props.container) return props.container
  // 不经自身 DOM 查找（nav 被 v-if 门住，自身 ref 在首次 measure 前不存在）
  return document.querySelector('.ant-drawer-body') ?? document.querySelector('.modal-body')
}

function measure(): void {
  const c = containerEl.value
  if (!c) {
    visible.value = false
    return
  }
  // P-3 阈值：分组/字段数 ≥6 或表体滚动高 ≥2 屏
  visible.value = props.items.length >= 6 || c.scrollHeight > c.clientHeight * 2
}

function onScroll(): void {
  if (Date.now() < suspendUntil) return
  const c = containerEl.value
  if (!c) return
  let current = ''
  for (const item of props.items) {
    const target = c.querySelector<HTMLElement>(`[id="${item.id}"]`)
    if (!target) continue
    // 相对容器顶的偏移 ≤ 当前滚动位 + 1/3 视高 → 视为已进入
    if (target.offsetTop - c.offsetTop <= c.scrollTop + c.clientHeight / 3) current = item.id
  }
  if (current) activeId.value = current
}

function jump(id: string): void {
  const c = containerEl.value
  if (!c) return
  const target = c.querySelector<HTMLElement>(`[id="${id}"]`)
  if (!target) return
  const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  c.scrollTo({ top: target.offsetTop - c.offsetTop - 8, behavior: reduced ? 'auto' : 'smooth' })
  activeId.value = id
}

/** 宿主校验定位滚动前调用：800ms 内 spy 不抢高亮 */
function suspend(): void {
  suspendUntil = Date.now() + 800
}

defineExpose({ suspend })

onMounted(() => {
  containerEl.value = findContainer()
  measure()
  containerEl.value?.addEventListener('scroll', onScroll, { passive: true })
  onScroll()
})

onBeforeUnmount(() => {
  containerEl.value?.removeEventListener('scroll', onScroll)
})
</script>

<style scoped>
.form-toc {
  width: 132px;
  flex-shrink: 0;
  border-left: 1px solid var(--border);
  padding: 10px 0 10px 10px;
  align-self: stretch;
}
.form-toc-title {
  font-size: 11px;
  font-family: var(--font-mono);
  color: var(--muted);
  margin-bottom: 6px;
}
.toc-item {
  display: block;
  width: 100%;
  text-align: left;
  border: none;
  background: none;
  border-left: 2px solid transparent;
  padding: 4px 8px;
  font-size: 11.5px;
  color: var(--muted);
  cursor: pointer;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.toc-item.on {
  color: var(--accent);
  border-left-color: var(--accent);
  background: var(--accent-bg);
  border-radius: 0 4px 4px 0;
}
</style>
