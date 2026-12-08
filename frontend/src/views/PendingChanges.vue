<template>
  <div class="pc-page">
    <PageHeader title="待发布聚合" description="跨集群待发布内容一站式审阅与发布">
      <template #stats>
        <span class="ph-lite">待发布 {{ totalPending }}</span>
        <span class="ph-lite">集群 {{ clusters.length }}</span>
      </template>
      <template #actions>
        <button class="btn btn-secondary" :disabled="scanning" @click="loadAll">
          <StrokeIcon name="rotate" :size="13" />
          {{ scanning ? '扫描中…' : '刷新' }}
        </button>
      </template>
    </PageHeader>

    <!-- 平台级空态（全平台无 pending 时不渲染空带） -->
    <div v-if="!clustersLoading && loadedOnce && totalPending === 0" class="pc-empty">
      <EmptyState
        icon="check"
        title="全平台没有待发布内容"
        description="所有集群的配置均与 Edge 线上一致"
        cta-text="重新扫描"
        @action="loadAll"
      />
    </div>

    <div v-else class="pc-bands">
      <div v-for="band in bands" :key="band.clusterId" class="pc-band">
        <div class="pc-band-head" role="button" :aria-expanded="band.expanded" @click="band.expanded = !band.expanded">
          <span class="pc-cc" :class="band.rows.length ? '' : 'pc-cc-ok'"></span>
          <span class="pc-name">{{ band.clusterName }}</span>
          <span class="pc-meta">{{
            band.rows.length ? `${pendingDomainCount(band)} 域待发布` : '与 Edge 线上一致'
          }}</span>
          <span class="pc-head-right">
            <span v-if="band.rows.length" class="chip warn">{{ band.rows.length }} 条待发布</span>
            <span v-else-if="!band.loading" class="chip ok">已全部发布</span>
            <span class="pc-chev">{{ band.expanded ? '▾' : '▸' }}</span>
          </span>
        </div>
        <div v-if="band.expanded" class="pc-band-body">
          <div v-if="band.loading" class="pc-band-loading"><span class="pc-spin"></span> 正在扫描资源域…</div>
          <template v-else>
            <div v-for="row in band.rows" :key="row.key" class="pc-row">
              <span class="pc-dom-chip">{{ row.domainLabel }}</span>
              <span class="pc-nm">{{ row.name }}</span>
              <span class="pc-ver">{{ row.versionText }}</span>
              <span class="pc-act">
                <button v-if="row.diffable" class="link-btn" @click.stop="openDiff(row)">差异</button>
                <button class="op-pub" @click.stop="openPublish(row)">发布</button>
              </span>
            </div>
            <div v-for="d in band.failedDomains" :key="d" class="pc-row pc-row-fail">
              <span class="pc-dom-chip">{{ d }}</span>
              <span class="pc-fail-text">加载失败</span>
              <span class="pc-act">
                <button class="btn btn-sm" @click.stop="reloadBand(band)">重试</button>
              </span>
            </div>
            <div v-if="!band.rows.length && !band.failedDomains.length" class="pc-all-ok">
              ✓ 与 Edge 线上配置一致，无待发布内容
            </div>
          </template>
        </div>
      </div>
    </div>

    <PublishPreviewModal
      v-model:open="diffVisible"
      :cluster-id="diffRow?.clusterId ?? null"
      :resource-type="diffRow?.resourceType ?? 'route'"
      :resource-id="diffRow?.resourceId ?? null"
      :resource-name="diffRow?.name"
      @publish="diffRow && openPublish(diffRow)"
    />
    <PublishConfirmModal
      v-model:visible="confirmVisible"
      :title="publishingRow ? `发布${publishingRow.domainLabel}「${publishingRow.name}」` : ''"
      :cluster-id="publishingRow?.clusterId ?? 0"
      :current-version="publishingRow?.currentVersion ?? null"
      @confirm="onPublish"
      @cancel="confirmVisible = false"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import api from '@/api'
