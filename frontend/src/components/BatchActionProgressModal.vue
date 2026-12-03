<template>
  <Teleport to="body">
    <div class="modal-overlay" :style="{ display: visible ? 'flex' : 'none', zIndex: 2000 }">
      <div ref="progressEl" tabindex="-1" role="dialog" aria-modal="true" class="modal" style="max-width: 860px">
        <div class="modal-header">
          <h2>{{ title }}</h2>
          <button class="modal-close" @click="$emit('update:visible', false)">&times;</button>
        </div>
        <div class="modal-body">
          <div
            style="
              max-height: 360px;
              overflow-y: auto;
              background: var(--bg);
              border: 1px solid var(--border);
              border-radius: var(--radius-md);
            "
          >
            <div v-for="item in items" :key="item.label" style="border-bottom: 1px solid var(--border)">
              <div
                class="batch-node-row"
                style="display: flex; align-items: center; gap: 8px; padding: 8px 10px; cursor: pointer"
                @click="$emit('toggle-expand', item.label)"
              >
                <span :style="{ color: statusColor(item.status), flexShrink: 0 }">{{ statusIcon(item.status) }}</span>
                <!-- 身份列：节点域是 IP，上游/路由域是名称；同一套 mono/110px 样式，长名称折行不裁剪 -->
                <span
                  style="
                    font-family: var(--font-mono);
                    font-size: 12px;
                    color: var(--fg);
                    min-width: 110px;
                    overflow-wrap: anywhere;
                  "
                  >{{ item.label }}</span
                >
                <span style="font-size: 12px; color: var(--muted)">{{ statusText(item.status) }}</span>
                <span style="margin-left: auto; color: var(--muted); font-size: 11px">{{
                  expandedKey === item.label ? '收起 ▴' : '详情 ▾'
                }}</span>
              </div>
              <div v-if="expandedKey === item.label" style="padding: 4px 12px 10px">
                <div
                  style="
                    background: #1e1e1e;
                    color: #d4d4d4;
                    padding: 8px;
                    border-radius: 4px;
                    font-family: var(--font-mono);
                    font-size: 11px;
                    line-height: 1.6;
                    max-height: 200px;
                    overflow-y: auto;
                  "
                >
                  <div v-if="item.rc !== undefined">返回码 (rc): {{ item.rc }}</div>
                  <div v-for="(l, i) in item.logs" :key="i" style="white-space: pre-wrap">{{ l }}</div>
                </div>
              </div>
            </div>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-primary" @click="$emit('update:visible', false)">确定</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useModalA11y } from '@/composables/useModalA11y'
interface BatchProgressItem {
  /** 逐项身份标签：节点域为节点 IP，上游/路由域为资源名称（不是地址） */
  label: string
  status: 'pending' | 'running' | 'success' | 'error'
  logs: string[]
  rc?: number
}

const props = defineProps<{
  visible: boolean
  title: string
  items: BatchProgressItem[]
  expandedKey: string | null
}>()

defineEmits<{
  'update:visible': [value: boolean]
  'toggle-expand': [label: string]
}>()

function statusIcon(status: string): string {
  if (status === 'success') return '✅'
  if (status === 'error') return '❌'
  if (status === 'running') return '🔄'
  return '⏳'
}

function statusText(status: string): string {
  if (status === 'success') return '成功'
  if (status === 'error') return '失败'
  if (status === 'running') return '执行中'
  return '等待中'
}

function statusColor(status: string): string {
  if (status === 'success') return 'var(--success)'
  if (status === 'error') return 'var(--danger)'
  if (status === 'running') return 'var(--accent)'
  return 'var(--muted)'
}

/** 弹窗可访问性（modal-a11y-shell 批次 2b）：Esc 只关最上层 + 焦点进/出 */
const progressEl = ref<HTMLElement | null>(null)
useModalA11y(() => props.visible, null, progressEl)
</script>
