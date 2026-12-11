<template>
  <div class="modal-overlay" :style="{ display: visible ? 'flex' : 'none' }">
    <div ref="dialogEl" tabindex="-1" role="dialog" aria-modal="true" class="modal modal-wide" style="max-width: 860px">
      <div class="modal-header">
        <div class="ht">
          <h2>{{ copyingRoute ? '复制路由' : editingRoute ? '编辑路由' : '新建路由' }}</h2>
          <p class="modal-desc">路由决定流量如何匹配并转发到上游；发布后写入 Edge 并生成版本</p>
        </div>
        <div v-if="headerChips.length" class="modal-meta">
          <span v-for="c in headerChips" :key="c.label" class="chip">{{ c.label }}</span>
        </div>
        <button class="modal-close" @click="$emit('close')">&times;</button>
      </div>

      <!-- Tab Bar -->
      <div class="tab-bar">
        <button class="tab-btn" :class="{ active: activeTab === 'basic' }" @click="activeTab = 'basic'">
          基础配置
        </button>
        <button class="tab-btn" :class="{ active: activeTab === 'advanced' }" @click="activeTab = 'advanced'">
          高级匹配
        </button>
        <button class="tab-btn" :class="{ active: activeTab === 'plugins' }" @click="activeTab = 'plugins'">
          插件管理
        </button>
        <button class="tab-btn" :class="{ active: activeTab === 'pluginGroups' }" @click="activeTab = 'pluginGroups'">
          插件组
        </button>
      </div>

      <div class="modal-body">
        <!-- ── 基础配置 ── -->
        <div v-show="activeTab === 'basic'">
          <div class="form-row">
            <div class="form-group">
              <label class="form-label">名称 <span class="required">*</span></label>
              <input v-model="form.name" type="text" class="form-input" placeholder="请输入路由名称" />
              <div v-if="formErrors.name" class="form-error">{{ formErrors.name }}</div>
            </div>
            <div class="form-group">
              <label class="form-label">URI <span class="required">*</span></label>
              <input v-model="form.uri" type="text" class="form-input" placeholder="如: /api/*" />
              <div v-if="formErrors.uri" class="form-error">{{ formErrors.uri }}</div>
            </div>
          </div>

          <div class="form-row">
            <div class="form-group">
              <label class="form-label">所属集群 <span class="required">*</span></label>
              <ClusterSelect
                v-model="form.cluster_id"
                :clusters="clusters"
                :disabled="(!!editingRoute && !copyingRoute) || !!lockCluster"
                :class="{ 'has-error': formErrors.cluster_id }"
              />
              <div v-if="formErrors.cluster_id" class="form-error">{{ formErrors.cluster_id }}</div>
            </div>
            <div class="form-group">
              <label class="form-label">请求方法 <span class="required">*</span></label>
              <div class="method-chips">
                <span
                  v-for="m in ALL_METHODS"
                  :key="m"
                  class="method-chip"
                  :class="{ selected: form.methods.includes(m) }"
                  @click="toggleMethod(m)"
                  >{{ m }}</span
                >
              </div>
              <div style="margin-top: 4px">
                <label class="checkbox-label" style="font-size: 12px">
                  <input type="checkbox" :checked="allMethodsSelected" @change="toggleAllMethods" />
                  <span>{{ allMethodsSelected ? '取消全选' : '全选' }}</span>
                </label>
              </div>
              <div v-if="formErrors.methods" class="form-error">{{ formErrors.methods }}</div>
            </div>
          </div>

          <div class="form-row">
            <div class="form-group">
              <label class="form-label">上游 <span class="required">*</span></label>
              <select v-model="form.upstream_id" class="form-input">
                <option value="">请选择上游</option>
                <option v-for="u in upstreams" :key="u.id" :value="u.id">{{ u.name }}</option>
              </select>
              <div v-if="formErrors.upstream_id" class="form-error">{{ formErrors.upstream_id }}</div>
            </div>
            <div class="form-group">
              <label class="form-label">优先级 <span class="required">*</span></label>
              <input
                v-model.number="form.priority"
                type="number"
                class="form-input"
                :class="{ 'has-error': formErrors.priority }"
                min="0"
                placeholder="0"
              />
              <!-- 7.5（C6）：优先级语义提示 -->
              <div class="form-hint">数值越大越优先匹配</div>
              <span class="form-error" v-if="formErrors.priority">{{ formErrors.priority }}</span>
            </div>
          </div>

          <div class="form-row">
            <div class="form-group">
              <label class="form-label">状态</label>
              <select v-model="form.status" class="form-input">
                <option :value="1">正常</option>
                <option :value="0">禁用</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">描述</label>
              <input v-model="form.description" type="text" class="form-input" placeholder="描述信息" />
            </div>
          </div>

          <div class="form-row">
            <div class="form-group">
              <label class="checkbox-label">
                <input type="checkbox" v-model="form.advancedEnabled" />
                <span>开启高级匹配</span>
              </label>
              <div class="form-hint">开启后在"高级匹配"页配置请求条件</div>
            </div>
            <div class="form-group">
              <label class="checkbox-label">
                <input type="checkbox" v-model="form.enableWebsocket" />
                <span>启用 WebSocket</span>
              </label>
              <div class="form-hint">开启 WebSocket 代理支持，允许双向通信</div>
            </div>
          </div>
        </div>

        <!-- ── 高级匹配 ── -->
        <div v-show="activeTab === 'advanced'">
          <template v-if="form.advancedEnabled">
            <RouteAdvancedMatch
              :key="formSession"
              :enabled="form.advancedEnabled"
              :model-value="{ vars: form.advancedMatch.vars }"
              @update:model-value="
                (val: any) => {
                  form.advancedMatch.vars = val.vars || []
                }
              "
            />
          </template>
          <div v-else class="advanced-disabled-hint">
            <span class="hint-icon">&#x26A0;</span>
            高级匹配未启用，请在"基础配置"中开启
          </div>
        </div>

        <!-- ── 插件管理 ── -->
        <div v-show="activeTab === 'plugins'">
          <PluginSelector v-model="form.plugins" :plugins="availablePlugins" :upstreams="pluginUpstreamOptions" />
        </div>

        <!-- ── 插件组 ── -->
        <div v-show="activeTab === 'pluginGroups'">
          <div v-if="clusterPluginGroups.length === 0" class="advanced-disabled-hint">
            暂无插件组，请先在左侧菜单「插件组」页面创建
          </div>
          <div v-else>
            <div class="form-hint" style="margin-bottom: 12px">勾选要关联到此路由的插件组，插件配置将合并到路由中</div>
            <div class="pg-list">
              <div
                v-for="pg in clusterPluginGroups"
                :key="pg.id"
                class="plugin-config-card"
                :class="{ selected: isPluginGroupSelected(pg.edge_uuid || '') }"
                @click="togglePluginGroup(pg)"
              >
                <div class="pg-item-header">
                  <input
                    type="checkbox"
                    class="pg-checkbox"
                    :checked="isPluginGroupSelected(pg.edge_uuid || '')"
                    @click.stop="togglePluginGroup(pg)"
                  />
                  <strong class="pg-item-name">{{ pg.name }}</strong>
                  <!-- M3：未发布不显示 v0（系统中不存在 v0 版本），显示「未发布」标签 -->
                  <span v-if="pg.current_version" class="pg-item-version">v{{ pg.current_version }}</span>
                  <span v-else class="pg-item-version pg-item-unpublished">未发布</span>
                </div>
                <div class="pg-item-plugins">
                  <span v-for="(pcfg, pname) in pg.plugins" :key="pname" class="pg-item-tag">{{ pname }}</span>
                </div>
                <div v-if="pg.description" class="pg-item-desc">{{ pg.description }}</div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="modal-footer">
        <button class="btn btn-secondary" @click="$emit('close')">取消</button>
        <button class="btn btn-primary" :disabled="submitting" @click="handleSubmit">
          {{ submitting ? '提交中...' : '保存' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, computed } from 'vue'
import ClusterSelect from '@/components/ClusterSelect.vue'
import { message } from 'ant-design-vue'
import api from '@/api'
import { fetchAllApiPages } from '@/api/fullList'
import { getApiErrorMessage } from '@/utils/error'
import { toUpstreamSelectOptions } from '@/utils/upstreamOptions'
import RouteAdvancedMatch from '@/components/RouteAdvancedMatch.vue'
import PluginSelector from '@/components/PluginSelector.vue'
import { showOverlayModal } from '@/composables/useOverlayModal'
import type { RouteVarRule } from '@/types'
import { useModalA11y } from '@/composables/useModalA11y'

const props = defineProps<{
  visible: boolean
  editingRoute: any | null
  copyingRoute?: boolean
  clusters: { id: number; name: string; display_name?: string }[]
  /** 7.6：深链进入时新建表单预选的集群 id；不传/为空不预选 */
  defaultClusterId?: number | null
  /** 锁定集群选择（面板场景：集群由上下文决定，不可改） */
  lockCluster?: boolean
}>()

const emit = defineEmits<{
  close: []
  saved: []
  /** route-save-publish-guidance 1.3：引导「立即发布」交回调方打开既有 PublishConfirmModal，不自动发布 */
  'publish-requested': [
    payload: { clusterId: number; routeId: number | null; name: string; currentVersion: number | null },
  ]
}>()

const ALL_METHODS = ['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'HEAD', 'OPTIONS', 'CONNECT', 'TRACE']

const activeTab = ref('basic')
// 每次打开弹窗自增：作为 RouteAdvancedMatch 的 :key，按会话重挂载，
// 杜绝上一会话的条件行/JSON 编辑器状态跨路由残留（route-form-modal-state-reset）
const formSession = ref(0)
const submitting = ref(false)
const formErrors = reactive<Record<string, string>>({})
const upstreams = ref<any[]>([])
/** traffic_split 上游分发目标选项（value 优先 edge_uuid，与统一管理侧 ClusterRoutes 同语义） */
const pluginUpstreamOptions = computed(() => toUpstreamSelectOptions(upstreams.value))
const availablePlugins = ref<any[]>([])
const clusterPluginGroups = ref<any[]>([])
const pluginConfigIds = ref<string[]>([])

// 头部元信息 chips（modal-universal-redesign J 语言）：作用对象=所选集群，选集群后显示
const headerChips = computed(() => {
  const c = props.clusters.find((x) => String(x.id) === String(form.cluster_id))
  return c ? [{ label: `集群 · ${c.display_name || c.name}` }] : []
})

const form = reactive({
  name: '',
  uri: '',
  methods: [] as string[],
  priority: 0,
  status: 1,
  cluster_id: '' as number | string,
  upstream_id: '' as number | string | null,
  description: '',
  advancedEnabled: false,
  enableWebsocket: false,
  advancedMatch: { vars: [] as RouteVarRule[] },
  plugins: [] as { plugin_name: string; config: string }[],
})

const allMethodsSelected = computed(() => form.methods.length === ALL_METHODS.length)

function toggleMethod(m: string) {
  const idx = form.methods.indexOf(m)
  if (idx >= 0) form.methods.splice(idx, 1)
  else form.methods.push(m)
}

function toggleAllMethods() {
  form.methods = allMethodsSelected.value ? [] : [...ALL_METHODS]
}

async function loadUpstreams(cid: number) {
  try {
    upstreams.value = await fetchAllApiPages(`/clusters/${cid}/upstreams`, {}, { label: '上游清单' })
  } catch (e: any) {
    upstreams.value = []
    console.error(`加载上游列表失败 (cluster ${cid}):`, e)
  }
}

async function loadPlugins() {
  try {
    const res = await api.get('/plugins/builtin')
    availablePlugins.value = res.data.plugins || []
  } catch {
    availablePlugins.value = []
  }
}

async function loadPluginGroups(cid: number) {
  try {
    clusterPluginGroups.value = await fetchAllApiPages(`/clusters/${cid}/plugin_configs`, {}, { label: '插件组清单' })
  } catch {
    clusterPluginGroups.value = []
  }
}

function isPluginGroupSelected(edgeUuid: string): boolean {
  return pluginConfigIds.value.includes(edgeUuid)
}

function togglePluginGroup(pg: any) {
  const uuid = pg.edge_uuid || ''
  if (pluginConfigIds.value.includes(uuid)) {
    pluginConfigIds.value = pluginConfigIds.value.filter((id) => id !== uuid)
  } else {
    pluginConfigIds.value.push(uuid)
  }
}

watch(
  () => form.cluster_id,
  (cid) => {
    if (cid) {
      loadUpstreams(Number(cid))
      loadPluginGroups(Number(cid))
    }
  },
)

watch(
  () => props.visible,
  async (v) => {
    if (!v) return
    formSession.value++
    formErrors.name = ''
    formErrors.uri = ''
    formErrors.cluster_id = ''
    formErrors.upstream_id = ''
    formErrors.methods = ''
    formErrors.priority = ''

    // 表单回填必须在任何 await 之前同步完成：RouteAdvancedMatch 的 modelValue watch 是
    // immediate 的，:key 重挂载的新实例会在挂载当拍解析 form.advancedMatch——若此时还是
    // 上一路由的旧值（async 间隙），就会把旧条件解析进新会话，随后被防误清守卫吞掉
    // （route-form-modal-state-reset）。
    if (props.editingRoute) {
      const r = props.editingRoute
      form.name = props.copyingRoute ? `复制_${r.name}` : r.name
      form.uri = r.uri
      form.priority = r.priority ?? 0
      form.status = r.status ?? 1
      form.cluster_id = r.cluster_id
      form.description = r.description || ''
      form.upstream_id = r.upstream_id
      form.methods = (r.methods || '').split(',').filter(Boolean)
      form.advancedEnabled = !!(r.advanced_match_enabled || (r.vars && r.vars.length > 0))
      form.advancedMatch = { vars: r.vars || [] }
      form.enableWebsocket = !!r.enable_websocket
      pluginConfigIds.value = r.plugin_config_ids || []
      form.plugins = []
    } else {
      form.name = ''
      form.uri = ''
      form.priority = 0
      form.status = 1
      // 7.6：深链场景预选集群；普通入口 defaultClusterId 为空不预选
      form.cluster_id = props.defaultClusterId ?? ''
      form.description = ''
      form.upstream_id = ''
      form.methods = []
      form.advancedEnabled = false
      form.enableWebsocket = false
      form.advancedMatch = { vars: [] }
      form.plugins = []
      // 编辑→新建流程：不重置会残留上一路由的插件组勾选并写进新路由（route-form-modal-state-reset）
      pluginConfigIds.value = []
    }

    await loadPlugins()
    if (props.editingRoute) {
      const r = props.editingRoute
      // Load plugins from API
      if (r.id && r.cluster_id) {
        try {
          const res = await api.get(`/clusters/${r.cluster_id}/routes/${r.id}/plugins`)
          form.plugins = (res.data.plugins || []).map((p: any) => ({
            plugin_name: p.plugin_name,
            config: typeof p.config === 'string' ? p.config : JSON.stringify(p.config || {}),
          }))
        } catch {
          form.plugins = []
        }
      }
      if (r.cluster_id) {
        await loadUpstreams(r.cluster_id)
        await loadPluginGroups(r.cluster_id)
      }
    }
    activeTab.value = 'basic'
  },
)

function validateForm(): boolean {
  formErrors.name = ''
  formErrors.uri = ''
  formErrors.cluster_id = ''
  formErrors.upstream_id = ''
  formErrors.methods = ''
  formErrors.priority = ''

  if (!form.name.trim()) {
    formErrors.name = '请输入路由名称'
    return false
  }
  if (!form.uri.trim()) {
    formErrors.uri = '请输入URI'
    return false
  }
  if (!form.uri.startsWith('/')) {
    formErrors.uri = 'URI 必须以 / 开头'
    return false
  }
  if (!form.cluster_id) {
    formErrors.cluster_id = '请选择所属集群'
    return false
  }
  if (!form.upstream_id) {
    formErrors.upstream_id = '请选择上游'
    return false
  }
  if (form.methods.length === 0) {
    formErrors.methods = '请至少选择一种请求方法'
    return false
  }
  if (form.priority === undefined || form.priority === null || isNaN(Number(form.priority))) {
    formErrors.priority = '请输入优先级'
    return false
  }
  return true
}

// 校验失败的全局反馈文案映射（字段中文名，与后端字段名一一对应）
const FIELD_LABELS: Record<string, string> = {
  name: '名称',
  uri: 'URI',
  cluster_id: '所属集群',
  upstream_id: '上游',
  methods: '请求方法',
  priority: '优先级',
}

// ── 保存后发布引导（route-save-publish-guidance 1.2/1.4） ───────────────────
// 先关表单再弹引导（useOverlayModal 挂 body、z-index 2000，不叠遮罩）；
// 「立即发布」经 emit 交回调方（RouteList）打开既有 PublishConfirmModal，系统不自动发布。
// DNS 查询路由的发布在「DNS 代理」页执行（列表侧行内发布本已禁用），引导不给发布出口，
// 否则保存引导会成为绕过该禁用的第二条路径。
function isDnsRouteForm(): boolean {
  return (form.plugins || []).some((p: any) => p?.plugin_name === 'dns_upstream')
}

/** 复制产物是新路由（无版本），只有真编辑才带 current_version 供发布弹窗提示「将创建 v(N+1)」 */
function currentVersionForPublish(): number | null {
  if (!props.editingRoute || props.copyingRoute) return null
  return props.editingRoute.current_version ?? null
}

function announceUnpublished(clusterId: number | string, routeId: number | null) {
  if (isDnsRouteForm()) {
    showOverlayModal({
      title: '保存成功',
      content: '配置尚未发布。DNS 路由请在「DNS 代理」页管理，发布后才会推送到 Edge 节点生效。',
      okText: '知道了',
      showCancel: false,
    })
    return
  }
  showOverlayModal({
    title: '保存成功',
    content: '配置尚未发布，发布后才会推送到 Edge 节点生效。',
    okText: '立即发布',
    cancelText: '稍后',
    onOk: () => {
      emit('publish-requested', {
        clusterId: Number(clusterId),
        routeId,
        name: form.name,
        currentVersion: currentVersionForPublish(),
      })
    },
  })
}

async function handleSubmit() {
  if (!validateForm()) {
    // 校验失败必须给全局可见反馈（参照统一管理侧）：内联红字全在基础 tab，
    // 用户停留在其他 tab 时静默 return 会表现为「存盘无反应」（2026-11-10 实测）
    const firstKey = Object.keys(FIELD_LABELS).find((k) => formErrors[k])
    message.error(firstKey ? `请填写必填字段: ${FIELD_LABELS[firstKey]}` : '请检查表单填写是否完整')
    activeTab.value = 'basic'
    return
  }
  submitting.value = true
  try {
    const data: Record<string, any> = {
      name: form.name,
      uri: form.uri,
      methods: form.methods.join(','),
      priority: form.priority,
      status: form.status,
      description: form.description,
      upstream_id: form.upstream_id,
      advanced_match_enabled: form.advancedEnabled,
    }
    // 关闭时也必须显式带 vars=[]：后端 update_route 是 model_dump(exclude_unset=True)
    // 部分更新语义，缺字段=保留旧值，旧条件会在下次进入编辑时经「vars 存在即视为
    // 开启」的回填逻辑复活开关（关闭态必须显式清空，不能依赖缺字段）
    data.vars = form.advancedEnabled ? form.advancedMatch.vars : []
    data.plugin_config_ids = pluginConfigIds.value
    data.enable_websocket = form.enableWebsocket
    const cid = form.cluster_id
    let routeId: number | null = null
    if (props.editingRoute && !props.copyingRoute) {
      await api.put(`/clusters/${cid}/routes/${props.editingRoute.id}`, data)
      routeId = props.editingRoute.id
    } else {
      if (props.copyingRoute) data.name = form.name
      const res = await api.post(`/clusters/${cid}/routes`, data)
      routeId = res.data.id
    }
    if (routeId) {
      await api.put(`/clusters/${cid}/routes/${routeId}/plugins`, {
        plugins: form.plugins.map((p: any) => ({ plugin_name: p.plugin_name, config: p.config })),
      })
    }
    // save-guide-single-feedback：单通道——保存成功的反馈由下方引导弹窗单一承担（弹窗本身标题即
    // 「保存成功」，再弹 toast 属同一信息重复；2026-11-22 复查：当年另一条理由「toast 被 2000 遮罩
    // 盖住」已随层级阶梯（toast 抬到 3000）失效，但单通道取舍不变——不要因层级修好而恢复 toast）
    emit('saved')
    emit('close')
    announceUnpublished(cid, routeId)
  } catch (error) {
    // 保存失败透因（batch1 组5 5.2）：经 getApiErrorMessage 透出后端 detail（重名冲突等）
    message.error(getApiErrorMessage(error))
  } finally {
    submitting.value = false
  }
}
/** 弹窗可访问性（modal-a11y-shell）：Esc 只关最上层 + 焦点进/出 */
const dialogEl = ref<HTMLElement | null>(null)
useModalA11y(
  () => props.visible,
  () => emit('close'),
  dialogEl,
)
</script>

<style scoped>
.form-row {
  display: flex;
  gap: 16px;
  margin-bottom: 0;
}
.form-group {
  flex: 1;
  margin-bottom: 16px;
}

/* Tab Bar */
.tab-bar {
  display: flex;
  gap: 0;
  border-bottom: 1px solid var(--border);
  padding: 0 20px;
  background: var(--surface);
}
.tab-btn {
  padding: 10px 20px;
  border: none;
  background: transparent;
  font-size: 13px;
  font-weight: 500;
  color: var(--muted);
  cursor: pointer;
  border-bottom: 2px solid transparent;
  transition: all 0.15s;
  font-family: var(--font-body);
}
.tab-btn:hover {
  color: var(--fg);
}
.tab-btn.active {
  color: var(--accent);
  border-bottom-color: var(--accent);
}

.form-label {
  display: block;
  margin-bottom: 6px;
  font-size: 13px;
  color: var(--muted);
  font-weight: 500;
}

.required {
  color: var(--danger);
}

.form-hint {
  font-size: 11px;
  color: var(--muted);
  margin-top: 4px;
}

.form-error {
  font-size: 12px;
  color: var(--danger);
  margin-top: 2px;
}

.method-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.method-chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 3px 14px;
  border-radius: 14px;
  font-size: 12px;
  font-weight: 600;
  font-family: var(--font-mono);
  cursor: pointer;
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--muted);
  user-select: none;
  transition: all 0.15s;
  height: 28px;
}
.method-chip:hover {
  border-color: var(--accent);
  color: var(--accent);
}
.method-chip.selected {
  background: var(--accent-bg);
  border-color: var(--accent);
  color: var(--accent);
}

