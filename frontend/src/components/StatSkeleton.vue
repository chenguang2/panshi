<script setup lang="ts">
// 指标卡骨架（feedback-components G7）：Dashboard 大数统计首载占位。
// 容器复用 .dash-stats（与真实统计卡同网格几何）。样式单点 = style.css 的 .sk-stat 块。
withDefaults(defineProps<{ count?: number }>(), { count: 4 })
</script>

<template>
  <div class="dash-stats" role="status" aria-label="加载中">
    <div v-for="i in count" :key="i" class="sk-stat">
      <span class="skel" style="width: 40%; height: 22px" />
      <span class="skel" style="width: 60%; height: 12px" />
    </div>
  </div>
</template>
