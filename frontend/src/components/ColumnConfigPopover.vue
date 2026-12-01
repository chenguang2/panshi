<script setup lang="ts">
import { computed } from 'vue'
import { CaretDownOutlined } from '@ant-design/icons-vue'
import StrokeIcon from '@/components/StrokeIcon.vue'

interface ColumnDef {
  key: string
  title: string
}

const props = defineProps<{
  allColumns: ColumnDef[]
  /** 「操作按钮」勾选组（无行动作按钮集的页面不传，整节不渲染） */
  allActions?: ColumnDef[]
  /** 开启「重置列宽」入口（cluster-tab-column-personalization）：仅接入了列宽个性化的表格开启 */
  widthResettable?: boolean
}>()

defineEmits<{
  (e: 'reset-widths'): void
}>()

const open = defineModel<boolean>('open', { required: true })
const columns = defineModel<string[]>('columns', { required: true })
/** 行内动作勾选（无该区的页面可不绑 v-model，组件本地态兜底） */
const actions = defineModel<string[]>('actions', { default: () => [] })
const searchVisible = defineModel<boolean>('search', { default: true })

const actionItems = computed(() => props.allActions ?? [])

// ── 列配置弹窗单一实现（column-config-popover-unification，2026-12-01）──
// 基线解剖 = 节点管理形态（AGENTS #79）：显示字段 → [操作按钮] → 搜索 →
// .pop-hint-line 图标提示行（含列序半句——8 个消费方表格全部支持拖宽+拖序）→
// 重置列宽（紧随提示行左对齐）。触发按钮（sliders + 列配置 + ▾）由默认插槽内建，
// 消费方不再各自复制。全站 8 页消费：节点/上游/路由/Edge 自启动/用户/审计/节点任务/中继。
</script>

<template>
  <a-popover v-model:open="open" trigger="click" placement="bottomRight">
    <template #title>选择显示列</template>
    <template #content>
      <div style="min-width: 400px">
        <div style="font-weight: 500; margin-bottom: 8px">显示字段</div>
        <a-checkbox-group v-model:value="columns">
          <div style="display: flex; flex-wrap: wrap; gap: 8px">
            <div v-for="col in allColumns" :key="col.key" style="margin-bottom: 4px">
              <a-checkbox :value="col.key">{{ col.title }}</a-checkbox>
            </div>
          </div>
        </a-checkbox-group>
        <template v-if="actionItems.length">
          <a-divider style="margin: 12px 0" />
          <div style="font-weight: 500; margin-bottom: 8px">操作按钮</div>
          <a-checkbox-group v-model:value="actions">
            <div style="display: flex; flex-wrap: wrap; gap: 8px">
              <div v-for="btn in actionItems" :key="btn.key" style="margin-bottom: 4px">
                <a-checkbox :value="btn.key">{{ btn.title }}</a-checkbox>
              </div>
            </div>
          </a-checkbox-group>
        </template>
        <a-divider style="margin: 12px 0" />
        <div style="font-weight: 500; margin-bottom: 8px">搜索</div>
        <a-checkbox v-model:checked="searchVisible">显示搜索框</a-checkbox>
        <template v-if="props.widthResettable">
          <a-divider style="margin: 12px 0" />
          <div class="pop-hint-line">
            <StrokeIcon name="resizeH" :size="13" />
            <span>拖动表头右缘可调整列宽，拖动表头整格可调整列序</span>
          </div>
          <button type="button" class="btn btn-primary btn-sm" @click="$emit('reset-widths')">重置列宽</button>
        </template>
      </div>
    </template>
    <slot>
      <button type="button" class="btn btn-secondary btn-sm">
        <StrokeIcon name="sliders" :size="13" />
        列配置
        <CaretDownOutlined style="font-size: 10px" />
      </button>
    </slot>
  </a-popover>
</template>
