<template>
  <div class="backup-management">
    <PageHeader
      title="备份与容灾"
      description="SQLite 定时备份推送到多个远端位置，支持容灾恢复；全局策略与备份位置在此集中管理。"
    >
      <template #stats>
        <PageStatBadges :items="headerStatItems" />
      </template>
    </PageHeader>
    <DbBackupCard :initial-wizard="openWizardOnMount" @metrics="onCardMetrics" />
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'
import PageStatBadges from '@/components/PageStatBadges.vue'
import DbBackupCard from '@/components/DbBackupCard.vue'

const route = useRoute()

/** 灾难恢复入口深链：数据库管理页「灾难恢复」跳转 /backup-management?wizard=1，挂载即打开恢复向导 */
const openWizardOnMount = computed(() => route.query.wizard === '1' || route.query.wizard === 'true')

/** 工作台卡上报的统计（D7）：位置数 + 推送异常的启用位置数（健康点数据源同款，取当前已加载数据集） */
const cardMetrics = ref({ targetCount: 0, unhealthyCount: 0 })

function onCardMetrics(payload: { targetCount: number; unhealthyCount: number }): void {
  cardMetrics.value = payload
}

/**
 * 页头统计徽标（至多两枚）：首枚「N 个备份位置」accent（位置数）；
 * 第二枚「K 个位置推送异常」bad（启用位置中最近推送失败个数），无异常不渲染。
 */
const headerStatItems = computed(() => {
  const items: Array<{ value: number | string; label: string; tone?: 'accent' | 'ok' | 'warn' | 'bad' }> = [
    { value: cardMetrics.value.targetCount, label: '个备份位置' },
  ]
  if (cardMetrics.value.unhealthyCount > 0) {
    items.push({ value: cardMetrics.value.unhealthyCount, label: '个位置推送异常', tone: 'bad' })
  }
  return items
})
</script>

<style scoped>
/* 页面容器只做纵向布局与间距（数据库管理页同款派系；内容左右边界由布局层统一控制） */
.backup-management {
  display: flex;
  flex-direction: column;
  gap: 20px;
}
</style>
