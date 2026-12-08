<script setup lang="ts">
// 表格骨架（feedback-components G7）：行高对齐真实表格几何（10px 内距 + 19px 条 ≈ 39.5px），
// 列宽走确定性渐变模式（快照稳定，禁 Math.random）。样式单点 = style.css 的 .tbl-sk 块。
withDefaults(
  defineProps<{
    rows?: number
    cols?: number
  }>(),
  { rows: 6, cols: 5 },
)

const WIDTH_PATTERN = [10, 22, 14, 30, 12, 18, 26, 8]
const colWidth = (i: number) => `${WIDTH_PATTERN[(i - 1) % WIDTH_PATTERN.length]}%`
</script>

<template>
  <div class="tbl-sk" role="status" aria-label="加载中">
    <div class="thead">
      <span v-for="i in cols" :key="i" class="skel" :style="{ width: colWidth(i) }" />
    </div>
    <div v-for="r in rows" :key="r" class="trow">
      <span v-for="i in cols" :key="i" class="skel" :style="{ width: colWidth(i) }" />
    </div>
  </div>
</template>
