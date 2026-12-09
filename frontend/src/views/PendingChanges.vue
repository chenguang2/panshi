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

    <!-- 表格卡（家族同构，对齐 NodeList）：工具条 + 状态行 + 表格 + 分页同处一张卡内 -->
    <div class="table-container l5-card">
      <!-- 工具条行（pending-changes-toolbar，家族共用件 TableToolbar）：筛选区 + 分组|平铺 + 批量折叠 -->
      <TableToolbar v-model:mode="viewMode" :count="totalPending" count-unit="条待发布" :show-count="false">
        <template #filters>
          <SearchInput v-model="searchText" placeholder="搜索资源名 / 集群..." :width="150" />
          <select
            v-model="groupFilter"
            :title="groupFilter.startsWith('__') ? '' : groupFilter"
            class="l5-select"
            style="width: 104px"
          >
            <option value="__all__">全部分组</option>
            <option v-for="g in groupOptions" :key="g" :value="g">{{ g }}</option>
            <option value="__ung__">未分组</option>
          </select>
          <ClusterSelect v-model="clusterFilter" :clusters="filteredClusters" allow-all style="width: 120px" />
          <span v-if="filterActive" class="text-muted text-sm">筛出 {{ filteredRows.length }} 条</span>
        </template>
        <template #mode-extra>
          <button
            v-if="viewMode === 'group'"
            type="button"
            class="tool-btn fold-all-btn"
            data-test="toolbar-fold-all"
            :title="pageHasFolded ? '展开全部分组' : '收起全部分组'"
            @click="toggleFoldAll"
          >
            <StrokeIcon :name="pageHasFolded ? 'expandAll' : 'collapseAll'" :size="13" />
            <span class="fold-all-label">{{ pageHasFolded ? '全部展开' : '全部收起' }}</span>
          </button>
        </template>
      </TableToolbar>

      <!-- 状态 chips 行（filter-architecture #85 单一形态）：集群维度 待发布/已全部发布 -->
      <div class="l5-chiprow" data-test="status-chip-row">
        <span class="chiprow-label">状态</span>
        <div class="f-chips status-chips">
          <button
            v-for="c in statusChips"
            :key="c.value"
            type="button"
            class="f-chip chip-status"
            :class="{ active: clusterStatus === c.value, empty: c.count === 0 }"
            :aria-pressed="clusterStatus === c.value ? 'true' : 'false'"
            @click="clusterStatus = c.value"
          >
            {{ c.label }}<span class="f-count">{{ c.count }}</span>
          </button>
        </div>
        <span class="t-spacer"></span>
      </div>

      <!-- 平台级空态（全平台无 pending 时不渲染表格） -->
      <div v-if="loadedOnce && totalPending === 0 && !scanning" class="pc-empty">
        <EmptyState
          icon="check"
          title="全平台没有待发布内容"
          description="所有集群的配置均与 Edge 线上一致"
          cta-text="重新扫描"
          @action="loadAll"
        />
      </div>

      <!-- 家族共用件单表（pending-changes-consolidation）：分组=组标记行（useListClusterGrouping），平铺=纯行；
           分页=ListPager 外置（组标记行不占页容量，#54），分页在底层数据上切片保证组不被切断 -->
      <div v-else class="pc-table-wrap">
        <a-table
          :data-source="allDisplayRows"
          :columns="tableColumns"
          :row-key="(record: any) => record.tableKey"
          :custom-row="pcCustomRow"
          :pagination="false"
          :loading="scanning && displayRows.length === 0"
          table-layout="fixed"
        >
          <template #emptyText>
            <EmptyState icon="check" title="没有匹配的待发布内容" description="调整筛选条件或重新扫描" />
          </template>
          <template #bodyCell="{ column, record }">
            <!-- 组标记行（useListClusterGrouping）：ClusterGroupRow + 点击折叠 -->
            <ClusterGroupRow v-if="isGroupHeaderRow(record)" :row="record" @toggle="toggleFold(record.groupKey)" />
            <template v-else-if="record.__failRow">
              <template v-if="column.key === 'index'"><span class="c-idx">!</span></template>
              <template v-else-if="column.key === 'clusterName'">{{ record.clusterName }}</template>
              <template v-else-if="column.key === 'domainLabel'">
                <span class="pc-dom-chip">{{ record.domains[0] }}</span>
                <span v-if="record.domains.length > 1" class="pc-dom-more">+{{ record.domains.length - 1 }}</span>
              </template>
              <template v-else-if="column.key === 'name'">
                <span class="pc-fail-text">{{ record.clusterName }} · 加载失败</span>
              </template>
              <template v-else-if="column.key === 'actions'">
                <span class="pc-act">
                  <button class="btn btn-sm" @click="rescanCluster(record.clusterId)">重试</button>
                </span>
              </template>
            </template>
            <template v-else>
              <template v-if="column.key === 'index'">
                <span class="c-idx">{{ (page - 1) * pageSize + sequenceOf(record) }}</span>
              </template>
              <template v-else-if="column.key === 'clusterName'">{{ record.clusterName }}</template>
              <template v-else-if="column.key === 'domainLabel'">
                <span class="pc-dom-chip">{{ record.domainLabel }}</span>
              </template>
              <template v-else-if="column.key === 'name'">{{ record.name }}</template>
              <template v-else-if="column.key === 'versionText'">{{ record.versionText }}</template>
              <template v-else-if="column.key === 'actions'">
                <span class="pc-act">
                  <button v-if="record.diffable" class="link-btn" @click="openDiff(record)">差异</button>
                  <button class="op-pub" @click="openPublish(record)">发布</button>
                </span>
              </template>
            </template>
          </template>
        </a-table>
        <ListPager :page="page" :page-size="pageSize" :total="filteredRows.length" unit="条" @change="onPagerChange" />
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
import { computed, onMounted, ref, watch } from 'vue'
import api from '@/api'
import { fetchAllApiPages } from '@/api/fullList'
import { executePublish } from '@/composables/useClusterUtils'
import { paginationProps as buildPaginationProps } from '@/composables/usePagination'
import PageHeader from '@/components/PageHeader.vue'
import StrokeIcon from '@/components/StrokeIcon.vue'
import EmptyState from '@/components/EmptyState.vue'
import TableToolbar from '@/components/TableToolbar.vue'
import SearchInput from '@/components/SearchInput.vue'
import ClusterSelect from '@/components/ClusterSelect.vue'
import ListPager from '@/components/ListPager.vue'
import ClusterGroupRow from '@/components/ClusterGroupRow.vue'
import PublishPreviewModal from '@/components/PublishPreviewModal.vue'
import PublishConfirmModal from '@/components/PublishConfirmModal.vue'
import {
  useListClusterGrouping,
  isGroupHeaderRow,
  type ListViewMode,
  type GroupHeaderRow,
} from '@/composables/useListClusterGrouping'
import { formatDateTime } from '@/utils/format'

