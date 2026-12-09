<template>
  <div v-if="visible" class="gs-overlay" @mousedown.self="close">
    <div class="gs-panel">
      <div class="gs-input-row">
        <SearchOutlined class="gs-input-icon" />
        <input
          ref="inputRef"
          v-model="query"
          class="gs-input"
          type="text"
          placeholder="搜索页面或动作：名称 / 集群 / 关键词…"
          @keydown.down.prevent="move(1)"
          @keydown.up.prevent="move(-1)"
          @keydown.enter.prevent="go(activeIndex)"
          @keydown.esc.prevent="close"
        />
        <span class="gs-esc-hint">Esc</span>
      </div>
      <div ref="listRef" class="gs-results">
        <template v-for="group in groups" :key="group.key">
          <div class="gs-section-header">
            <span>{{ group.label }}</span>
            <span>{{ group.items.length }} 项</span>
          </div>
          <button
            v-for="item in group.items"
            :key="item.key"
            type="button"
            class="gs-item"
            :class="{ 'gs-item-active': item.flatIndex === activeIndex }"
            @mouseenter="activeIndex = item.flatIndex"
            @click="go(item.flatIndex)"
          >
            <span class="gs-item-title">{{ item.title }}</span>
            <span class="gs-item-section">{{ item.sub }}</span>
          </button>
        </template>
        <div v-if="!flatItems.length" class="gs-empty">无匹配结果</div>
      </div>
      <div class="gs-footer">↑↓ 选择 · Enter 执行 · Ctrl+K 呼出/关闭</div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { SearchOutlined } from '@ant-design/icons-vue'
import { collectNavEntries, filterNavEntries, type NavEntry } from '@/router/navMeta'
import { collectCommands, filterCommands, filterCommandsByFeature, type PaiCommand } from '@/utils/commandRegistry'
import api from '@/api'
import { useFeaturesStore } from '@/stores/features'

const router = useRouter()
const featuresStore = useFeaturesStore()
const visible = ref(false)
const query = ref('')
const activeIndex = ref(0)
const inputRef = ref<HTMLInputElement | null>(null)
const listRef = ref<HTMLElement | null>(null)

const allEntries = collectNavEntries(router)

// ── 动作命令（frontend-power-features D-1：集中注册表；集群清单懒加载 + 模块级缓存）──
const commands = ref<PaiCommand[]>([])
let clustersLoaded = false
async function ensureCommands(): Promise<void> {
  if (clustersLoaded) return
  clustersLoaded = true
  try {
    const { data } = await api.get<{ items: Array<{ id: number; name: string }> }>('/clusters', {
      params: { page: 1, page_size: 500 },
    })
    commands.value = filterCommandsByFeature(
      collectCommands((data.items ?? []).map((c) => ({ id: c.id, name: c.name }))),
      (f) => featuresStore.has(f),
    )
  } catch {
    commands.value = filterCommandsByFeature(collectCommands([]), (f) => featuresStore.has(f)) // 集群拉取失败仍保留非集群类动作
  }
}

const navResults = computed<NavEntry[]>(() =>
  query.value.trim() ? filterNavEntries(allEntries, query.value) : allEntries,
)
const cmdResults = computed<PaiCommand[]>(() =>
  query.value.trim() ? filterCommands(commands.value, query.value) : commands.value,
)

interface FlatItem {
  key: string
  title: string
  sub: string
  flatIndex: number
  kind: 'page' | 'command'
  page?: NavEntry
  cmd?: PaiCommand
}

// 页面段在前、动作段在后（P-1 裁决：既有行为优先）
const flatItems = computed<FlatItem[]>(() => [
  ...navResults.value.map((e, i) => ({
    key: `page-${e.name}`,
    title: e.title,
    sub: e.section,
    flatIndex: i,
    kind: 'page' as const,
    page: e,
  })),
  ...cmdResults.value.map((c, i) => ({
    key: `cmd-${c.id}`,
    title: c.title,
    sub: '动作',
    flatIndex: navResults.value.length + i,
    kind: 'command' as const,
    cmd: c,
  })),
])

