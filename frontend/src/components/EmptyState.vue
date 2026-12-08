<template>
  <div class="empty5" role="status">
    <div class="e-icon">
      <slot name="icon"><StrokeIcon :name="icon" :size="20" /></slot>
    </div>
    <div class="e-title">{{ title }}</div>
    <div v-if="description" class="e-sub">{{ description }}</div>
    <div v-if="hasActions" class="e-actions"><slot /></div>
    <div v-else-if="ctaText" class="e-actions">
      <button
        class="btn"
        :class="ctaVariant === 'primary' ? 'btn-primary' : 'btn-secondary'"
        type="button"
        @click="$emit('action')"
      >
        {{ ctaText }}
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, useSlots } from 'vue'
import StrokeIcon, { type StrokeIconName } from './StrokeIcon.vue'

/**
 * 全站空态单点（central-management-parity 批次 C 建立；feedback-components 批次②扩展）。
 *
 * 解剖 = 设计原语 `.empty5`（docs/ui/Live-Artifact-5/proposal-c/theme.css:2345-2349）：
 * 52px 虚线圆图标 → 13px/600 标题 → 12.5px muted 说明 → 动作区（gap 8）。
 * **数值不在本组件重复声明**——`src/style.css` 的 `.empty5` 是该原语的唯一实现，
 * 此处只补两处组件级差异：① 占满空态容器（卡片网格 / 表格占位格）；② 图标颜色取 `var(--muted)`。
 *
 * 批次②扩展（feedback-components G9）：
 * - `ctaText` + `action` 事件：单按钮 CTA 快捷形态（默认 .btn-secondary，`ctaVariant: 'primary'` 切主按钮）；
 * - `#icon` 具名槽：自定义图标宿主（如 StreamProxyList 的箱体 SVG）替换默认 StrokeIcon；
 * - `role="status"`：读屏播报空态。
 * default 插槽仍是动作区的唯一入口（多按钮双形态宿主沿用）。
 */
withDefaults(
  defineProps<{
    /** 标题（必填）：说明「这里没有什么」 */
    title: string
    /** 说明：一句话讲清为什么为空 / 下一步做什么 */
    description?: string
    /** 图标名（StrokeIcon 既有图标名，默认 inbox） */
    icon?: StrokeIconName
    /** 单按钮 CTA 文案（与 default 插槽动作区互斥：有 default 插槽时忽略） */
    ctaText?: string
    /** CTA 按钮档位（默认 secondary） */
    ctaVariant?: 'primary' | 'secondary'
  }>(),
  { icon: 'inbox', ctaVariant: 'secondary' },
)

defineEmits<{ action: [] }>()

const slots = useSlots()

/**
 * 动作区「有内容」判定：过滤注释/空白文本 vnode（两者 type 均为 symbol）。
 * 仅凭 `$slots.default` 存在性判断会在「插槽里只有注释」时渲染出空的动作容器，
 * 多出 8px gap 的空白（#55 同源坑：模板层的条件必须按实际渲染内容判）。
 */
const hasActions = computed(() => (slots.default?.() ?? []).some((vnode) => typeof vnode.type !== 'symbol'))
</script>

<style scoped>
/* 空态原语数值单一来源 = src/style.css 的 .empty5/.e-*（见上方注释），这里只做组件级补丁 */
.empty5 {
  width: 100%;
}

.empty5 .e-icon {
  color: var(--muted);
}
</style>
