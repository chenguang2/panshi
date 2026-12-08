<script setup lang="ts">
// 卡片网格骨架（feedback-components G7）：复用共享 .card-grid 容器类（#78 断点单点），
// 卡壳 = 头部双条 + 两行内容条。样式单点 = style.css 的 .sk-card 块。
withDefaults(defineProps<{ count?: number }>(), { count: 8 })
</script>

<template>
  <div class="card-grid" role="status" aria-label="加载中">
    <div v-for="i in count" :key="i" class="sk-card">
      <div class="sk-card-head">
        <span class="skel" style="width: 45%; height: 15px" />
        <span class="skel" style="width: 18%; height: 15px" />
      </div>
      <span class="skel sk-card-line" style="width: 70%" />
      <span class="skel sk-card-line" style="width: 55%" />
    </div>
  </div>
</template>