import { fetchAllApiPages } from '@/api/fullList'
import { executePublish } from '@/composables/useClusterUtils'
import PageHeader from '@/components/PageHeader.vue'
import StrokeIcon from '@/components/StrokeIcon.vue'
import EmptyState from '@/components/EmptyState.vue'
import PublishPreviewModal from '@/components/PublishPreviewModal.vue'
import PublishConfirmModal from '@/components/PublishConfirmModal.vue'
import { formatDateTime } from '@/utils/format'

// ── 待发布聚合页（frontend-power-features 批次③ / G5）──
// 纯前端聚合（D-3）：列表 pending_publish 为后端直出字段（#264 同一口径），逐带懒加载扫描。
// 发布编排 = useClusterUtils.executePublish 单一入口（#7）；差异 = PublishPreviewModal（#77）。

/** PublishPreviewModal 支持的差异类型（PUBLISH_PREVIEW_REGISTRY 七类 + dns_proxy 双形态） */
type PreviewResourceType =
  'route' | 'upstream' | 'stream_proxy' | 'plugin_config' | 'global_rule' | 'plugin_metadata' | 'ssl' | 'dns_proxy'

interface DomainDef {
  key: string
  label: string
  resourceType: string
  /** 该域是否可出差异预览（静态资源 zip 不在 PUBLISH_PREVIEW_REGISTRY，仅发布） */
  diffable: boolean
  listPath: (clusterId: number) => string
  publishPath: (clusterId: number, item: Record<string, unknown>) => string
  nameOf: (item: Record<string, unknown>) => string
  versionOf: (item: Record<string, unknown>) => number | null
}

const DOMAIN_DEFS: DomainDef[] = [
  {
    key: 'routes',
    label: '路由',
    resourceType: 'route',
    diffable: true,
    listPath: (c) => `/clusters/${c}/routes`,
    publishPath: (c, i) => `/clusters/${c}/routes/${i.id}/publish`,
    nameOf: (i) => String(i.name ?? ''),
    versionOf: (i) => (i.current_version as number) ?? null,
  },
  {
    key: 'upstreams',
    label: '上游',
    resourceType: 'upstream',
    diffable: true,
    listPath: (c) => `/clusters/${c}/upstreams`,
    publishPath: (c, i) => `/clusters/${c}/upstreams/${i.id}/publish`,
    nameOf: (i) => String(i.name ?? ''),
    versionOf: (i) => (i.current_version as number) ?? null,
  },
  {
    key: 'stream_proxies',
    label: '四层/DNS 代理',
    resourceType: '',
    diffable: true,
    listPath: (c) => `/clusters/${c}/stream-proxies`,
    // DNS 行（proxy_type === 'dns'）走 dns-proxies 路径（DnsUdpProxyList dnsApiPath 同源）
    publishPath: (c, i) =>
      i.proxy_type === 'dns'
        ? `/clusters/${c}/dns-proxies/${i.id}/publish`
        : `/clusters/${c}/stream-proxies/${i.id}/publish`,
    nameOf: (i) => String(i.name ?? ''),
    versionOf: (i) => (i.current_version as number) ?? null,
  },
  {
    key: 'plugin_configs',
    label: '插件组',
    resourceType: 'plugin_config',
    diffable: true,
    listPath: (c) => `/clusters/${c}/plugin_configs`,
    publishPath: (c, i) => `/clusters/${c}/plugin_configs/${i.id}/publish`,
    nameOf: (i) => String(i.name ?? ''),
    versionOf: (i) => (i.current_version as number) ?? null,
  },
  {
    key: 'global_rules',
    label: '全局规则',
    resourceType: 'global_rule',
    diffable: true,
    listPath: (c) => `/clusters/${c}/global_rules`,
    publishPath: (c, i) => `/clusters/${c}/global_rules/${i.id}/publish`,
    nameOf: (i) => String(i.name ?? ''),
    versionOf: (i) => (i.current_version as number) ?? null,
  },
  {
    key: 'plugin_metadata',
    label: '插件元数据',
    resourceType: 'plugin_metadata',
    diffable: true,
    listPath: (c) => `/clusters/${c}/plugin-metadata`,
    publishPath: (c, i) => `/clusters/${c}/plugin-metadata/${i.plugin_name}/publish`,
    nameOf: (i) => String(i.plugin_name ?? ''),
    versionOf: (i) => (i.current_version as number) ?? null,
  },
  {
    key: 'ssl',
    label: 'SSL 证书',
    resourceType: 'ssl',
    diffable: true,
    listPath: (c) => `/clusters/${c}/ssl`,
    publishPath: (c, i) => `/clusters/${c}/ssl/${i.id}/publish`,
    nameOf: (i) => String(i.name ?? ''),
    versionOf: (i) => (i.current_version as number) ?? null,
  },
  {
    key: 'static_resources',
    label: '静态资源',
    resourceType: 'static_resource',
    diffable: false,
    listPath: (c) => `/clusters/${c}/static-resources`,
    publishPath: (c, i) => `/clusters/${c}/static-resources/${i.id}/publish`,
    nameOf: (i) => String(i.name ?? ''),
    versionOf: (i) => (i.current_version as number) ?? null,
  },
]