// ── 待发布聚合页（frontend-power-features 批次③ / G5；pending-changes-consolidation 家族化重构）──
// 纯前端聚合：列表 pending_publish 为后端直出字段（#264 同一口径），逐集群并发扫描（上限 4）。
// 展示层 = 列表页家族共用件（#308/#54）：TableToolbar + 状态 chips + useListClusterGrouping
// （分组=组标记行注入，平铺=纯行）+ ListPager 外置分页（分页在底层数据切片，组不被切断）。
// 发布编排 = executePublish 单一入口（#7）；差异 = PublishPreviewModal（#77）。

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

interface PcCluster {
  id: number
  name: string
  group_name?: string
}

interface PcRow {
  tableKey: string
  clusterId: number
  cluster_id: number
  /** groupLabel（useListClusterGrouping）读取的蛇形集群名字段 */
  cluster_name: string
  clusterName: string
  domainKey: string
  domainLabel: string
  resourceType: PreviewResourceType
  diffable: boolean
  resourceId: string | number
  name: string
  currentVersion: number | null
  versionText: string
  apiEndpoint: string
}

interface ClusterScan {
  loaded: boolean
  loading: boolean
  rows: PcRow[]
  failed: string[]
}

const clusters = ref<PcCluster[]>([])
const clustersLoading = ref(false)
const loadedOnce = ref(false)
const scanning = ref(false)
/** 逐集群扫描态（行数据 + 失败域）；行视图全由这里派生 */
const scans = ref<Record<number, ClusterScan>>({})

