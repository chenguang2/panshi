<template>
  <Teleport to="body">
    <div class="modal-overlay" :style="{ display: visible ? 'flex' : 'none' }">
      <div ref="drawerEl" tabindex="-1" role="dialog" aria-modal="true" class="modal" style="max-width: 600px">
        <div class="modal-header">
          <h2>查看全局规则 - {{ config?.name }}</h2>
          <button class="modal-close" @click="$emit('update:visible', false)">&times;</button>
        </div>
        <div class="modal-body">
          <div v-if="config">
            <a-descriptions :column="1" bordered :label-style="{ width: '140px' }">
              <a-descriptions-item label="名称">{{ config.name }}</a-descriptions-item>
              <a-descriptions-item label="描述">{{ config.description || '-' }}</a-descriptions-item>
              <a-descriptions-item label="状态">
                <a-tag v-if="config.current_version" color="green">已发布</a-tag>
                <a-tag v-else color="orange">未发布</a-tag>
              </a-descriptions-item>
              <a-descriptions-item label="版本" v-if="config.current_version"
                >v{{ config.current_version }}</a-descriptions-item
              >
            </a-descriptions>
            <a-divider>插件配置</a-divider>
            <pre class="config-preview">{{ JSON.stringify(config.plugins, null, 2) }}</pre>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="$emit('update:visible', false)">关闭</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useModalA11y } from '@/composables/useModalA11y'
const props = defineProps<{
  visible: boolean
  config: any | null
}>()

const emit = defineEmits<{
  'update:visible': [value: boolean]
}>()

/** 弹窗可访问性（modal-a11y-shell 批次 2b）：Esc 只关最上层 + 焦点进/出 */
const drawerEl = ref<HTMLElement | null>(null)
useModalA11y(
  () => props.visible,
  () => emit('update:visible', false),
  drawerEl,
)
</script>

<style scoped>
.config-preview {
  font-size: 12px;
  white-space: pre-wrap;
  background: var(--bg);
  padding: 12px;
  border-radius: var(--radius-sm);
  max-height: 400px;
  overflow-y: auto;
  border: 1px solid var(--border);
  font-family: var(--font-mono);
}
</style>