.checkbox-label {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--fg);
  cursor: pointer;
}
.checkbox-label input[type='checkbox'] {
  width: 16px;
  height: 16px;
  accent-color: var(--accent);
}

/* ── Advanced disabled hint ── */
.advanced-disabled-hint {
  text-align: center;
  padding: 40px 20px;
  color: var(--muted);
  font-size: 13px;
}
.hint-icon {
  font-size: 18px;
  margin-right: 8px;
}

/* ── Plugin Groups ── */
.pg-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 400px;
  overflow-y: auto;
}
.plugin-config-card {
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 16px;
  cursor: pointer;
  transition: all 0.2s;
  background: var(--surface);
}
.plugin-config-card:hover {
  box-shadow: var(--shadow-md);
  border-color: var(--accent);
}
.plugin-config-card.selected {
  border-color: var(--accent);
  background: var(--accent-faint);
}
.pg-item-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}
.pg-checkbox {
  width: 16px;
  height: 16px;
  accent-color: var(--accent);
  cursor: pointer;
}
.pg-item-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--fg);
}
.pg-item-version {
  font-size: 11px;
  color: var(--muted);
  font-family: var(--font-mono);
  margin-left: auto;
}
.pg-item-unpublished {
  color: #fa8c16;
}
.pg-item-plugins {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
  margin-bottom: 4px;
}
.pg-item-tag {
  display: inline-block;
  padding: 1px 7px;
  border-radius: 3px;
  font-size: 11px;
  font-family: var(--font-mono);
  background: var(--accent-faint);
  color: var(--accent);
}
.pg-item-desc {
  font-size: 12px;
  color: var(--muted);
}
</style>