const totalPending = computed(() => Object.values(scans.value).reduce((n, x) => n + x.rows.length, 0))

function pendingDomainCountOf(cid: number): number {
  return new Set((scans.value[cid]?.rows ?? []).map((r) => r.domainKey)).size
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
    const { data } = await api.get<{ items: PcCluster[] }>('/clusters', {
      params: { page: 1, page_size: 500 },
    })
    clusters.value = data.items ?? []
  } finally {
    clustersLoading.value = false
  }
}

async function scanCluster(cluster: PcCluster): Promise<void> {
  let scan = scans.value[cluster.id]
  if (!scan) {
    scan = { loaded: false, loading: false, rows: [], failed: [] }
    scans.value[cluster.id] = scan
  }
  scan.loading = true
  scan.rows = []
  scan.failed = []
  const rows: PcRow[] = []
  const failed: string[] = []
  for (const def of DOMAIN_DEFS) {
    try {
      const items = await fetchAllApiPages<Record<string, unknown>>(def.listPath(cluster.id))
      for (const item of items) {
        if (item.pending_publish !== true) continue
        const ver = def.versionOf(item)
        rows.push({
          tableKey: `${cluster.id}-${def.key}-${String(item.id ?? item.plugin_name)}`,
          clusterId: cluster.id,
          cluster_id: cluster.id,
          cluster_name: cluster.name,
          clusterName: cluster.name,
          domainKey: def.key,
          domainLabel: def.label,
          resourceType: resourceTypeOf(def, item),
          diffable: def.diffable,
          resourceId: (item.id ?? item.plugin_name) as string | number,
          name: def.nameOf(item),
          currentVersion: ver,
          versionText: buildVersionText(ver, String(item.updated_at ?? '')),
          apiEndpoint: def.publishPath(cluster.id, item),
        })
      }
    } catch {
      failed.push(def.label)
    }
  }
  scan.rows = rows
  scan.failed = failed
  scan.loaded = true
  scan.loading = false
}

/** 并发上限 4 的逐集群扫描（D-3 节奏：表格渐进填充） */
async function scanAll(): Promise<void> {
  scanning.value = true
  const queue = [...clusters.value]
  const workers = Array.from({ length: Math.min(4, queue.length) }, async () => {
    while (queue.length) {
      const cluster = queue.shift()
      if (cluster) await scanCluster(cluster)
    }
  })
  await Promise.all(workers)
  // 整对象换装（家族纪律：ref 内容一律整体替换触发——新增键不触发 Object.values 观察者，
  // 2026-12-08 真机实测 totalPending 卡在部分扫描快照）
  scans.value = { ...scans.value }
  scanning.value = false
}

async function loadAll(): Promise<void> {
  await loadClusters()
  loadedOnce.value = true
  await scanAll()
}

async function rescanCluster(clusterId: number): Promise<void> {
  const cluster = clusters.value.find((c) => c.id === clusterId)
  if (cluster) await scanCluster(cluster)
}

// ── 工具条筛选（与节点管理同区同款：搜索 + 全部分组 + 全部集群 + 状态 chips）──
const searchText = ref('')
const groupFilter = ref('__all__')
const clusterFilter = ref<string | number>('')
const clusterStatus = ref('__all__')
const viewMode = ref<ListViewMode>('group')

const groupOptions = computed(() => {
  const names = new Set(clusters.value.map((c) => c.group_name || ''))
  names.delete('')
  return [...names]
})
const filteredClusters = computed(() =>
  clusters.value.filter((c) => {
    if (groupFilter.value === '__all__') return true
    const g = c.group_name || ''
    return groupFilter.value === '__ung__' ? !g : g === groupFilter.value
  }),
)
const filterActive = computed(
  () =>
    searchText.value.trim() !== '' ||
    groupFilter.value !== '__all__' ||
    clusterFilter.value !== '' ||
    clusterStatus.value !== '__all__',
)