interface PcRow {
  key: string
  domainKey: string
  domainLabel: string
  resourceType: PreviewResourceType
  diffable: boolean
  clusterId: number
  clusterName: string
  resourceId: string | number
  name: string
  currentVersion: number | null
  versionText: string
  apiEndpoint: string
}

interface PcBand {
  clusterId: number
  clusterName: string
  loading: boolean
  expanded: boolean
  rows: PcRow[]
  failedDomains: string[]
}

const clusters = ref<Array<{ id: number; name: string }>>([])
const clustersLoading = ref(false)
const loadedOnce = ref(false)
const scanning = ref(false)
const bands = ref<PcBand[]>([])

const totalPending = computed(() => bands.value.reduce((n, b) => n + b.rows.length, 0))

/** 带内待发布涉及的资源域数（band-head 副标题用） */
function pendingDomainCount(band: PcBand): number {
  return new Set(band.rows.map((r) => r.domainKey)).size
}

function resourceTypeOf(def: DomainDef, item: Record<string, unknown>): PreviewResourceType {
  if (def.resourceType) return def.resourceType as PreviewResourceType
  return item.proxy_type === 'dns' ? 'dns_proxy' : 'stream_proxy'
}

/** 版本列：无 updated_at 的行不渲染孤杠（真机走查 2026-12-08） */
function buildVersionText(ver: number | null, updatedAt: string): string {
  const ts = updatedAt ? formatDateTime(updatedAt) : ''
  return ts ? `v${ver ?? '-'} · ${ts}` : `v${ver ?? '-'}`
}

async function loadClusters(): Promise<void> {
  clustersLoading.value = true
  try {
    const { data } = await api.get<{ items: Array<{ id: number; name: string }> }>('/clusters', {
      params: { page: 1, page_size: 500 },
    })
    clusters.value = data.items ?? []
  } finally {
    clustersLoading.value = false
  }
}

async function loadBand(band: PcBand): Promise<void> {
  band.loading = true
  band.rows = []
  band.failedDomains = []
  const rows: PcRow[] = []
  const failed: string[] = []
  for (const def of DOMAIN_DEFS) {
    try {
      const items = await fetchAllApiPages<Record<string, unknown>>(def.listPath(band.clusterId))
      for (const item of items) {
        if (item.pending_publish !== true) continue
        const ver = def.versionOf(item)
        rows.push({
          key: `${def.key}-${String(item.id ?? item.plugin_name)}`,
          domainKey: def.key,
          domainLabel: def.label,
          resourceType: resourceTypeOf(def, item),
          diffable: def.diffable,
          clusterId: band.clusterId,
          clusterName: band.clusterName,
          resourceId: (item.id ?? item.plugin_name) as string | number,
          name: def.nameOf(item),
          currentVersion: ver,
          versionText: buildVersionText(ver, String(item.updated_at ?? '')),
          apiEndpoint: def.publishPath(band.clusterId, item),
        })
      }
    } catch {
      failed.push(def.label)
    }
  }
  band.rows = rows
  band.failedDomains = failed
  band.loading = false
}

/** 并发上限 4 的逐带扫描（D-3 懒加载节奏：带骨架渐进填充） */
async function scanBands(): Promise<void> {
  scanning.value = true
  const queue = [...bands.value]
  const workers = Array.from({ length: Math.min(4, queue.length) }, async () => {
    while (queue.length) {
      const band = queue.shift()
      if (band) await loadBand(band)
    }
  })
  await Promise.all(workers)
  scanning.value = false
}

