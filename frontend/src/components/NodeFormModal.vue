<template>
  <div class="modal-overlay node-form-overlay" :style="{ display: visible ? 'flex' : 'none' }">
    <div ref="dialogEl" tabindex="-1" role="dialog" aria-modal="true" class="modal" style="max-width: 720px">
      <div class="modal-header">
        <div class="ht">
          <h2>{{ title }}</h2>
          <p class="modal-desc">登记 Edge 网关节点并纳入集群管理；保存后需发布配置到节点生效</p>
        </div>
        <div v-if="headerChips.length" class="modal-meta">
          <span v-for="c in headerChips" :key="c.label" class="chip">{{ c.label }}</span>
        </div>
        <button class="modal-close" @click="emit('close')">&times;</button>
      </div>
      <div class="modal-body">
        <div class="form-row">
          <div class="form-group">
            <label class="form-label">所属集群 <span class="required">*</span></label>
            <ClusterSelect
              v-model="form.cluster_id"
              :clusters="clusters"
              :disabled="clusterLocked"
              @change="clearError('cluster_id')"
            />
            <div v-if="formErrors.cluster_id" class="form-error">{{ formErrors.cluster_id }}</div>
          </div>
          <div class="form-group">
            <label class="form-label">状态 <span class="required">*</span></label>
            <div class="status-seg node-form-status" role="group" aria-label="状态">
              <button
                type="button"
                :class="{ on: form.status === 1 }"
                :aria-pressed="form.status === 1"
                @click="setStatus(1)"
              >
                启用
              </button>
              <button
                type="button"
                :class="{ on: form.status === 0 }"
                :aria-pressed="form.status === 0"
                @click="setStatus(0)"
              >
                禁用
              </button>
            </div>
            <div v-if="formErrors.status" class="form-error">{{ formErrors.status }}</div>
          </div>
        </div>
        <div class="form-hint node-form-status-hint">
          禁用的节点不进入中继网关流量白名单（不承载业务流量），但仍可执行节点任务与状态查询
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">IP 地址 <span class="required">*</span></label>
            <a-input
              v-model:value="form.ip"
              class="node-form-ip"
              placeholder="10.0.0.1"
              @update:value="clearError('ip')"
            />
            <div v-if="formErrors.ip" class="form-error">{{ formErrors.ip }}</div>
          </div>
          <div class="form-group">
            <label class="form-label">SSH端口</label>
            <a-input-number
              v-model:value="form.ssh_port"
              class="node-form-ssh-port"
              :min="1"
              :max="65535"
              style="width: 100%"
              placeholder="默认 22"
              @update:value="clearError('ssh_port')"
            />
            <div v-if="formErrors.ssh_port" class="form-error">{{ formErrors.ssh_port }}</div>
          </div>
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">服务端口 <span class="required">*</span></label>
            <a-input-number
              v-model:value="form.service_port"
              class="node-form-service-port"
              :min="1"
              :max="65535"
              style="width: 100%"
              @update:value="clearError('service_port')"
            />
            <div v-if="formErrors.service_port" class="form-error">{{ formErrors.service_port }}</div>
          </div>
          <div class="form-group">
            <label class="form-label">管理端口 <span class="required">*</span></label>
            <a-input-number
              v-model:value="form.management_port"
              class="node-form-management-port"
              :min="1"
              :max="65535"
              style="width: 100%"
              @update:value="clearError('management_port')"
            />
            <div v-if="formErrors.management_port" class="form-error">{{ formErrors.management_port }}</div>
          </div>
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">OpenResty 安装路径 <span class="required">*</span></label>
            <a-input
              v-model:value="form.openresty_path"
              class="node-form-openresty-path"
              placeholder="/usr/local/nginx"
              @update:value="clearError('openresty_path')"
            />
            <div v-if="formErrors.openresty_path" class="form-error">{{ formErrors.openresty_path }}</div>
          </div>
          <div class="form-group">
            <label class="form-label">Edge 安装路径 <span class="required">*</span></label>
            <a-input
              v-model:value="form.edge_path"
              class="node-form-edge-path"
              placeholder="运行时路径，如 /edge/node1"
              @update:value="clearError('edge_path')"
            />
            <div v-if="formErrors.edge_path" class="form-error">{{ formErrors.edge_path }}</div>
          </div>
        </div>
      </div>
      <div class="modal-footer">
        <button class="btn btn-secondary" @click="emit('close')">取消</button>
        <button class="btn btn-primary node-form-submit" :disabled="submitting" @click="handleSubmit">
          {{ submitting ? '提交中...' : isEdit ? '保存' : '创建' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 节点单条新增/编辑共享表单（B2b-1，对齐 B1 的 UpstreamFormModal/RouteFormModal 先例）。
 *
 * 取代两处内联实现：统一管理面板节点 Tab（原 ClusterNodes，现为 NodeList 的 scoped 形态）、
 * 节点管理页 NodeList 的旧内联表单。
 * 字段 = 两侧并集（页面多「所属集群」），校验取两侧更严格者：
 * - IP：必填 + IPv4 正则
 * - 服务端口 / 管理端口：必填 + 1-65535；SSH 端口可选（同样 1-65535）
 * - OpenResty 安装路径 / Edge 安装路径：必填 + `/` 开头 + 末尾非 `/` + 最多 255 字符
 * 提交（POST/PUT /clusters/{id}/nodes）与成功后反馈收进组件，宿主只负责刷新列表。
 *
 * 校验形态（node-form-modal-validation-unify，2026-12-03）：由 antd `<a-form :rules>` 改为
 * 全站多数派的手写 `formErrors` + `.form-error` 行——错误提示同步结算、标签在上、与其余
 * 10 个表单一致；文案与边界一字未改。
 */
import { computed, reactive, ref, watch } from 'vue'
import { message } from 'ant-design-vue'
import api from '@/api'
import ClusterSelect from '@/components/ClusterSelect.vue'
import { getApiErrorMessage } from '@/utils/error'
import { useModalA11y } from '@/composables/useModalA11y'

interface NodeLike {
  id?: number
  cluster_id?: number
  ip?: string
  service_port?: number
  management_port?: number
  ssh_port?: number
  edge_path?: string
  openresty_path?: string
  status?: number
}

const props = withDefaults(
  defineProps<{
    visible: boolean
    /** 编辑源记录；复制态下作为预填源（配合 copyingNode） */
    editingNode?: NodeLike | null
    /** 复制态：以 editingNode 为模板新建（IP 清空、标题「复制节点」、提交走 POST） */
    copyingNode?: boolean
    clusters: { id: number; name: string; display_name?: string }[]
    /** 新增态预选集群（面板场景：当前集群） */
    defaultClusterId?: number | null
    /** 锁定集群选择（面板场景：集群由上下文决定；编辑态本来已禁用） */
    lockCluster?: boolean
  }>(),
  {
    editingNode: null,
    copyingNode: false,
    defaultClusterId: null,
    lockCluster: false,
  },
)

const emit = defineEmits<{
  close: []
  saved: []
}>()

/** IPv4 校验与服务端同口径（与 utils/nodeImport 一致） */
const IP_PATTERN = /^(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)$/

const submitting = ref(false)

const form = reactive({
  cluster_id: '' as number | string,
  ip: '',
  service_port: 80 as number | null,
  management_port: 9180 as number | null,
  ssh_port: 22 as number | null,
  edge_path: '',
  openresty_path: '',
  status: 1,
})

/** 字段级错误（单点：提交时整批赋值，字段变更时清掉本字段） */
const formErrors = reactive<Record<string, string>>({})

const isEdit = computed(() => !!props.editingNode && !props.copyingNode)
const title = computed(() => (props.copyingNode ? '复制节点' : isEdit.value ? '编辑节点' : '添加节点'))
/** 集群锁定：面板恒锁定；页面仅编辑态禁用（新增/复制可改） */
const clusterLocked = computed(() => props.lockCluster || isEdit.value)
// 头部元信息 chips（modal-universal-redesign J 语言）：作用对象=所选集群，选集群后显示
const headerChips = computed(() => {
  const c = props.clusters.find((x) => String(x.id) === String(form.cluster_id))
  return c ? [{ label: `集群 · ${c.display_name || c.name}` }] : []
})

function clearError(key: string): void {
  formErrors[key] = ''
}

/** 状态分段选择（启用│禁用）：点击即改值并清本字段错误（提取为函数，避免模板内多语句） */
function setStatus(v: number): void {
  form.status = v
  clearError('status')
}

function portError(label: string, value: number | string | null | undefined, optional: boolean): string {
  if (value === null || value === undefined || value === '') {
    return optional ? '' : `请输入${label}`
  }
  const num = Number(value)
  if (!Number.isInteger(num) || num < 1 || num > 65535) {
    return '请输入有效的端口号 (1-65535)'
  }
  return ''
}

function pathError(label: string, value: string | undefined): string {
  const v = (value || '').trim()
  if (!v) return `请输入 ${label}`
  if (!v.startsWith('/')) return '路径必须以 / 开头'
  if (v.endsWith('/')) return '路径末尾不能为 /'
  if (v.length > 255) return '最多255个字符'
  return ''
}

/** 同步整批校验（原 antd rules 的 7 条规则逐条迁移，文案与顺序不变） */
function validateAll(): boolean {
  formErrors.cluster_id =
    form.cluster_id === '' || form.cluster_id === null || form.cluster_id === undefined ? '请选择所属集群' : ''
  const ip = (form.ip || '').trim()
  formErrors.ip = !ip ? '请输入 IP 地址' : !IP_PATTERN.test(ip) ? 'IP 地址格式不正确' : ''
  formErrors.service_port = portError('服务端口', form.service_port, false)
  formErrors.management_port = portError('管理端口', form.management_port, false)
  formErrors.ssh_port = portError('SSH端口', form.ssh_port, true)
  formErrors.openresty_path = pathError('OpenResty 安装路径', form.openresty_path)
  formErrors.edge_path = pathError('Edge 安装路径', form.edge_path)
  formErrors.status = form.status === null || form.status === undefined ? '请选择状态' : ''
  return !Object.values(formErrors).some(Boolean)
}

function resetForm() {
  const source = props.editingNode
  form.cluster_id =
    props.defaultClusterId ?? (source?.cluster_id !== undefined && source?.cluster_id !== null ? source.cluster_id : '')
  form.ip = props.copyingNode ? '' : source?.ip || ''
  form.service_port = source?.service_port ?? 80
  form.management_port = source?.management_port ?? 9180
  form.ssh_port = source?.ssh_port ?? 22
  form.edge_path = source?.edge_path || ''
  form.openresty_path = source?.openresty_path || ''
  form.status = source?.status ?? 1
  for (const key of Object.keys(formErrors)) formErrors[key] = ''
}

watch(
  [() => props.visible, () => props.editingNode, () => props.copyingNode],
  () => {
    if (!props.visible) return
    resetForm()
  },
  { immediate: true },
)

async function handleSubmit() {
  if (!validateAll()) return
  submitting.value = true
  try {
    const payload = {
      ip: form.ip.trim(),
      service_port: Number(form.service_port),
      management_port: Number(form.management_port),
      ssh_port: form.ssh_port === null || form.ssh_port === undefined ? undefined : Number(form.ssh_port),
      edge_path: form.edge_path.trim(),
      openresty_path: form.openresty_path.trim(),
      status: form.status,
    }
    if (isEdit.value && props.editingNode?.id !== undefined) {
      const clusterId = props.editingNode.cluster_id ?? Number(form.cluster_id)
      await api.put(`/clusters/${clusterId}/nodes/${props.editingNode.id}`, payload)
      message.success('节点已更新')
    } else {
      await api.post(`/clusters/${Number(form.cluster_id)}/nodes`, payload)
      message.success('节点已添加')
    }
    emit('saved')
    emit('close')
  } catch (error: unknown) {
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
/* 状态二值字段（modal-scroll-redesign ①）：「启用│禁用」分段选择，不拉伸、保持半宽列节奏 */
.status-seg {
  display: inline-flex;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  overflow: hidden;
  width: max-content;
}
.status-seg button {
  height: 36px;
  padding: 0 22px;
  border: none;
  background: var(--surface);
  font-size: 13px;
  font-family: var(--font-body);
  color: var(--muted);
  cursor: pointer;
  transition:
    background 0.15s,
    color 0.15s;
}
.status-seg button + button {
  border-left: 1px solid var(--border);
}
.status-seg button.on {
  background: var(--accent-bg);
  color: var(--accent);
  font-weight: 600;
}
.status-seg button:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}
/* 禁用后果说明：整行置于状态行下方（而非挤在半宽格内折行） */
.node-form-status-hint {
  margin: -6px 0 16px;
}
</style>
