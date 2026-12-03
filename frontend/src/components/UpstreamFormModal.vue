<template>
  <div class="modal-overlay" :style="{ display: visible ? 'flex' : 'none' }">
    <div ref="dialogEl" tabindex="-1" role="dialog" aria-modal="true" class="modal modal-wide" style="max-width: 800px">
      <div class="modal-header">
        <div class="ht">
          <h2>{{ copyingUpstream ? '复制上游' : editingUpstream ? '编辑上游' : '添加上游' }}</h2>
          <p class="modal-desc">上游 = 一组后端目标节点；路由通过上游名称引用，发布后写入 Edge</p>
        </div>
        <div v-if="headerChips.length" class="modal-meta">
          <span v-for="c in headerChips" :key="c.label" class="chip">{{ c.label }}</span>
        </div>
        <button class="modal-close" @click="requestClose">&times;</button>
      </div>

      <!-- Tab Bar -->
      <div class="tab-bar">
        <button class="tab-btn" :class="{ active: activeTab === 'basic' }" @click="activeTab = 'basic'">
          基础配置
        </button>
        <button class="tab-btn" :class="{ active: activeTab === 'advanced' }" @click="activeTab = 'advanced'">
          高级配置
        </button>
      </div>

      <div class="modal-body">
        <!-- ── 基础配置 ── -->
        <div v-show="activeTab === 'basic'">
          <div class="form-row">
            <div class="form-group">
              <label class="form-label">名称 <span class="required">*</span></label>
              <input v-model="form.name" type="text" class="form-input" placeholder="请输入上游名称" />
              <div v-if="formErrors.name" class="form-error">{{ formErrors.name }}</div>
            </div>
            <div class="form-group">
              <label class="form-label">所属集群 <span class="required">*</span></label>
              <ClusterSelect
                v-model="form.cluster_id"
                :clusters="clusters"
                :disabled="!!editingUpstream || !!lockCluster"
                :class="{ 'has-error': formErrors.cluster_id }"
              />
              <div v-if="formErrors.cluster_id" class="form-error">{{ formErrors.cluster_id }}</div>
            </div>
          </div>

          <div class="form-row">
            <div class="form-group">
              <label class="form-label">负载均衡 <span class="required">*</span></label>
              <select v-model="form.load_balance" class="form-input">
                <option value="weighted_roundrobin">加权轮询</option>
                <option value="chash">一致性哈希</option>
                <option value="ewma">{{ loadBalanceOptionLabel('ewma') }}</option>
                <option value="least_conn">最少连接</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">描述</label>
              <input v-model="form.description" type="text" class="form-input" placeholder="描述信息" />
            </div>
          </div>

          <template v-if="form.load_balance === 'chash'">
            <div class="form-row">
              <div class="form-group">
                <label class="form-label">哈希位置 <span class="required">*</span></label>
                <select v-model="form.hash_on" class="form-input">
                  <option value="header">HTTP请求头</option>
                  <option value="cookie">Cookie</option>
                  <option value="vars">内置变量</option>
                  <option value="vars_combinations">自定义变量组合</option>
                </select>
              </div>
              <div class="form-group">
                <label class="form-label">Key <span class="required">*</span></label>
                <input v-model="form.key" type="text" class="form-input" placeholder="请输入哈希 Key" />
                <div class="form-hint">按哈希位置填写：header 填请求头名（如 X-User-Id），cookie 填 Cookie 名</div>
              </div>
            </div>
          </template>

          <!-- 节点列表 -->
          <div class="form-group">
            <label class="form-label">节点列表</label>
            <div class="inline-table-wrap">
              <table class="inline-table">
                <thead>
                  <tr>
                    <th>主机/域名</th>
                    <th>端口</th>
                    <th>权重</th>
                    <th style="width: 60px">操作</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(t, i) in form.targets" :key="t.key">
                    <td>
                      <input
                        v-model="t.host"
                        type="text"
                        class="form-input"
                        placeholder="主机地址（IP 或域名）"
                        style="height: 30px; font-size: 12px"
                      />
                      <div v-if="targetValidation[i]?.host" class="form-error">{{ targetValidation[i].host }}</div>
                    </td>
                    <td>
                      <input
                        v-model.number="t.port"
                        type="number"
                        class="form-input"
                        min="1"
                        max="65535"
                        placeholder="端口"
                        style="height: 30px; font-size: 12px"
                      />
                      <div v-if="targetValidation[i]?.port" class="form-error">{{ targetValidation[i].port }}</div>
                    </td>
                    <td>
                      <input
                        v-model.number="t.weight"
                        type="number"
                        class="form-input"
                        min="1"
                        max="100"
                        placeholder="权重"
                        style="height: 30px; font-size: 12px"
                      />
                      <div v-if="targetValidation[i]?.weight" class="form-error">{{ targetValidation[i].weight }}</div>
                    </td>
                    <td>
                      <button class="btn btn-sm btn-danger" @click="removeTarget(i)">删除</button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <div v-if="formErrors.targets" class="form-error" style="margin-top: 8px">{{ formErrors.targets }}</div>
            <button
              class="btn btn-ghost btn-sm"
              style="width: 100%; margin-top: 8px; border: 1px dashed var(--border)"
              @click="addTarget"
            >
              + 添加节点
            </button>
          </div>
        </div>

        <!-- ── 高级配置 ── -->
        <div v-show="activeTab === 'advanced'" class="advanced-sections">
          <!-- 健康检查 -->
          <div class="advanced-section">
            <label class="checkbox-label section-toggle">
              <input type="checkbox" v-model="toggleChecks" />
              <span>健康检查</span>
            </label>
            <HealthCheckForm
              v-model:checks="form.checks"
              v-model:enabled="toggleChecks"
              v-model:modelMode="checksMode"
            />
            <div v-if="formErrors.checks" class="form-error" style="margin-top: 6px">{{ formErrors.checks }}</div>
          </div>

          <!-- 超时配置 -->
          <div class="advanced-section">
            <label class="checkbox-label section-toggle">
              <input type="checkbox" v-model="toggleTimeout" />
              <span>超时配置（秒）</span>
            </label>
            <div class="form-row-sm">
              <div class="form-sub-group">
                <div class="form-sub-label">连接</div>
                <input
                  :value="form.timeout.connect ?? ''"
                  @input="
                    (e) => {
                      const v = (e.target as HTMLInputElement).value
                      form.timeout.connect = v === '' ? undefined : parseFloat(v)
                    }
                  "
                  type="number"
                  class="form-input"
                  min="0"
                  placeholder="如 6"
                  style="height: 30px"
                  :disabled="!toggleTimeout"
                />
              </div>
              <div class="form-sub-group">
                <div class="form-sub-label">发送</div>
                <input
                  :value="form.timeout.send ?? ''"
                  @input="
                    (e) => {
                      const v = (e.target as HTMLInputElement).value
                      form.timeout.send = v === '' ? undefined : parseFloat(v)
                    }
                  "
                  type="number"
                  class="form-input"
                  min="0"
                  placeholder="如 6"
                  style="height: 30px"
                  :disabled="!toggleTimeout"
                />
              </div>
              <div class="form-sub-group">
                <div class="form-sub-label">读取</div>
                <input
                  :value="form.timeout.read ?? ''"
                  @input="
                    (e) => {
                      const v = (e.target as HTMLInputElement).value
                      form.timeout.read = v === '' ? undefined : parseFloat(v)
                    }
                  "
                  type="number"
                  class="form-input"
                  min="0"
                  placeholder="如 6"
                  style="height: 30px"
                  :disabled="!toggleTimeout"
                />
              </div>
            </div>
            <div class="form-hint">建立连接 / 发送请求 / 等待响应的最长等待时间</div>
            <div v-if="formErrors.timeout" class="form-error" style="margin-top: 6px">{{ formErrors.timeout }}</div>
          </div>

          <!-- 连接池 -->
          <div class="advanced-section">
            <label class="checkbox-label section-toggle">
              <input type="checkbox" v-model="togglePool" />
              <span>连接池</span>
            </label>
            <div class="form-row-sm">
              <div class="form-sub-group">
                <div class="form-sub-label">大小</div>
                <input
                  :value="form.keepalive_pool.size ?? ''"
                  @input="
                    (e) => {
                      const v = (e.target as HTMLInputElement).value
                      form.keepalive_pool.size = v === '' ? undefined : parseFloat(v)
                    }
                  "
                  type="number"
                  class="form-input"
                  min="1"
                  placeholder="大小"
                  style="height: 30px"
                  :disabled="!togglePool"
                />
              </div>
              <div class="form-sub-group">
                <div class="form-sub-label">空闲超时（秒）</div>
                <input
                  :value="form.keepalive_pool.idle_timeout ?? ''"
                  @input="
                    (e) => {
                      const v = (e.target as HTMLInputElement).value
                      form.keepalive_pool.idle_timeout = v === '' ? undefined : parseFloat(v)
                    }
                  "
                  type="number"
                  class="form-input"
                  min="0"
                  placeholder="空闲超时"
                  style="height: 30px"
                  :disabled="!togglePool"
                />
              </div>
              <div class="form-sub-group">
                <div class="form-sub-label">最大请求数</div>
                <input
                  :value="form.keepalive_pool.requests ?? ''"
                  @input="
                    (e) => {
                      const v = (e.target as HTMLInputElement).value
                      form.keepalive_pool.requests = v === '' ? undefined : parseFloat(v)
                    }
                  "
                  type="number"
                  class="form-input"
                  min="1"
                  placeholder="最大请求"
                  style="height: 30px"
                  :disabled="!togglePool"
                />
              </div>
            </div>
            <div v-if="formErrors.keepalive_pool" class="form-error" style="margin-top: 6px">
              {{ formErrors.keepalive_pool }}
            </div>
          </div>

          <!-- 重试次数 -->
          <div class="advanced-section">
            <label class="checkbox-label section-toggle">
              <input type="checkbox" v-model="toggleRetries" />
              <span>重试次数</span>
            </label>
            <div :style="{ opacity: toggleRetries ? 1 : 0.45 }">
              <div class="radio-group">
                <label class="radio-label">
                  <input type="radio" value="auto" v-model="retriesRadio" :disabled="!toggleRetries" />
                  <span>自动（使用可用节点数）</span>
                </label>
                <label class="radio-label">
                  <input type="radio" value="custom" v-model="retriesRadio" :disabled="!toggleRetries" />
                  <span>指定重试次数</span>
                </label>
                <template v-if="retriesRadio === 'custom'">
                  <input
                    :value="form.retriesInput ?? ''"
                    @input="
                      (e) => {
                        const v = (e.target as HTMLInputElement).value
                        form.retriesInput = v === '' ? undefined : parseFloat(v)
                      }
                    "
                    type="number"
                    class="form-input"
                    min="0"
                    placeholder="次数"
                    style="height: 30px; width: 120px; margin-left: 24px"
                    :disabled="!toggleRetries"
                  />
                </template>
                <label class="radio-label">
                  <input type="radio" value="disabled" v-model="retriesRadio" :disabled="!toggleRetries" />
                  <span>禁用重试</span>
                </label>
              </div>
              <div v-if="formErrors.retries" class="form-error" style="margin-top: 4px">{{ formErrors.retries }}</div>
              <div class="form-hint">自动 = 使用后端可用节点数作为重试次数</div>
            </div>
          </div>

          <!-- 重试超时 -->
          <div class="advanced-section">
            <label class="checkbox-label section-toggle">
              <input type="checkbox" v-model="toggleRetryTimeout" />
              <span>重试超时（秒）</span>
            </label>
            <input
              :value="form.retry_timeout ?? ''"
              @input="
                (e) => {
                  const v = (e.target as HTMLInputElement).value
                  form.retry_timeout = v === '' ? undefined : parseFloat(v)
                }
              "
              type="number"
              class="form-input"
              min="0"
              placeholder="秒"
              style="max-width: 200px"
              :disabled="!toggleRetryTimeout"
            />
            <div v-if="formErrors.retry_timeout" class="form-error" style="margin-top: 4px">
              {{ formErrors.retry_timeout }}
            </div>
            <div class="form-hint">0 = 不限制重试时间</div>
          </div>

          <!-- Host 策略 -->
          <div class="advanced-section">
            <label class="checkbox-label section-toggle">
              <input type="checkbox" v-model="toggleHost" />
              <span>Host 策略</span>
            </label>
            <div class="form-row-sm">
              <div class="form-sub-group" style="max-width: 260px">
                <div class="form-sub-label">Host 策略</div>
                <select v-model="form.pass_host" class="form-input" :disabled="!toggleHost">
                  <option value="pass">pass（透传客户端 Host）</option>
                  <option value="node">node（使用节点 Host）</option>
                  <option value="rewrite">rewrite（自定义 Host）</option>
                </select>
              </div>
              <div v-if="form.pass_host === 'rewrite'" class="form-sub-group">
                <div class="form-sub-label">上游 Host</div>
                <input
                  v-model="form.upstream_host"
                  type="text"
                  class="form-input"
                  placeholder="指定上游请求的Host"
                  :disabled="!toggleHost"
                />
              </div>
            </div>
            <div v-if="formErrors.pass_host" class="form-error" style="margin-top: 6px">{{ formErrors.pass_host }}</div>
          </div>

          <!-- 通信协议 -->
          <div class="advanced-section">
            <label class="checkbox-label section-toggle">
              <input type="checkbox" v-model="toggleScheme" />
              <span>通信协议</span>
            </label>
            <select v-model="form.scheme" class="form-input" style="max-width: 200px" :disabled="!toggleScheme">
              <option value="http">http</option>
              <option value="https">https</option>
              <option value="tcp">tcp</option>
              <option value="udp">udp</option>
            </select>
          </div>
        </div>
      </div>

      <div class="modal-footer">
        <button class="btn btn-secondary" @click="requestClose">取消</button>
        <button class="btn btn-primary" :disabled="submitting" @click="handleSubmit">
          {{ submitting ? '提交中...' : '保存' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { loadBalanceOptionLabel } from '@/utils/loadBalanceLabel'
import { ref, reactive, watch, computed, nextTick } from 'vue'
import ClusterSelect from '@/components/ClusterSelect.vue'
import { message } from 'ant-design-vue'
import api from '@/api'
import HealthCheckForm from '@/components/HealthCheckForm.vue'
import { showOverlayModal } from '@/composables/useOverlayModal'
import { useModalA11y } from '@/composables/useModalA11y'

const props = defineProps<{
  visible: boolean
  editingUpstream: any | null
  copyingUpstream?: boolean
  clusters: { id: number; name: string; display_name?: string }[]
  /** 新增态预选集群（面板场景：当前集群）；不传保持旧行为（不预选） */
  defaultClusterId?: number | null
  /** 锁定集群选择（面板场景：集群由上下文决定，不可改；编辑态本来已禁用） */
  lockCluster?: boolean
}>()

const emit = defineEmits<{
  close: []
  saved: []
  /** 保存成功后引导「立即发布」→ 通知调用方打开该上游的发布确认弹窗（共享发布链路） */
  'publish-requested': [payload: { clusterId: number | string; upstreamId: number | null; name: string }]
}>()

const IP_PATTERN = /^(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)$/
const DOMAIN_LABEL_RE = /^[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?$/

function buildTarget(host: string, port: number): string {
  if (host.includes(':') && !host.startsWith('[')) return `[${host}]:${port}`
  return `${host}:${port}`
}

function parseTarget(target: string): { host: string; port: number } {
  if (target.startsWith('[')) {
    // IPv6: [::1]:80
    const close = target.indexOf(']')
    const host = target.slice(0, close + 1)
    const port = target[close + 1] === ':' ? parseInt(target.slice(close + 2)) || 80 : 80
    return { host, port }
  }
  const colon = target.lastIndexOf(':')
  if (colon === -1) return { host: target, port: 80 }
  return { host: target.slice(0, colon), port: parseInt(target.slice(colon + 1)) || 80 }
}

function validateHost(host: string): { valid: boolean; error: string } {
  if (!host) return { valid: false, error: '主机地址不能为空' }

  // IPv4
  if (IP_PATTERN.test(host)) return { valid: true, error: '' }
  // Failed IPv4 — looks like 4 numeric octets but values out of range
  if (/^(\d+)\.(\d+)\.(\d+)\.(\d+)$/.test(host)) {
    return { valid: false, error: 'IPv4 地址不合法：每段取值范围 0-255' }
  }

  // IPv6 (with or without brackets)
  const ipv6 = host.startsWith('[') ? host.slice(1, -1) : host
  if (ipv6.includes(':') && /^[0-9a-fA-F:.]+$/.test(ipv6)) {
    return { valid: true, error: '' }
  }

  // Domain — must contain at least one dot
  if (!host.includes('.')) {
    return { valid: false, error: '请输入主机地址（IP 或域名）' }
  }
  if (host.length > 253) {
    return { valid: false, error: '域名长度不能超过 253 个字符' }
  }
  const labels = host.split('.')
  for (const label of labels) {
    if (!label) return { valid: false, error: '域名包含空段' }
    if (!DOMAIN_LABEL_RE.test(label)) {
      return { valid: false, error: `"${label}" 包含非法字符或以中划线开头/结尾` }
    }
  }
  return { valid: true, error: '' }
}

const checksMode = ref<'active' | 'passive' | 'both'>('active')
const activeTab = ref('basic')
const submitting = ref(false)
const formErrors = reactive<Record<string, string>>({})
const targetValidation = ref<Record<string, { host?: string; port?: string; weight?: string }>>({})
let targetKey = 0

// ── 4.4 误关保护：dirty 检测（任何字段变更置位；保存成功/表单重置清除） ──
const isDirty = ref(false)
/** populateForm 批量回填期间挂起 dirty 监听，避免打开即误判为已修改 */
let suppressDirtyWatch = false

// ── Individual toggle states ──
const toggleChecks = ref(false)
const toggleTimeout = ref(false)
const togglePool = ref(false)
const toggleRetries = ref(false)
const toggleRetryTimeout = ref(false)
const toggleHost = ref(false)
const toggleScheme = ref(false)

// ── Retries radio ──
const retriesRadio = ref<'auto' | 'custom' | 'disabled'>('auto')

// computed submit value for retries
const retriesSubmitValue = computed<number | null>(() => {
  switch (retriesRadio.value) {
    case 'auto':
      return null
    case 'custom':
      return form.retriesInput ?? null
    case 'disabled':
      return 0
    default:
      return null
  }
})

const defaultTimeout = { connect: 6, send: 6, read: 6 }

// 头部元信息 chips（modal-universal-redesign J 语言）：作用对象=所选集群，选集群后显示
const headerChips = computed(() => {
  const c = props.clusters.find((x) => String(x.id) === String(form.cluster_id))
  return c ? [{ label: `集群 · ${c.display_name || c.name}` }] : []
})

const form = reactive({
  name: '',
  cluster_id: '' as number | string,
  load_balance: 'weighted_roundrobin',
  hash_on: 'vars',
  key: '',
  description: '',
  targets: [] as { key: number; host: string; port: number; weight: number }[],
  retriesInput: undefined as number | undefined,
  retry_timeout: undefined as number | undefined,
  timeout: { ...defaultTimeout } as { connect: number | undefined; send: number | undefined; read: number | undefined },
  pass_host: 'pass',
  upstream_host: '',
  scheme: 'http',
  keepalive_pool: {
    size: undefined as number | undefined,
    idle_timeout: undefined as number | undefined,
    requests: undefined as number | undefined,
  },
  checks: null as Record<string, unknown> | null,
})

// Watch load_balance change - reset hash fields when not chash
watch(
  () => form.load_balance,
  (val) => {
    if (val !== 'chash') {
      form.hash_on = 'vars'
      form.key = ''
    }
  },
)

// ── 4.4 dirty 监听：表单字段（深） + 开关/单选状态 ──
watch(
  form,
  () => {
    if (!suppressDirtyWatch) isDirty.value = true
  },
  { deep: true },
)
watch(
  () => [
    toggleChecks.value,
    toggleTimeout.value,
    togglePool.value,
    toggleRetries.value,
    toggleRetryTimeout.value,
    toggleHost.value,
    toggleScheme.value,
    retriesRadio.value,
    checksMode.value,
  ],
  () => {
    if (!suppressDirtyWatch) isDirty.value = true
  },
)

// Populate form when visible changes
watch(
  () => props.visible,
  (v) => {
    if (!v) return
    populateForm()
  },
  { immediate: true },
)

function populateForm() {
  // 批量回填期间挂起 dirty 监听；监听 flush 发生在 nextTick 前，故在 nextTick 里解除并清脏
  suppressDirtyWatch = true
  formErrors.name = ''
  formErrors.cluster_id = ''
  formErrors.targets = ''
  targetValidation.value = {}
  activeTab.value = 'basic'

  // Reset all toggles to OFF
  checksMode.value = 'active'
  toggleChecks.value = false
  toggleTimeout.value = false
  togglePool.value = false
  toggleRetries.value = false
  toggleRetryTimeout.value = false
  toggleHost.value = false
  toggleScheme.value = false
  retriesRadio.value = 'auto'

  if (props.editingUpstream) {
    const u = props.editingUpstream
    form.cluster_id = u.cluster_id
    form.name = props.copyingUpstream ? `复制_${u.name}` : u.name
    form.load_balance = u.load_balance || 'weighted_roundrobin'
    form.hash_on = u.hash_on || 'vars'
    form.key = u.key || ''
    form.description = u.description || ''

    // Individual toggle from DB values
    toggleChecks.value = u.checks !== null && u.checks !== undefined && u.checks !== '{}'
    if (u.checks) {
      const c = typeof u.checks === 'string' ? JSON.parse(u.checks) : u.checks
      form.checks = c
      const ch = c as { active?: unknown; passive?: unknown }
      if (ch.active && ch.passive) checksMode.value = 'both'
      else if (ch.active) checksMode.value = 'active'
      else if (ch.passive) checksMode.value = 'passive'
      else checksMode.value = 'active'
    } else {
      form.checks = null
      checksMode.value = 'active'
    }

    toggleTimeout.value = u.timeout !== null && u.timeout !== undefined
    const t = u.timeout ? (typeof u.timeout === 'string' ? JSON.parse(u.timeout) : u.timeout) : null
    form.timeout = t || { connect: 6, send: 6, read: 6 }

    toggleRetries.value = u.retries !== null && u.retries !== undefined
    if (u.retries !== null && u.retries !== undefined) {
      if (u.retries === 0) {
        retriesRadio.value = 'disabled'
        form.retriesInput = undefined
      } else {
        retriesRadio.value = 'custom'
        form.retriesInput = u.retries
      }
    } else {
      retriesRadio.value = 'auto'
      form.retriesInput = undefined
    }

    toggleRetryTimeout.value = u.retry_timeout !== null && u.retry_timeout !== undefined
    form.retry_timeout = u.retry_timeout ?? 0

    toggleHost.value = u.pass_host !== null && u.pass_host !== undefined
    form.pass_host = u.pass_host || 'pass'
    form.upstream_host = u.upstream_host || ''

    toggleScheme.value = u.scheme !== null && u.scheme !== undefined
    form.scheme = u.scheme || 'http'

    togglePool.value = u.keepalive_pool !== null && u.keepalive_pool !== undefined && u.keepalive_pool !== '{}'
    if (u.keepalive_pool && u.keepalive_pool !== '{}') {
      const k = typeof u.keepalive_pool === 'string' ? JSON.parse(u.keepalive_pool) : u.keepalive_pool
      form.keepalive_pool = { size: k.size ?? 10, idle_timeout: k.idle_timeout ?? 60, requests: k.requests ?? 100 }
    } else {
      form.keepalive_pool = { size: 10, idle_timeout: 60, requests: 100 }
    }

    form.targets = (u.targets || []).map((t: any) => {
      const parsed = parseTarget(t.target)
      return { key: ++targetKey, host: parsed.host, port: parsed.port, weight: t.weight }
    })
  } else {
    form.cluster_id = props.defaultClusterId ?? ''
    form.name = ''
    form.load_balance = 'weighted_roundrobin'
    form.hash_on = 'vars'
    form.key = ''
    form.description = ''
    form.targets = [{ key: ++targetKey, host: '', port: 80, weight: 100 }]
    form.retriesInput = undefined
    checksMode.value = 'active'
    form.retry_timeout = 0
    form.timeout = { ...defaultTimeout }
    form.pass_host = 'pass'
    form.upstream_host = ''
    form.scheme = 'http'
    form.keepalive_pool = { size: 10, idle_timeout: 60, requests: 100 }
    form.checks = null
  }

  nextTick(() => {
    suppressDirtyWatch = false
    isDirty.value = false
  })
}

function addTarget() {
  form.targets.push({ key: ++targetKey, host: '', port: 80, weight: 100 })
}

function removeTarget(index: number) {
  form.targets.splice(index, 1)
}

function validateForm(): boolean {
  // 4.3 校验失败自动切 Tab：首个出错字段所在 Tab（含提前返回路径，切换在 failAt 内完成）
  let firstErrorTab: 'basic' | 'advanced' | null = null
  const failAt = (tab: 'basic' | 'advanced'): false => {
    if (!firstErrorTab) {
      firstErrorTab = tab
      activeTab.value = tab
    }
    return false
  }

  formErrors.name = ''
  formErrors.cluster_id = ''
  targetValidation.value = {}

  if (!form.name.trim()) {
    formErrors.name = '请输入上游名称'
    return failAt('basic')
  }
  if (!form.cluster_id) {
    formErrors.cluster_id = '请选择所属集群'
    return failAt('basic')
  }

  let valid = true
  formErrors.targets = ''
  if (form.targets.length === 0) {
    formErrors.targets = '请至少添加一个节点'
    failAt('basic')
    valid = false
  }
  const seen = new Set<string>()
  form.targets.forEach((t, i) => {
    const errors: Record<string, string> = {}
    if (!t.host) {
      errors.host = '主机地址不能为空'
      failAt('basic')
      valid = false
    } else {
      const hostResult = validateHost(t.host)
      if (!hostResult.valid) {
        errors.host = hostResult.error
        failAt('basic')
        valid = false
      }
    }
    if (!t.port || t.port < 1 || t.port > 65535) {
      errors.port = '端口不合法'
      failAt('basic')
      valid = false
    }
    if (!t.weight || t.weight < 1 || t.weight > 100) {
      errors.weight = '权重需为 1-100 的整数'
      failAt('basic')
      valid = false
    }
    if (t.host && t.port) {
      const key = `${t.host}:${t.port}`
      if (seen.has(key)) {
        errors.host = `主机和端口与第 ${[...seen].indexOf(key) + 1} 行重复`
        failAt('basic')
        valid = false
      }
      seen.add(key)
    }
    targetValidation.value[`${i}`] = errors
  })

  // Validate advanced fields when toggled ON
  formErrors.checks = ''
  formErrors.timeout = ''
  formErrors.keepalive_pool = ''
  formErrors.retries = ''
  formErrors.retry_timeout = ''
  formErrors.pass_host = ''
  if (toggleChecks.value && !form.checks) {
    formErrors.checks = '健康检查配置不完整'
    failAt('advanced')
    valid = false
  }
  if (toggleTimeout.value) {
    const t = form.timeout
    if (
      t.connect === undefined ||
      t.connect === null ||
      isNaN(t.connect) ||
      t.send === undefined ||
      t.send === null ||
      isNaN(t.send) ||
      t.read === undefined ||
      t.read === null ||
      isNaN(t.read)
    ) {
      formErrors.timeout = '请填写完整的超时配置（连接、发送、读取）'
      failAt('advanced')
      valid = false
    }
  }
  if (togglePool.value) {
    const k = form.keepalive_pool
    if (k.size === undefined || k.idle_timeout === undefined || k.requests === undefined) {
      formErrors.keepalive_pool = '请填写完整的连接池配置（大小、空闲超时、最大请求数）'
      failAt('advanced')
      valid = false
    }
  }
  if (toggleRetryTimeout.value) {
    if (form.retry_timeout === undefined || form.retry_timeout === null || isNaN(form.retry_timeout)) {
      formErrors.retry_timeout = '请填写重试超时（0 = 不限制）'
      failAt('advanced')
      valid = false
    }
  }
  if (toggleRetries.value && retriesRadio.value === 'custom') {
    if (form.retriesInput === undefined || form.retriesInput < 1) {
      formErrors.retries = '请输入大于 0 的重试次数'
      failAt('advanced')
      valid = false
    }
  }
  if (toggleHost.value && form.pass_host === 'rewrite' && !form.upstream_host) {
    formErrors.pass_host = '请填写上游 Host'
    failAt('advanced')
    valid = false
  }

  return valid
}

// ── 4.4 误关保护：× / 取消经 dirty 确认；无修改直接关闭 ──
/** 弹窗可访问性（modal-a11y-shell）：Esc 只关最上层 + 焦点进/出 */
const dialogEl = ref<HTMLElement | null>(null)
useModalA11y(() => props.visible, requestClose, dialogEl)

function requestClose() {
  if (!isDirty.value) {
    emit('close')
    return
  }
  showOverlayModal({
    title: '未保存的更改',
    content: '更改尚未保存，确定放弃？',
    okText: '放弃更改',
    cancelText: '继续编辑',
    okDanger: true,
    onOk: () => {
      isDirty.value = false
      emit('close')
    },
  })
}

async function handleSubmit() {
  if (!validateForm()) return

  submitting.value = true
  try {
    const submitData: Record<string, unknown> = {
      name: form.name,
      load_balance: form.load_balance,
      description: form.description,
      targets: form.targets.map((t) => ({ target: buildTarget(t.host, t.port), weight: t.weight })),
    }
    if (form.load_balance === 'chash') {
      submitData.hash_on = form.hash_on
      submitData.key = form.key
    }

    // Each advanced field controlled by its toggle
    submitData.checks = toggleChecks.value ? form.checks : null
    submitData.timeout = toggleTimeout.value ? form.timeout : null

    if (togglePool.value) {
      const k = form.keepalive_pool
      if (k.size !== undefined || k.idle_timeout !== undefined || k.requests !== undefined) {
        const kp: Record<string, number> = {}
        if (k.size !== undefined) kp.size = k.size
        if (k.idle_timeout !== undefined) kp.idle_timeout = k.idle_timeout
        if (k.requests !== undefined) kp.requests = k.requests
        submitData.keepalive_pool = kp
      }
    } else {
      submitData.keepalive_pool = null
    }

    submitData.retries = toggleRetries.value ? retriesSubmitValue.value : null
    submitData.retry_timeout = toggleRetryTimeout.value ? form.retry_timeout : null

    submitData.pass_host = toggleHost.value ? form.pass_host : null
    submitData.upstream_host = toggleHost.value && form.pass_host === 'rewrite' ? form.upstream_host || null : null
    submitData.scheme = toggleScheme.value ? form.scheme : null

    const clusterId = form.cluster_id
    const savedName = form.name
    let savedId: number | null = null
    if (props.editingUpstream && !props.copyingUpstream) {
      savedId = props.editingUpstream.id ?? null
      await api.put(`/clusters/${clusterId}/upstreams/${props.editingUpstream.id}`, submitData)
    } else {
      const res = await api.post(`/clusters/${clusterId}/upstreams`, submitData)
      savedId = res?.data?.id ?? null
    }
    // save-guide-single-feedback：单通道——不再弹成功 toast（恒在引导弹窗遮罩之下且自动消失），
    // 成功与「尚未发布」语义由下方引导弹窗承担
    isDirty.value = false
    emit('saved')
    emit('close')
    // 3.2 保存后发布引导：先关表单再弹引导（useOverlayModal 挂 body、z-index 2000，不叠遮罩）；
    // 「立即发布」经 emit 交回调方打开 PublishConfirmModal，不自动发布。
    // 保存成功不再弹 toast：反馈由本弹窗单一承担（单通道，与 RouteFormModal 同口径）
    showOverlayModal({
      title: '保存成功',
      content: '配置尚未发布，发布后才会推送到 Edge 节点生效。',
      okText: '立即发布',
      cancelText: '稍后',
      onOk: () => {
        emit('publish-requested', { clusterId: clusterId, upstreamId: savedId, name: savedName })
      },
    })
  } catch (error: any) {
    const detail = error?.response?.data?.detail
    message.error(typeof detail === 'string' ? detail : '操作失败')
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.form-row {
  display: flex;
  gap: 16px;
  margin-bottom: 0;
}
.form-row-sm {
  display: flex;
  gap: 8px;
}
.form-group {
  flex: 1;
  margin-bottom: 16px;
}
.form-sub-group {
  flex: 1;
}

/* ── Advanced sections ── */
.advanced-sections {
  display: flex;
  flex-direction: column;
  gap: 20px;
}
.advanced-section {
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 12px 14px;
  background: var(--surface);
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

.form-sub-label {
  font-size: 11px;
  color: var(--muted);
  margin-bottom: 4px;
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

.section-toggle {
  margin-bottom: 10px;
  font-weight: 600;
}

/* Radio group */
.radio-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 4px 0;
}
.radio-label {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  cursor: pointer;
}
.radio-label input[type='radio'] {
  accent-color: var(--accent);
}

/* ── Inline Table for Targets ── */
.inline-table-wrap {
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  overflow: hidden;
}
.inline-table {
  width: 100%;
  border-collapse: collapse;
}
.inline-table thead th {
  background: oklch(97% 0.005 250);
  padding: 8px 12px;
  text-align: left;
  font-size: 11px;
  font-weight: 600;
  color: var(--muted);
  border-bottom: 1px solid var(--border);
}
.inline-table tbody td {
  padding: 6px 8px;
  border-bottom: 1px solid var(--border);
  vertical-align: top;
}
.inline-table tbody tr:last-child td {
  border-bottom: none;
}
</style>