async function loadAll(): Promise<void> {
  await loadClusters()
  bands.value = clusters.value.map((c) => ({
    clusterId: c.id,
    clusterName: c.name,
    loading: true,
    expanded: true,
    rows: [],
    failedDomains: [],
  }))
  loadedOnce.value = true
  await scanBands()
}

async function reloadBand(band: PcBand): Promise<void> {
  await loadBand(band)
}

onMounted(() => {
  void loadAll()
})

// ── 差异 / 发布桥接（复用 #77 预览与 #7 发布单一入口）──
const diffVisible = ref(false)
const diffRow = ref<PcRow | null>(null)
const confirmVisible = ref(false)
const publishingRow = ref<PcRow | null>(null)

function openDiff(row: PcRow): void {
  diffRow.value = row
  diffVisible.value = true
}

function openPublish(row: PcRow): void {
  publishingRow.value = row
  confirmVisible.value = true
}

async function onPublish(nodeIds: number[]): Promise<void> {
  confirmVisible.value = false
  const row = publishingRow.value
  if (!row) return
  await executePublish({
    title: `发布${row.domainLabel}: ${row.name}`,
    apiEndpoint: row.apiEndpoint,
    nodeIds,
    refreshFn: async () => {
      const band = bands.value.find((b) => b.clusterId === row.clusterId)
      if (band) await loadBand(band)
    },
  })
}
</script>

<style scoped>
.pc-page {
  padding: 0 0 24px;
}
.pc-empty {
  margin: 0 16px;
}
.pc-bands {
  margin: 0 16px;
}
.pc-band {
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  margin-bottom: 10px;
  overflow: hidden;
  background: var(--surface);
  box-shadow: var(--shadow-sm);
}
.pc-band-head {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 14px;
  background: color-mix(in oklch, var(--muted), transparent 96%);
  cursor: pointer;
}
.pc-cc {
  width: 4px;
  height: 16px;
  border-radius: 2px;
  background: var(--accent);
  flex-shrink: 0;
}
.pc-cc-ok {
  background: var(--success);
}
.pc-name {
  font-size: 13px;
  font-weight: 600;
}
.pc-meta {
  font-size: 11px;
  color: var(--muted);
}
.pc-head-right {
  margin-left: auto;
  display: flex;
  gap: 8px;
  align-items: center;
}
.pc-chev {
  color: var(--muted);
  font-size: 11px;
}
.pc-band-body {
  border-top: 1px dashed var(--border);
}
.pc-band-loading {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 14px;
  color: var(--muted);
  font-size: 12px;
}
.pc-spin {
  width: 13px;
  height: 13px;
  border: 2px solid var(--border);
  border-top-color: var(--accent);
  border-radius: 50%;
  display: inline-block;
  animation: pc-rotate 0.8s linear infinite;
}
@keyframes pc-rotate {
  to {
    transform: rotate(360deg);
  }
}
.pc-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 14px;
  border-bottom: 1px dashed var(--border);
  min-width: 0;
}
.pc-row:last-child {
  border-bottom: none;
}
.pc-dom-chip {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--accent);
  background: var(--accent-bg);
  border-radius: 999px;
  padding: 1px 9px;
  flex-shrink: 0;
}
.pc-nm {
  font-size: 12.5px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.pc-ver {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--muted);
  flex-shrink: 0;
}
.pc-act {
  margin-left: auto;
  display: flex;
  gap: 6px;
  align-items: center;
  flex-shrink: 0;
}
.pc-row-fail .pc-fail-text {
  color: var(--warning);
  font-size: 12px;
}
.pc-all-ok {
  padding: 8px 14px;
  font-size: 12px;
  color: var(--success);
}
.chip.warn {
  color: var(--warning);
  background: var(--warning-bg);
}
.chip.ok {
  color: var(--success);
  background: var(--success-bg);
}
.chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 1px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-family: var(--font-mono);
}
.ph-lite {
  font-size: 11px;
  color: var(--muted);
}
</style>
