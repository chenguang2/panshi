<template>
  <div class="modal-overlay" :style="{ display: visible ? 'flex' : 'none' }">
    <div
      ref="confirmEl"
      tabindex="-1"
      role="dialog"
      aria-modal="true"
      class="modal modal-wide"
      style="max-width: 600px"
    >
      <div class="modal-header">
        <h2>{{ title }}</h2>
        <button class="modal-close" @click="handleCancel">&times;</button>
      </div>

      <div class="modal-body">
        <!-- Loading state -->
        <div v-if="loading" class="modal-state">
          <div class="spinner"></div>
          <p class="state-text">正在加载节点列表...</p>
        </div>

        <!-- Error state -->
        <div v-else-if="error" class="modal-state">
          <p class="error-text">{{ error }}</p>
          <button class="btn btn-secondary" @click="fetchNodes">重新加载</button>
        </div>

        <!-- Node list -->
        <template v-else>
          <!-- M5：当前已有版本时说明本次发布将创建新版本（可选参数，未传/未发布不显示该行） -->
          <div v-if="versionHintText" class="version-hint">{{ versionHintText }}</div>
          <!-- static-resources-ux-close-loop 9.1：资源摘要行（可选，静态资源域传入；不复用 version-hint 行） -->
          <div v-if="resourceSummary" class="resource-summary">{{ resourceSummary }}</div>
          <!-- global-rule-ux-close-loop 5.2：全量取数成功但集群无节点 → 指路文案（不再只留空列表 + 永久禁用确认键） -->
          <div v-if="nodes.length === 0" class="modal-state">
            <p class="state-text">该集群暂无节点，无法发布；请先在「节点管理」添加节点</p>
          </div>
          <template v-else>
            <div class="selection-bar">
              <span class="selection-links">
                <a class="action-link" @click="selectAll">全选</a>
                <span class="divider-vertical">|</span>
                <a class="action-link" @click="clearAll">取消全选</a>
              </span>
              <span class="selection-count">
                已选择 {{ selectedNodeIds.length }} 个在线节点<template v-if="offlineCount > 0"
                  >（{{ offlineCount }} 个离线不可选）</template
                >
              </span>
            </div>

            <div class="node-list">
              <div
                v-for="node in nodes"
                :key="node.id"
                :class="['node-row', { 'node-row--offline': node.status !== 1 }]"
              >
                <label class="checkbox-label">
                  <input
                    type="checkbox"
                    :checked="isSelected(node.id)"
                    :disabled="node.status !== 1"
                    @change="toggleNode(node.id)"
                  />
                  <span class="node-address">{{ node.ip }}:{{ node.management_port }}</span>
                  <span
                    class="node-status-tag"
                    :style="{
                      color: node.status === 1 ? '#52c41a' : '#999',
                      borderColor: node.status === 1 ? '#52c41a' : '#d9d9d9',
                    }"
                  >
                    {{ node.status === 1 ? '在线' : '离线' }}
                  </span>
                </label>
              </div>
            </div>

            <div v-if="selectedNodeIds.length === 0 && nodes.length > 0" class="hint-text">请至少选择 1 个节点</div>
          </template>
        </template>

        <!-- static-resources-ux-close-loop 9.2：覆盖预警（可选，确认键上方） -->
        <div v-if="overwriteWarning" class="overwrite-warning">{{ overwriteWarning }}</div>
      </div>

      <div class="modal-footer">
        <button class="btn btn-secondary" @click="handleCancel">取消</button>
        <button class="btn btn-primary" :disabled="selectedNodeIds.length === 0" @click="handleConfirm">
          确认发布
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { fetchAllClusterNodes } from '@/composables/useClusterUtils'
import { useModalA11y } from '@/composables/useModalA11y'

interface NodeItem {
  id: number
  ip: string
  service_port: number
  management_port: number
  edge_path: string
  status: number
}

const props = defineProps<{
  visible: boolean
  title: string
  clusterId: number
  /** 当前已发布版本号：非空正数时显示「本次发布将创建新版本 v(N+1)」；未发布不传/传 null（M5 可选参数） */
  currentVersion?: number | null
  /** 资源摘要行（可选；传入时显示在节点列表上方，static-resources-ux-close-loop 9.1） */
  resourceSummary?: string
  /** 覆盖预警（可选；danger 色一行，确认键上方，9.2） */
  overwriteWarning?: string
  /** static-resources-ux-close-loop 7.3：重发失败节点预选（节点 id 集合）；
   * 不传/空数组 = 默认全选在线节点（行为不变） */
  preselectedNodeIds?: number[]
}>()

const emit = defineEmits<{
  'update:visible': [value: boolean]
  confirm: [nodeIds: number[]]
  cancel: []
}>()

const nodes = ref<NodeItem[]>([])
const selectedNodeIds = ref<number[]>([])
const loading = ref(false)
const error = ref<string | null>(null)

const versionHintText = computed(() =>
  props.currentVersion && props.currentVersion > 0 ? `本次发布将创建新版本 v${props.currentVersion + 1}` : '',
)

// static-resources-ux-close-loop 4.4：计数改为「已选择 N 个在线节点（M 个离线不可选）」，
// M = 离线节点数（禁选不勾，selectedNodeIds 恒不含离线节点）
const offlineCount = computed(() => nodes.value.filter((n) => n.status !== 1).length)

watch(
  () => props.visible,
  (newVal) => {
    if (newVal) {
      selectedNodeIds.value = []
      error.value = null
      fetchNodes()
    }
  },
)