/** 集群范围过滤（分组/集群/状态三维圈定；关键词在行级过滤） */
function clusterInScope(cluster: PcCluster): boolean {
  if (clusterFilter.value !== '' && String(cluster.id) !== String(clusterFilter.value)) return false
  const g = cluster.group_name || ''
  if (groupFilter.value === '__ung__') return !g
  return groupFilter.value === '__all__' || g === groupFilter.value
}
function clusterStatusOk(cluster: PcCluster): boolean {
  const scan = scans.value[cluster.id]
  return !!scan?.loaded && scan.rows.length === 0 && scan.failed.length === 0
}
function rowMatchKeyword(row: PcRow): boolean {
  const kw = searchText.value.trim().toLowerCase()
  if (!kw) return true
  return row.name.toLowerCase().includes(kw) || row.clusterName.toLowerCase().includes(kw)
}

const filteredRows = computed<PcRow[]>(() =>
  clusters.value
    .filter((c) => clusterInScope(c))
    .filter(
      (c) =>
        clusterStatus.value === '__all__' || (clusterStatus.value === 'ok' ? clusterStatusOk(c) : !clusterStatusOk(c)),
    )
    .flatMap((c) => (scans.value[c.id]?.rows ?? []).filter((r) => rowMatchKeyword(r))),
)

// ── 分页（ListPager 外置，#54）：分页在底层数据切片，组标记行由 composable 派生不占页容量 ──
const page = ref(1)
const pageSize = ref(20)
const flatPagination = buildPaginationProps(undefined)
void flatPagination
watch([searchText, groupFilter, clusterFilter, clusterStatus], () => {
  page.value = 1
})
function onPagerChange(p: number, size: number): void {
  page.value = p
  pageSize.value = size
}
const paginatedRows = computed(() =>
  filteredRows.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value),
)

// ── 家族分组（useListClusterGrouping 单点）：分组=组标记行 / 平铺=纯行；折叠态按 clusterId 保存 ──
const { displayRows, sequenceOf, toggleFold, pageHasFolded, toggleFoldAll, foldedKeys } = useListClusterGrouping({
  rows: () => paginatedRows.value,
  unit: '条',
  mode: viewMode,
  // 数量徽章（`${n} 条`）由 composable 自动前置，这里只补「N 域」补充维度
  chips: (groupRows) => {
    const domains = pendingDomainCountOf(groupRows[0]?.cluster_id)
    return domains > 1 ? [{ label: `${domains} 域`, tone: 'warn' as const }] : []
  },
})

/** 组标记行 chips 的集群名映射（ClusterGroupRow label 由 composable 从 groupKey 生成） */
const clusterNameById = computed(() => new Map(clusters.value.map((c) => [c.id, c.name])))

/** 「已全部发布」集群：无待发布行的集群以仅含组标记行的形态追加（status=ok 筛选时单独可见） */
const okClusterHeaders = computed<GroupHeaderRow[]>(() => {
  if (viewMode.value !== 'group') return []
  return clusters.value
    .filter(
      (c) =>
        clusterInScope(c) && clusterStatusOk(c) && (clusterStatus.value === '__all__' || clusterStatus.value === 'ok'),
    )
    .filter((c) => scans.value[c.id]?.loaded ?? false)
    .filter(() => searchText.value.trim() === '')
    .filter((c) => {
      const key = `ok-${c.id}`
      return !foldedKeys.value.includes(key)
    })
    .map((c) => ({
      __groupHeader: true,
      key: `ok-${c.id}`,
      groupKey: `ok-${c.id}`,
      label: clusterNameById.value.get(c.id) ?? String(c.id),
      folded: false,
      chips: [{ label: '已全部发布', tone: 'ok' }],
    }))
})

