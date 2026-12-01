<script setup lang="ts">
import { Modal } from 'ant-design-vue'
import type { CSSProperties } from 'vue'

withDefaults(
  defineProps<{
    open: boolean
    title?: string
    width?: number | string
    /** 传 null 则隐藏底部按钮区（纯展示/进度弹窗） */
    footer?: 'default' | null
    okText?: string
    cancelText?: string
    okDisabled?: boolean
    okDanger?: boolean
    closable?: boolean
    /** 追加到 Modal 根节点的 class（进度弹窗执行中隐藏取消按钮用，stream-proxy-ux-review-fixes 4.4） */
    wrapClass?: string
    bodyStyle?: CSSProperties
    /** 头部元信息 chips（modal-universal-redesign，J 双栏语言）：竖排 mono，warn=红描边加重；空/未传不渲染 */
    metaChips?: { label: string; warn?: boolean }[]
  }>(),
  {
    title: '',
    width: 600,
    footer: 'default',
    okText: '确定',
    cancelText: '取消',
    okDisabled: false,
    okDanger: false,
    closable: true,
    metaChips: undefined,
  },
)

const emit = defineEmits<{
  (e: 'update:open', v: boolean): void
  (e: 'ok'): void
  (e: 'cancel'): void
}>()
</script>

<template>
  <!-- U1 保真封装：AntD Modal 复刻 modal-universal-redesign 定稿壳（品牌实底头/顶部对齐/大圆角），
       同时获得 ESC 关闭、焦点管理、层级管理等 AntD 机制。样式见 style.css 的 .app-modal。
       显式导入 Modal 组件（不依赖全局 Antd 注册，composable 中 h() 调用亦可用）。 -->
  <Modal
    :open="open"
    :width="width"
    :ok-text="okText"
    :cancel-text="cancelText"
    :ok-button-props="{ disabled: okDisabled, danger: okDanger }"
    :footer="footer === null ? null : undefined"
    :closable="closable"
    :body-style="bodyStyle"
    :class="wrapClass"
    class="app-modal"
    @update:open="(v: boolean) => emit('update:open', v)"
    @ok="emit('ok')"
    @cancel="emit('cancel')"
  >
    <template #title>
      <div class="app-modal-head">
        <span class="app-modal-head-title">{{ title }}</span>
        <div v-if="metaChips?.length" class="modal-meta">
          <span v-for="c in metaChips" :key="c.label" class="chip" :class="{ warn: c.warn }">{{ c.label }}</span>
        </div>
      </div>
    </template>
    <slot />
  </Modal>
</template>