const fetchNodes = async (): Promise<void> => {
  loading.value = true
  error.value = null
  try {
    // 全量取数统一走共享工具（route-management-ux-batch1 组2）：分页循环拉取，
    // >500 节点集群不再被单页 500 静默截断；任一页失败整体抛错（进下方错误态 + 重新加载），
    // 不以部分清单静默继续
    nodes.value = await fetchAllClusterNodes<NodeItem>(props.clusterId)
    // 7.1（publish-node-select）：open 默认选中全部在线节点；离线节点保持禁选不勾。
    // static-resources-ux-close-loop 7.3：传 preselectedNodeIds 时仅预选集合内的在线节点
    // （重发失败节点）；不传/空数组保持默认全选在线，其它域行为不变
    const pre = props.preselectedNodeIds
    selectedNodeIds.value = nodes.value
      .filter((n) => n.status === 1 && (!pre || pre.length === 0 || pre.includes(n.id)))
      .map((n) => n.id)
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } }; message?: string }
    error.value = err?.response?.data?.detail || err?.message || '加载节点列表失败'
  } finally {
    loading.value = false
  }
}

const isSelected = (nodeId: number): boolean => {
  return selectedNodeIds.value.includes(nodeId)
}

const toggleNode = (nodeId: number): void => {
  const idx = selectedNodeIds.value.indexOf(nodeId)
  if (idx >= 0) {
    selectedNodeIds.value.splice(idx, 1)
  } else {
    selectedNodeIds.value.push(nodeId)
  }
}

const selectAll = (): void => {
  selectedNodeIds.value = nodes.value.filter((n) => n.status === 1).map((n) => n.id)
}

const clearAll = (): void => {
  selectedNodeIds.value = []
}

const handleConfirm = (): void => {
  if (selectedNodeIds.value.length === 0) return
  emit('confirm', [...selectedNodeIds.value])
}

const handleCancel = (): void => {
  emit('cancel')
}

const handleOpenChange = (open: boolean): void => {
  if (!open) {
    emit('update:visible', false)
  }
}

/** 弹窗可访问性（modal-a11y-shell 批次 2b）：Esc 只关最上层 + 焦点进/出 */
const confirmEl = ref<HTMLElement | null>(null)
useModalA11y(() => props.visible, handleCancel, confirmEl)
</script>

<style scoped>
/* ── Buttons ── */
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 6px 16px;
  border-radius: var(--radius-sm);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.15s;
  border: 1px solid transparent;
  font-family: var(--font-body);
  line-height: 1.5;
}
.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.btn-primary {
  background: var(--accent);
  color: #fff;
  border-color: var(--accent);
}
.btn-primary:hover:not(:disabled) {
  opacity: 0.9;
}
.btn-secondary {
  background: var(--surface);
  color: var(--fg);
  border-color: var(--border);
}
.btn-secondary:hover:not(:disabled) {
  border-color: var(--accent);
  color: var(--accent);
}

/* ── Loading/Error state ── */
.modal-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 48px 0;
  gap: 16px;
}

.state-text {
  margin: 0;
  color: var(--muted);
  font-size: 14px;
}

.error-text {
  margin: 0 0 8px;
  color: var(--danger);
  font-size: 14px;
}

/* CSS spinner */
.spinner {
  width: 24px;
  height: 24px;
  border: 2px solid var(--border);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

/* ── Selection bar ── */
.version-hint {
  margin-bottom: 12px;
  padding: 8px 10px;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  font-size: 12px;
  color: var(--fg);
}

/* static-resources-ux-close-loop 9.1：资源摘要行（样式与 version-hint 同族） */
.resource-summary {
  margin-bottom: 12px;
  padding: 8px 10px;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  font-size: 12px;
  color: var(--fg);
}

/* static-resources-ux-close-loop 9.2：覆盖预警（确认键上方） */
.overwrite-warning {
  margin-top: 8px;
  color: var(--danger);
  font-size: 13px;
}

.selection-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border);
}

.selection-links {
  display: flex;
  align-items: center;
  gap: 0;
}

.action-link {
  color: var(--accent);
  cursor: pointer;
  font-size: 13px;
  line-height: 1;
  text-decoration: none;
  user-select: none;
}

.action-link:hover {
  color: var(--accent);
}

.divider-vertical {
  margin: 0 8px;
  color: var(--border);
  font-size: 13px;
  line-height: 1;
}

.selection-count {
  color: var(--muted);
  font-size: 13px;
}

/* ── Node list ── */
.node-list {
  max-height: 360px;
  overflow-y: auto;
  margin-bottom: 4px;
}

.node-row {
  display: flex;
  align-items: center;
  padding: 8px 4px;
  border-radius: var(--radius-sm);
  transition: background-color 0.2s;
}

.node-row:not(.node-row--offline):hover {
  background-color: var(--bg);
}

.node-row--offline {
  cursor: not-allowed;
}

.checkbox-label {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--fg);
  cursor: pointer;
  flex: 1;
}
.checkbox-label input[type='checkbox'] {
  width: 16px;
  height: 16px;
  accent-color: var(--accent);
}
.node-row--offline .checkbox-label {
  cursor: not-allowed;
}
.node-row--offline .node-address {
  color: var(--muted);
}

.node-address {
  font-size: 14px;
  font-family: var(--font-mono);
  margin-right: 8px;
}

.node-status-tag {
  display: inline-block;
  padding: 1px 7px;
  border-radius: 3px;
  font-size: 11px;
  font-family: var(--font-mono);
  line-height: 1.5;
  border: 1px solid;
}

.hint-text {
  margin-top: 8px;
  color: var(--muted);
  font-size: 13px;
  text-align: center;
}
</style>