/** 失败域行：有待发布行的集群注入其组末尾；无组的失败集群追加在表尾 */
const allDisplayRows = computed<Array<Record<string, unknown>>>(() => {
  const out: Array<Record<string, unknown>> = []
  let currentGroup: number | null = null
  const flushFails = (cid: number | null) => {
    if (cid == null) return
    const scan = scans.value[cid]
    if (scan?.failed.length) {
      out.push({
        __failRow: true,
        tableKey: `fail-${cid}`,
        clusterId: cid,
        clusterName: clusterNameById.value.get(cid) ?? String(cid),
        domains: [...scan.failed],
      })
    }
  }
  for (const row of displayRows.value as unknown as Array<Record<string, unknown>>) {
    if (isGroupHeaderRow(row)) {
      flushFails(currentGroup)
      currentGroup = null
      out.push(row)
      continue
    }
    const cid = (row as unknown as PcRow).cluster_id
    if (cid !== currentGroup) {
      flushFails(currentGroup)
      currentGroup = cid
    }
    out.push(row)
  }
  flushFails(currentGroup)
  // 无组的失败集群（该集群无待发布行 → 无组标记行）
  for (const c of clusters.value) {
    const scan = scans.value[c.id]
    if (scan?.failed.length && scan.rows.length === 0 && clusterInScope(c) && clusterStatus.value !== 'ok') {
      out.push({
        __failRow: true,
        tableKey: `fail-${c.id}`,
        clusterId: c.id,
        clusterName: c.name,
        domains: [...scan.failed],
      })
    }
  }
  for (const h of okClusterHeaders.value) out.push(h as unknown as Record<string, unknown>)
  return out
})

/** 组标记行单元格协议（对齐 NodeList groupHeaderCellProps）：首列整行 colSpan，其余列隐藏——
 *  组头内容只渲染一次（bodyCell 每列都会被调用，无此协议会渲染 N 列份）。 */
function groupHeaderCellProps(record: unknown, isFirst: boolean, colCount: number): Record<string, unknown> {
  if (!isGroupHeaderRow(record)) return {}
  return isFirst ? { colSpan: colCount } : { class: 'l5-group-cell-hidden' }
}
/** 组标记行整行类（样式见 style.css .l5-group-row 段） */
function pcCustomRow(record: unknown): Record<string, unknown> {
  return isGroupHeaderRow(record) ? { class: 'l5-group-row' } : {}
}

const tableColumns = computed(() => {
  const cols: Array<{ title: string; key: string; width?: number; ellipsis?: boolean; customCell?: unknown }> = [
    { title: '#', key: 'index', width: 45 },
  ]
  if (viewMode.value === 'flat') cols.push({ title: '集群', key: 'clusterName', width: 150 })
  cols.push(
    { title: '资源域', key: 'domainLabel', width: 110 },
    { title: '资源', key: 'name', ellipsis: true },
    { title: '版本', key: 'versionText', width: 210 },
    { title: '操作', key: 'actions', width: 140 },
  )
  const count = cols.length
  return cols.map((c, i) => ({ ...c, customCell: (record: unknown) => groupHeaderCellProps(record, i === 0, count) }))
})

// ── 状态 chips（filter-architecture #85）：集群维度 待发布/已全部发布 ──
const statusChips = computed(() => [
  { value: '__all__', label: '全部', count: clusters.value.length },
  {
    value: 'pending',
    label: '待发布集群',
    count: clusters.value.filter((c) => !clusterStatusOk(c) && (scans.value[c.id]?.loaded ?? false)).length,
  },
  {
    value: 'ok',
    label: '已全部发布',
    count: clusters.value.filter((c) => clusterStatusOk(c)).length,
  },
])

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
      const cluster = clusters.value.find((c) => c.id === row.clusterId)
      if (cluster) await scanCluster(cluster)
    },
  })
}
</script>

<style scoped>
.pc-page {
  padding: 0 24px 24px;
}
.pc-dom-chip {
  display: inline-block;
  font-size: 11px;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--accent-bg);
  color: var(--accent);
}
.pc-dom-more {
  font-size: 11px;
  color: var(--muted);
  margin-left: 4px;
}
.pc-fail-text {
  color: var(--danger, oklch(55% 0.18 28));
  font-size: 12px;
}
.pc-table-wrap :deep(.c-idx) {
  white-space: nowrap;
}
.pc-act {
  display: inline-flex;
  gap: 8px;
  align-items: center;
}
.pc-empty {
  padding: 40px 0;
}
</style>
