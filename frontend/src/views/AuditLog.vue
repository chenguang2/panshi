<template>
  <div class="audit-log">
    <PageHeader title="审计日志" description="记录全部增删改操作的审计轨迹，支持筛选、追溯与导出">
      <template #stats>
        <PageStatBadges :items="headerStatItems" />
      </template>
      <template #actions>
        <button class="btn btn-secondary" :disabled="exporting" @click="handleExport('csv')">
          <StrokeIcon name="download" :size="13" /> 导出 CSV
        </button>
        <button class="btn btn-secondary" :disabled="exporting" @click="handleExport('xlsx')">
          <StrokeIcon name="download" :size="13" /> 导出 Excel
        </button>
        <span class="action-sep" aria-hidden="true" />
        <button class="btn btn-secondary" @click="archiveHistoryOpen = true">归档历史</button>
        <button class="btn btn-danger-outline" @click="archiveOpen = true">归档清理</button>
      </template>
    </PageHeader>

    <!-- 控制台列表页解剖（audit-log-list-console-restyle，向节点管理对齐）：
         l5-card 单卡 = 工具条（TableToolbar）→ 操作 chips 行 → grid-table 表格 → antd 内置分页。
         「全部操作」下拉退役，动词维度由 chips 行承担（filter-architecture #85）；
         审计无集群分组维度 → 保留 a-table 内置分页（#54 非分组页标准），不用外置 ListPager。 -->
    <div ref="cardRef" class="table-container l5-card">
      <TableToolbar
        :count="total"
        count-unit="条记录"
        :show-count="false"
        :show-mode="false"
        :refreshing="loading"
        @refresh="reload()"
      >
        <template #filters>
          <SearchInput
            v-if="searchVisible"
            v-model="keyword"
            placeholder="搜索详情 / 资源ID"
            :width="150"
            @search="onKeywordSearch"
          />
          <select v-model="filters.user" class="l5-select" style="width: 104px" @change="onFilterChange">
            <option value="">全部用户</option>
            <option v-for="u in meta.users" :key="u" :value="u">{{ u }}</option>
          </select>
          <select v-model="filters.resource" class="l5-select" style="width: 120px" @change="onFilterChange">
            <option value="">全部资源</option>
            <option v-for="r in meta.resources" :key="r" :value="r">{{ auditResourceLabel(r) }}</option>
          </select>
          <select v-model="filters.ip" class="l5-select" style="width: 104px" @change="onFilterChange">
            <option value="">全部 IP</option>
            <option v-for="i in meta.ips" :key="i" :value="i">{{ i }}</option>
          </select>
          <a-range-picker
            v-model:value="dateRange"
            size="small"
            style="width: 240px"
            :presets="datePresets"
            @change="onFilterChange"
          />
        </template>
        <template #config>
          <ColumnConfigPopover
            v-model:open="columnPopoverVisible"
            v-model:columns="columnsSelected"
            v-model:actions="actionsSelected"
            v-model:search="searchVisible"
            :all-columns="popoverColumns"
            :all-actions="[]"
            width-resettable
            @reset-widths="handleResetColumnWidths"
          >
            <button class="btn btn-secondary btn-sm">
              <StrokeIcon name="sliders" :size="13" />
              列配置
              <CaretDownOutlined style="font-size: 10px" />
            </button>
          </ColumnConfigPopover>
        </template>
      </TableToolbar>

      <!-- 操作 chips 行：动词大类 + 后端权威计数（#85-④），点击即按大类服务端筛选；
           归档提示右置（chips 行右端，达阈值才出现） -->
      <div class="l5-chiprow" data-test="action-chip-row">
        <span class="chiprow-label">操作</span>
        <div class="f-chips">
          <button
            v-for="c in actionChips"
            :key="c.value"
            type="button"
            class="f-chip chip-status"
            :class="{ active: categoryFilter === c.value }"
            :aria-pressed="categoryFilter === c.value ? 'true' : 'false'"
            @click="selectActionCategory(c.value)"
          >
            {{ c.label }}<span class="f-count">{{ c.count }}</span>
          </button>
        </div>
        <span class="t-spacer"></span>
        <span v-if="archiveHint" class="archive-hint">记录量较大，建议归档历史数据</span>
      </div>

      <a-table
        :data-source="rows"
        :columns="visibleColumns"
        :row-key="(record: AuditLogItem) => record.id"
        :pagination="false"
        :loading="loading"
        :custom-row="rowProps"
        :scroll="{ x: minTableWidth }"
        :table-layout="'fixed'"
        size="middle"
        class="audit-table grid-table"
      >
        <template #headerCell="{ column, title }">
          <span class="th-resize-wrap" :class="auditWrapClass(column)" @mousedown="startColumnMove($event, column)">
            <span>{{ title }}</span>
            <span
              v-if="String(column.key) !== 'index'"
              class="col-resize-handle"
              @mousedown="startColumnResize($event, column)"
            />
          </span>
        </template>
        <template #bodyCell="{ column, record, index }">
          <template v-if="column.key === 'index'">
            <span class="text-muted">{{ (page - 1) * pageSize + index + 1 }}</span>
          </template>
          <template v-else-if="column.key === 'created_at'">
            <span class="text-mono">{{ formatDateTimeDash(record.created_at) }}</span>
          </template>
          <template v-else-if="column.key === 'action'">
            <a-tooltip :title="`${auditActionLabel(record.action)}（${record.action}）`">
              <span class="action-tag" :class="`tone-${auditActionTone(record.action)}`">{{
                auditVerbLabel(record.action)
              }}</span>
            </a-tooltip>
          </template>
          <template v-else-if="column.key === 'resource'">
            <a v-if="auditResourceLink(record.resource, record.resource_id)" href="#" @click.prevent="goto(record)"
              >{{ auditResourceLabel(record.resource) }} <span class="res-id">#{{ record.resource_id }}</span></a
            >
            <a-tooltip v-else :title="record.resource">
              <span
                >{{ auditResourceLabel(record.resource) }}
                <template v-if="record.resource_id != null">
                  <span class="res-id">#{{ record.resource_id }}</span></template
                ></span
              >
            </a-tooltip>
          </template>
          <template v-else-if="column.key === 'detail'">
            <a-tooltip v-if="!isDefaultDetail(record)" :title="record.detail">
              <span class="detail-cell">{{ truncate(record.detail, 50) }}</span>
            </a-tooltip>
            <span v-else class="text-muted">—</span>
          </template>
          <template v-else-if="column.key === 'ip_address'">
            <span class="text-mono">{{ record.ip_address || '—' }}</span>
          </template>
        </template>
      </a-table>
      <!-- 外置分页条（与节点管理同款页码行，audit-log-list-console-restyle 回归修复）：
           审计无分组维度，此处纯粹为视觉/交互对齐；分页参数仍是服务端 page/page_size -->
      <ListPager :page="page" :page-size="pageSize" :total="total" unit="条记录" @change="handlePagerChange" />
    </div>

    <a-drawer v-model:open="drawerOpen" title="操作详情" width="480" placement="right">
      <template v-if="current">
        <div class="drawer-row">
          <span class="k">时间</span><span>{{ formatDateTimeDash(current.created_at) }}</span>
        </div>
        <div class="drawer-row">
          <span class="k">用户</span><span>{{ current.username || '-' }}</span>
        </div>
        <div class="drawer-row">
          <span class="k">操作</span>
          <span
            >{{ auditActionLabel(current.action) }} <span class="muted">({{ current.action }})</span></span
          >
        </div>
        <div class="drawer-row">
          <span class="k">资源</span>
          <span>{{ auditResourceLabel(current.resource) }} #{{ current.resource_id ?? '-' }}</span>
        </div>
        <div class="drawer-row">
          <span class="k">IP</span><span>{{ current.ip_address || '-' }}</span>
        </div>
        <div class="drawer-detail">
          <div class="k detail-head">
            详情
            <a-button size="small" type="link" @click="copyDetail">复制</a-button>
          </div>
          <pre class="detail-body">{{ current.detail || '-' }}</pre>
        </div>
      </template>
    </a-drawer>
    <!-- 归档历史（批 3）：服务端留存存档的再下载入口，与归档清理相邻 -->
    <a-drawer v-model:open="archiveHistoryOpen" title="归档历史" width="480" placement="right">
      <div v-if="archiveLoading" class="muted">加载中…</div>
      <template v-else>
        <div v-if="!archives.length" class="archive-empty">暂无归档存档 · 执行「归档清理」后存档会保留在这里</div>
        <div v-for="f in archives" :key="f.filename" class="archive-row">
          <div>
            <div class="archive-name">{{ f.filename }}</div>
            <div class="archive-meta">{{ formatFileSize(f.size) }} · 归档于 {{ formatDateTimeDash(f.created_at) }}</div>
          </div>
          <button class="btn btn-secondary" @click="downloadArchive(f)">下载</button>
        </div>
        <p v-if="archives.length" class="muted" style="margin-top: 14px; font-size: 12px">
          存档为归档清理时点的全量 CSV 快照；删除库内记录不影响此处文件。
        </p>
      </template>
    </a-drawer>
    <!-- 归档清理弹窗（视图级内联，先存档后删除 + tombstone 审计） -->
    <div v-if="archiveOpen" class="modal-overlay" @click.self="archiveOpen = false">
      <div class="modal-card">
        <div class="modal-title">归档清理审计日志</div>
        <p class="modal-desc">
          先将截止日期之前的记录导出为 CSV 存档（服务端留存于 data/archives/ 并提供下载），随后从库中删除，
          并自动写入一条归档审计记录。删除不可撤销，请谨慎选择截止日期。
        </p>
        <div class="modal-row">
          <span class="k">截止日期</span>
          <a-date-picker v-model:value="archiveDate" placeholder="选择日期" style="width: 160px" />
        </div>
        <p v-if="archivePreview" class="modal-preview">
          <template v-if="archivePreview.count > 0">
            将归档 <b>{{ archivePreview.count }}</b> 条
            <template v-if="archivePreview.oldest">
              （{{ formatDateTimeDash(archivePreview.oldest) }} ~
              {{ formatDateTimeDash(archivePreview.newest || '') }}）
            </template>
          </template>
          <template v-else>该日期之前没有可归档的记录</template>
        </p>
        <div class="modal-actions">
          <button class="btn btn-ghost" @click="archiveOpen = false">取消</button>
          <button
            class="btn btn-primary"
            :disabled="!canArchive || executing"
            style="background: var(--danger); border-color: var(--danger)"
            @click="doArchive"
          >
            {{ executing ? '归档中…' : '确认归档' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { message } from 'ant-design-vue'
import { CaretDownOutlined } from '@ant-design/icons-vue'
import dayjs, { type Dayjs } from 'dayjs'
import { useRoute, useRouter } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'
import PageStatBadges from '@/components/PageStatBadges.vue'
import TableToolbar from '@/components/TableToolbar.vue'
import ColumnConfigPopover from '@/components/ColumnConfigPopover.vue'
import StrokeIcon from '@/components/StrokeIcon.vue'
import {
  archiveAuditLogs,
  downloadAuditArchive,
  downloadExport,
  exportAuditLogs,
  getAuditLogActionCounts,
  getAuditLogMeta,
  getExportStatus,
  listAuditArchives,
  listAuditLogs,
  previewArchiveAuditLogs,
  type AuditArchiveItem,
  type AuditArchivePreview,
  type AuditLogItem,
  type AuditLogMeta,
} from '@/api/auditLog'
import { downloadBlob } from '@/utils/download'
import { formatDateTimeDash, formatFileSize } from '@/utils/format'
import ListPager from '@/components/ListPager.vue'
import { useColumnConfig, resolveOrderedColumns } from '@/composables/useColumnConfig'
import { useColumnDragColumns } from '@/composables/useColumnDragColumns'
import { useFitColumnWidths, toDesignWidths } from '@/composables/useFitColumnWidths'
import {
  auditActionLabel,
  auditActionTone,
  auditResourceLabel,
  auditResourceLink,
  auditVerbLabel,
} from '@/config/auditResourceRoutes'
import SearchInput from '@/components/SearchInput.vue'

const rows = ref<AuditLogItem[]>([])
const loading = ref(false)
const exporting = ref(false)
const route = useRoute()
const router = useRouter()
/** 深链预选资源（/audit-log?resource=autostart 等，各页「操作日志」入口携带） */
const requestedResource = typeof route.query.resource === 'string' ? route.query.resource : ''
const meta = reactive<AuditLogMeta>({ users: [], actions: [], resources: [], ips: [] })
const filters = reactive<{ user: string; resource: string; ip: string }>({
  user: '',
  resource: '',
  ip: '',
})
// 资源下拉中文标签（auditResourceLabel 需在模板可用）经上方 import 直接使用
// 默认近 7 天（主 spec「Default time range is last 7 days」的漂移修复；含当天）
const dateRange = ref<[Dayjs, Dayjs] | null>([dayjs().subtract(6, 'day'), dayjs()])
/** 时间快捷项（design §4）：今天 / 近 7 天 / 近 30 天 */
const datePresets = [
  { label: '今天', value: (): [Dayjs, Dayjs] => [dayjs(), dayjs()] },
  { label: '近 7 天', value: (): [Dayjs, Dayjs] => [dayjs().subtract(6, 'day'), dayjs()] },
  { label: '近 30 天', value: (): [Dayjs, Dayjs] => [dayjs().subtract(29, 'day'), dayjs()] },
]
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)
const drawerOpen = ref(false)
const current = ref<AuditLogItem | null>(null)

// ── 库内统计（D：用量提示）与归档清理（B）──────────────────────────
const metaTotal = ref<number | null>(null)
const metaOldest = ref<string | null>(null)
/** 与后端导出上限一致：超过 5 万条提示归档 */
const ARCHIVE_HINT_THRESHOLD = 50000
const archiveHint = computed(() => metaTotal.value !== null && metaTotal.value >= ARCHIVE_HINT_THRESHOLD)

const archiveOpen = ref(false)
const archiveDate = ref<Dayjs | null>(null)
const archivePreview = ref<AuditArchivePreview | null>(null)
const executing = ref(false)

const canArchive = computed(() => !!archiveDate.value && (archivePreview.value?.count ?? 0) > 0)

watch(archiveDate, async (d) => {
  archivePreview.value = null
  if (!d) return
  try {
    const r = await previewArchiveAuditLogs(d.format('YYYY-MM-DD'))
    archivePreview.value = r.data
  } catch {
    message.error('归档预览失败，请稍后重试；持续失败请检查后端服务')
  }
})

const keyword = ref('')
function onKeywordSearch(): void {
  reload(1)
}

// ── 操作 chips（audit-log-list-console-restyle）：后端权威聚合，点击即按大类筛选 ──
type ActionCategory = '' | 'update' | 'create' | 'delete' | 'publish' | 'credential' | 'other'
const categoryFilter = ref<ActionCategory>('')
const actionCounts = ref<Record<string, number>>({})
const actionChips = computed<Array<{ value: ActionCategory; label: string; count: number }>>(() => {
  const c = actionCounts.value
  return [
    { value: '', label: '全部', count: c.total ?? 0 },
    { value: 'update', label: '更新', count: c.update ?? 0 },
    { value: 'create', label: '创建', count: c.create ?? 0 },
    { value: 'delete', label: '删除', count: c.delete ?? 0 },
    { value: 'publish', label: '发布', count: c.publish ?? 0 },
    { value: 'credential', label: '凭据查看', count: c.credential ?? 0 },
    { value: 'other', label: '其他', count: c.other ?? 0 },
  ]
})
async function loadActionCounts(): Promise<void> {
  try {
    const params: Record<string, unknown> = {
      user: filters.user || undefined,
      resource: filters.resource || undefined,
      ip: filters.ip || undefined,
      keyword: keyword.value.trim() || undefined,
    }
    if (dateRange.value) {
      params.start = dateRange.value[0].startOf('day').toISOString()
      params.end = dateRange.value[1].endOf('day').toISOString()
    }
    const r = await getAuditLogActionCounts(params)
    actionCounts.value = r.data.counts ?? {}
    actionCounts.value.total = r.data.total ?? 0
  } catch {
    // 计数失败不阻断列表：chips 显示 0（与列表数据独立）
    actionCounts.value = { total: 0, update: 0, create: 0, delete: 0, publish: 0, credential: 0, other: 0 }
  }
}
function selectActionCategory(value: ActionCategory): void {
  if (categoryFilter.value === value) return
  categoryFilter.value = value
  reload(1)
}

// ── 页头徽标（#92 补充维度）：资源类型数 + 全库最早记录；不重复 chips「全部 N」 ──
const headerStatItems = computed(() => {
  const items: Array<{ value: number | string; label: string }> = []
  if (meta.resources.length) items.push({ value: meta.resources.length, label: '资源类型' })
  if (metaOldest.value) items.push({ value: metaOldest.value.slice(0, 10).replaceAll('-', '/'), label: '最早' })
  return items
})

// ── 归档历史（批 3）：服务端留存存档的列表与再下载 ─────────────────
const archiveHistoryOpen = ref(false)
const archives = ref<AuditArchiveItem[]>([])
const archiveLoading = ref(false)

watch(archiveHistoryOpen, async (open) => {
  if (open) await loadArchives()
})

async function loadArchives(): Promise<void> {
  archiveLoading.value = true
  try {
    const r = await listAuditArchives()
    archives.value = r.data.items ?? []
  } catch {
    message.error('归档历史加载失败，请稍后重试')
    archives.value = []
  } finally {
    archiveLoading.value = false
  }
}

async function downloadArchive(f: AuditArchiveItem): Promise<void> {
  try {
    const blob = await downloadAuditArchive(f.filename)
    downloadBlob(blob, f.filename)
  } catch {
    message.error('存档下载失败，请重试')
  }
}

async function doArchive(): Promise<void> {
  if (!archiveDate.value || !canArchive.value) return
  executing.value = true
  try {
    const r = await archiveAuditLogs(archiveDate.value.format('YYYY-MM-DD'))
    if (r.data.archived === 0 || !r.data.task_id) {
      message.info('该日期之前没有可归档的记录')
      return
    }
    // 走 axios blob 下载（带 Authorization），顶层导航会被 401 拒绝
    const blob = await downloadExport(r.data.task_id)
    downloadBlob(blob, r.data.file || `audit-archive-${Date.now()}.csv`)
    message.success(`已归档 ${r.data.archived} 条记录，存档开始下载`)
    archiveOpen.value = false
    archiveDate.value = null
    archivePreview.value = null
    await Promise.all([loadMeta(), loadActionCounts(), reload(1)])
  } finally {
    executing.value = false
  }
}

// 列序 = 自然语序「何时·谁·对哪个资源·做了什么」（2026-10-29 UX 评审批后调整）
// 排序语义唯一为「时间倒序」（后端 id desc）——本页前端 sorter 只会重排当前页、跨页语义错误（audit-log-ux-review-fixes 批 2）
const columns = [
  { title: '#', key: 'index', width: 45 },
  { title: '时间', key: 'created_at', dataIndex: 'created_at', width: 165 },
  { title: '用户', key: 'username', dataIndex: 'username', width: 90 },
  { title: '资源', key: 'resource', dataIndex: 'resource', width: 160 },
  { title: '操作', key: 'action', dataIndex: 'action', width: 150 },
  { title: '详情', key: 'detail', dataIndex: 'detail', ellipsis: true, width: 325 },
  { title: 'IP', key: 'ip_address', dataIndex: 'ip_address', width: 130 },
]
// 全量列键（含 index）——由 columns 派生：顺序清洗宇宙必须覆盖固定列 index，
// 手写六键清单会让 setColumnOrder 把拖拽序里的 index 丢弃并补位到末尾（真机实测，
// audit-log-list-console-restyle 回归修复）
const ALL_COLUMN_KEYS = columns.map((c) => String(c.key))

// 列显隐/列宽/列序个性化（audit-log-list-console-restyle）：独立页存储键与面板键分立（#79）；
// 序号列恒展示、不进勾选清单（antd CheckboxGroup 勾选变化会剔除不在选项内的已选值，#79 教训）
const {
  popoverVisible: columnPopoverVisible,
  columnsSelected,
  searchVisible,
  actionsSelected,
  columnWidths: auditColumnWidths,
  setColumnWidth: setAuditColumnWidth,
  resetWidths: resetAuditColumnWidths,
  columnOrder: auditColumnOrder,
  setColumnOrder: setAuditColumnOrder,
} = useColumnConfig({
  key: 'audit_log_standalone',
  defaultColumns: [...ALL_COLUMN_KEYS],
  allColumns: [...ALL_COLUMN_KEYS],
  defaultActions: [],
  defaultSearchVisible: true,
})

const popoverColumns = ALL_COLUMN_KEYS.map((k) => ({
  key: k,
  title: String(columns.find((c) => c.key === k)?.title ?? k),
}))

// 列序重建 = 共享纯函数单点（#79）：用户定位列占据原槽位按用户序填入，未定位列留设计位
const orderedColumns = computed(() => resolveOrderedColumns(columns, auditColumnOrder.value))

// 列宽自适应（r6-② 方案 A）：设计总宽 1065（45+165+90+160+150+325+130），窄窗等比收缩；
// detail 为弹性列吸收余量；无选择列（审计只读）→ 无 reserved 扣除
const cardRef = ref<HTMLElement | null>(null)
const { widths: fittedColumnWidths, minTableWidth } = useFitColumnWidths({
  designWidths: () => toDesignWidths(columns),
  containerRef: cardRef,
  overrides: () => auditColumnWidths.value,
  flexKey: 'detail',
  minWidths: () => ({
    index: 45,
    created_at: 150,
    username: 70,
    resource: 110,
    action: 90,
    ip_address: 90,
  }),
})

const visibleColumns = computed(() => {
  const selected = new Set(columnsSelected.value)
  const isVisible = (c: { key?: unknown }) => {
    const k = String(c.key)
    if (k === 'index') return true
    return selected.has(k)
  }
  return orderedColumns.value
    .filter(isVisible)
    .map((c) => ({ ...c, width: fittedColumnWidths.value[String(c.key)] ?? c.width }))
})

// 表头拖宽/拖序手势（column-personalization 共享 composable，三页同源）
const {
  wrapClass: auditWrapClass,
  startColumnResize,
  startColumnMove,
} = useColumnDragColumns({
  columns: () => columns,
  orderedKeys: () => orderedColumns.value.map((c) => String(c.key)),
  getWidth: (key) => auditColumnWidths.value[key],
  setColumnWidth: setAuditColumnWidth,
  setColumnOrder: setAuditColumnOrder,
  tableSelector: '.audit-table',
  fixedKeys: ['index'],
})

function handleResetColumnWidths(): void {
  resetAuditColumnWidths()
  columnPopoverVisible.value = false
  message.success('已恢复默认列宽')
}

/** 默认模板（后端兜底生成）与操作/资源/ID 三列语义完全重复 → 详情列显示 '—' */
function isDefaultDetail(record: AuditLogItem): boolean {
  const d = record.detail || ''
  if (!d) return true
  return (
    d === `${record.resource} ${record.action} (batch)` ||
    d === `${record.resource} ${record.action} (id=${record.resource_id})`
  )
}

function truncate(s: string | null, n: number): string {
  const v = s || '-'
  return v.length > n ? `${v.slice(0, n)}…` : v
}

function goto(record: AuditLogItem): void {
  const link = auditResourceLink(record.resource, record.resource_id)
  if (link) router.push(link)
}

async function loadMeta(): Promise<void> {
  const r = await getAuditLogMeta()
  meta.users = r.data.users ?? []
  meta.actions = r.data.actions ?? []
  meta.resources = r.data.resources ?? []
  meta.ips = r.data.ips ?? []
  metaTotal.value = r.data.total ?? null
  metaOldest.value = r.data.oldest ?? null
  // 深链预选（/audit-log?resource=autostart 等，各页「操作日志」入口）：资源下拉来自库内去重，
  // 目标资源可能尚无记录——补进 options 防止原生 select 值不在 options 时整块空白
  if (requestedResource) {
    if (!meta.resources.includes(requestedResource)) {
      meta.resources = [...meta.resources, requestedResource].sort()
    }
    filters.resource = requestedResource
  }
}

async function reload(targetPage = page.value): Promise<void> {
  loading.value = true
  try {
    page.value = targetPage
    const params: Record<string, unknown> = {
      page: targetPage,
      page_size: pageSize.value,
      user: filters.user || undefined,
      resource: filters.resource || undefined,
      ip: filters.ip || undefined,
      keyword: keyword.value.trim() || undefined,
      category: categoryFilter.value || undefined,
    }
    if (dateRange.value) {
      params.start = dateRange.value[0].startOf('day').toISOString()
      params.end = dateRange.value[1].endOf('day').toISOString()
    }
    const r = await listAuditLogs(params)
    rows.value = r.data.items
    total.value = r.data.total
  } finally {
    loading.value = false
  }
}

function onFilterChange(): void {
  reload(1)
  // chips 计数与业务筛选同口径（不含 category 自身）→ 业务筛选变化即刷新
  void loadActionCounts()
}

/** 点击行打开详情抽屉；行内链接（资源跳转）不触发行打开 */
function rowProps(record: AuditLogItem) {
  return {
    style: 'cursor: pointer',
    onClick: (e: MouseEvent) => {
      if ((e.target as HTMLElement | null)?.closest('a')) return
      current.value = record
      drawerOpen.value = true
    },
  }
}

/** 分页条事件（ListPager）：表外独立分页，表格本身 :pagination="false"（与节点管理同款） */
function handlePagerChange(nextPage: number, nextPageSize: number): void {
  pageSize.value = nextPageSize
  reload(nextPage)
}

async function handleExport(format: 'csv' | 'xlsx'): Promise<void> {
  exporting.value = true
  try {
    // 范围感知（audit-log-ux-review-fixes 批 2）：后端上限 50000，超出部分静默截断 → 明示
    if (total.value > 50000) message.warning('筛选结果超过 50000 条，仅导出最近 50000 条')
    message.info(`将导出当前筛选结果 ${total.value} 条`)
    const payload = {
      format,
      user: filters.user,
      resource: filters.resource,
      ip: filters.ip,
      category: categoryFilter.value || undefined,
      ...(dateRange.value
        ? { start: dateRange.value[0].startOf('day').toISOString(), end: dateRange.value[1].endOf('day').toISOString() }
        : {}),
    }
    const r = await exportAuditLogs(payload)
    const taskId = r.data.task_id
    const st = await getExportStatus(taskId)
    if (st.data.status !== 'ready') {
      message.warning(`导出任务未完成（状态：${st.data.status}），请重新点击导出`)
      return
    }
    const blob = await downloadExport(taskId)
    downloadBlob(blob, `audit-log-${Date.now()}.${format === 'xlsx' ? 'xlsx' : 'csv'}`)
    message.success(format === 'csv' ? '已开始下载 CSV' : '已开始下载 Excel')
  } finally {
    exporting.value = false
  }
}

async function copyDetail(): Promise<void> {
  if (!current.value?.detail) return
  try {
    await navigator.clipboard.writeText(current.value.detail)
    message.success('已复制')
  } catch {
    message.error('复制失败：浏览器未授权剪贴板，请手动选择详情文本复制')
  }
}

onMounted(async () => {
  await loadMeta()
  await Promise.all([reload(1), loadActionCounts()])
})
</script>

<style scoped>
.audit-log {
  min-height: 100px;
}

/* 资源列 #id 弱化等宽（控制台语言：资源名普通字 + id mono 同色弱化） */
.res-id {
  font-family: var(--font-mono);
}

/* range-picker 高度对齐工具条控件（l5-toolbar 30px 族） */
.l5-card :deep(.ant-picker) {
  height: 30px;
}

.text-muted {
  color: var(--muted);
}
.text-sm {
  font-size: 12px;
}
.text-mono {
  font-family: var(--font-mono);
  font-size: 12px;
}

.detail-cell {
  cursor: default;
}

/* 操作标签三态（design §7）：删除系 danger / 创建系 success / 其余中性——仅删除系用警示红 */
.action-tag {
  display: inline-block;
  padding: 1px 10px;
  border-radius: 10px;
  font-size: 12px;
  line-height: 20px;
  white-space: nowrap;
}
.tone-danger {
  color: var(--danger);
  background: var(--danger-bg, #fdf1f0);
  border: 1px solid #f0d2ce;
}
.tone-success {
  color: var(--success, #2e8b57);
  background: var(--success-bg, #eef7f1);
  border: 1px solid #cfe6d8;
}
.tone-neutral {
  color: #5a6472;
  background: transparent;
  border: 1px solid #d6dae0;
}

.audit-table :deep(.ant-table) {
  background: transparent !important;
  border: none !important;
}

.drawer-row {
  display: flex;
  gap: 12px;
  margin-bottom: 10px;
}

.drawer-row .k {
  min-width: 48px;
  color: var(--muted);
  flex-shrink: 0;
}

.muted {
  color: var(--muted);
  font-size: 12px;
}

.detail-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.detail-body {
  max-height: 400px;
  overflow-y: auto;
  white-space: pre-wrap;
  word-break: break-all;
  background: var(--bg);
  padding: 10px;
  border-radius: 6px;
  font-size: 12px;
}

/* 归档清理弹窗 */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.modal-card {
  width: 440px;
  max-width: calc(100vw - 48px);
  background: var(--surface);
  border-radius: var(--radius-lg);
  padding: 20px 22px;
  box-shadow: var(--shadow-lg, 0 8px 30px rgba(0, 0, 0, 0.2));
}

.modal-title {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 10px;
}

.modal-desc {
  font-size: 12.5px;
  color: var(--muted);
  line-height: 1.6;
  margin-bottom: 14px;
}

.modal-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.modal-row .k {
  color: var(--muted);
  font-size: 13px;
  flex-shrink: 0;
}

.modal-preview {
  font-size: 13px;
  margin-bottom: 14px;
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.archive-hint {
  font-size: 12px;
  color: var(--danger);
}

/* 归档历史抽屉（批 3） */
.archive-empty {
  color: var(--muted);
  font-size: 13px;
  padding: 24px 0;
  text-align: center;
}

.archive-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid var(--border);
}

.archive-name {
  font-size: 13px;
  word-break: break-all;
}

.archive-meta {
  color: var(--muted);
  font-size: 12px;
  margin-top: 2px;
}

/* 操作区分隔线：常规导出组与破坏性归档清理分区 */
.action-sep {
  width: 1px;
  height: 22px;
  background: var(--border);
  align-self: center;
}
</style>