const groups = computed(() => [
  { key: 'pages', label: '页面', items: flatItems.value.filter((f) => f.kind === 'page') },
  { key: 'actions', label: '动作', items: flatItems.value.filter((f) => f.kind === 'command') },
])

watch(flatItems, () => {
  activeIndex.value = 0
})

watch(visible, async (v) => {
  if (v) {
    void ensureCommands()
    await nextTick()
    inputRef.value?.focus()
  }
})

function open(): void {
  query.value = ''
  activeIndex.value = 0
  visible.value = true
}

function close(): void {
  visible.value = false
}

function move(delta: number): void {
  const len = flatItems.value.length
  if (!len) return
  activeIndex.value = (activeIndex.value + delta + len) % len
  nextTick(() => {
    const el = listRef.value?.querySelector<HTMLElement>('.gs-item-active')
    el?.scrollIntoView({ block: 'nearest' })
  })
}

function go(index: number): void {
  const item = flatItems.value[index]
  if (!item) return
  close()
  if (item.kind === 'page' && item.page) {
    void router.push(item.page.path)
  } else if (item.cmd) {
    item.cmd.run((path) => void router.push(path))
  }
}

function onGlobalKeydown(e: KeyboardEvent): void {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    if (visible.value) {
      close()
    } else {
      open()
    }
  }
}

onMounted(() => window.addEventListener('keydown', onGlobalKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onGlobalKeydown))

defineExpose({ open })
</script>

<style scoped>
.gs-overlay {
  position: fixed;
  inset: 0;
  /* 全站命令面板（Ctrl+K）：全屏浮层，语义上必须压过 antd 弹窗/抽屉（2000）与自绘遮罩，
     又不能压过 toast（3000）→ 取阶梯的弹层档 2100（面板内只有原生 input/button，
     无 antd 下拉/日期等弹层，与同档无冲突）。阶梯见 src/style.css「浮层层级阶梯」。 */
  z-index: 2100;
  background: oklch(0% 0 0 / 40%);
  display: flex;
  justify-content: center;
  align-items: flex-start;
  padding-top: 12vh;
}

.gs-panel {
  width: min(560px, 92vw);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-lg);
  overflow: hidden;
}

.gs-input-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 14px;
  height: 48px;
  border-bottom: 1px solid var(--border);
}

.gs-input-icon {
  color: var(--muted);
  font-size: 15px;
}

.gs-input {
  flex: 1;
  border: none;
  outline: none;
  background: transparent;
  font-size: 14px;
  color: var(--fg);
}

.gs-input::placeholder {
  color: var(--muted);
}

.gs-esc-hint {
  font-size: 11px;
  color: var(--muted);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 1px 6px;
}

.gs-results {
  max-height: 380px;
  overflow-y: auto;
  padding: 6px;
}

.gs-section-header {
  display: flex;
  justify-content: space-between;
  padding: 8px 10px 4px;
  font-size: 11px;
  font-family: var(--font-mono);
  color: var(--muted);
}

.gs-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  padding: 10px 12px;
  border: none;
  background: transparent;
  border-radius: var(--radius-md);
  cursor: pointer;
  text-align: left;
}

.gs-item-active {
  background: var(--accent-bg);
}

.gs-item-title {
  font-size: 14px;
  color: var(--fg);
}

.gs-item-active .gs-item-title {
  color: var(--accent);
  font-weight: 500;
}

.gs-item-section {
  font-size: 11px;
  color: var(--muted);
  flex-shrink: 0;
}

.gs-empty {
  padding: 24px 0;
  text-align: center;
  font-size: 13px;
  color: var(--muted);
}

.gs-footer {
  padding: 8px 14px;
  border-top: 1px solid var(--border);
  font-size: 11px;
  color: var(--muted);
}
</style>
