<template>
  <div v-if="visible" class="render-hint">
    已全部加载（共 {{ total }} {{ unit }}）；数据量较大，建议用搜索或分组收窄
  </div>
</template>

<script setup lang="ts">
/**
 * 数据量收窄提示（openspec: page-size-policy 批 P0 / design D3）。
 *
 * 历史写法把「分页上限 500」当截断依据，取全量后仍显示「仅显示前 500 个」的假文案。
 * 现在：数据已经全部加载（分页循环），本条只是渲染层面的建议——条数达到
 * `RENDER_HINT_THRESHOLD`（与分页上限解耦）时提示用户收窄筛选。
 */
import { computed } from 'vue'
import { RENDER_HINT_THRESHOLD } from '@/constants'

const props = withDefaults(defineProps<{ total: number; unit?: string }>(), { unit: '条' })

const visible = computed(() => props.total >= RENDER_HINT_THRESHOLD)
</script>

<style scoped>
.render-hint {
  width: 100%;
  text-align: center;
  padding: 12px 0;
  font-size: 12px;
  color: var(--muted);
}
</style>
