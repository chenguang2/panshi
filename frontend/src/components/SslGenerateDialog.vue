<template>
  <div class="modal-overlay" :style="{ display: visible ? 'flex' : 'none' }">
    <div ref="dialogEl" tabindex="-1" role="dialog" aria-modal="true" class="modal modal-wide">
      <div class="modal-header">
        <div class="ht">
          <h2>生成证书</h2>
          <p class="modal-desc">为集群生成服务器证书（自签或 CA 签发），发布后绑定 Edge 域名</p>
        </div>
        <div v-if="headerChips.length" class="modal-meta">
          <span v-for="c in headerChips" :key="c.label" class="chip">{{ c.label }}</span>
        </div>
        <button class="modal-close" @click="handleClose">&times;</button>
      </div>

      <div class="modal-body">
        <!-- 算法 + 集群（modal-scroll-redesign ③：悬挂行收敛为两栏配对） -->
        <div class="form-row">
          <div class="form-group">
            <label class="form-label">证书算法 <span class="required">*</span></label>
            <a-select
              v-model:value="form.algorithm"
              style="width: 100%"
              :disabled="generating"
              @change="onAlgorithmChange"
            >
              <a-select-option value="rsa">
                <div style="font-weight: 600; font-size: 13px">RSA 2048</div>
                <div style="font-size: 11px; color: var(--muted); line-height: 1.4">Chrome/Firefox/Safari 兼容</div>
              </a-select-option>
              <a-select-option value="ecc">
                <div style="font-weight: 600; font-size: 13px">ECC P-256</div>
                <div style="font-size: 11px; color: var(--muted); line-height: 1.4">
                  Chrome/Firefox/Safari 兼容，密钥更小
                </div>
              </a-select-option>
              <a-select-option value="sm2">
                <div style="font-weight: 600; font-size: 13px">SM2 国密</div>
                <div style="font-size: 11px; color: var(--muted); line-height: 1.4">国密浏览器（360/密信/红莲花）</div>
              </a-select-option>
            </a-select>
          </div>
          <div class="form-group">
            <label class="form-label">所属集群 <span class="required">*</span></label>
            <ClusterSelect
              v-model="form.cluster_id"
              :clusters="clusters"
              :disabled="generating"
              :class="{ 'has-error': errors.cluster_id }"
              @change="onClusterChange"
            />
            <div v-if="errors.cluster_id" class="form-error">{{ errors.cluster_id }}</div>
          </div>
        </div>

        <!-- CA + 有效期（modal-scroll-redesign ③：CA 不再独占整行） -->
        <div class="form-row">
          <div class="form-group">
            <label class="form-label">签发 CA（根证书）<span class="required">*</span></label>
            <a-select
              v-model:value="form.ca_cert_id"
              style="width: 100%"
              :disabled="generating || caCertsLoading"
              placeholder="请选择 CA 根证书"
            >
              <a-select-option v-for="ca in filteredCaCerts" :key="ca.id" :value="ca.id"
                >{{ ca.name }} ({{ ca.algorithm || 'sm2' }})</a-select-option
              >
            </a-select>
            <div v-if="caCertsLoading" class="form-hint">正在加载 CA 根证书…</div>
            <div v-else-if="caCertsError" class="form-hint">
              CA 根证书列表加载失败，<a style="cursor: pointer; text-decoration: underline" @click="loadCaCerts"
                >重试</a
              >
            </div>
            <div v-else-if="!form.cluster_id" class="form-hint">先选集群，此处列出该集群可用 CA</div>
            <div v-else-if="filteredCaCerts.length === 0 && caCerts.length > 0" class="form-hint">
              该集群没有 {{ algorithmLabel }} 类型的 CA，<a
                style="cursor: pointer; text-decoration: underline"
                @click="$emit('openCaCreate')"
                >创建 {{ algorithmLabel }} CA</a
              >
            </div>
            <div v-else-if="caCerts.length === 0" class="form-hint" style="color: var(--danger)">
              该集群没有 CA 根证书，请先在「CA 根证书」页签创建
            </div>
          </div>
          <div class="form-group">
            <label class="form-label">有效期</label>
            <input
              v-model.number="form.validity_days"
              type="number"
              class="form-input"
              min="1"
              max="36500"
              :disabled="generating"
            />
            <div class="form-hint">
              天，默认 365<template v-if="validityExpiryPreview"> · 到期日约 {{ validityExpiryPreview }}</template>
            </div>
          </div>
        </div>

        <!-- 证书参数 -->
        <div class="form-row">
          <div class="form-group">
            <label class="form-label">证书名称 <span class="required">*</span></label>
            <input
              v-model="form.name"
              type="text"
              class="form-input"
              :class="{ 'has-error': errors.name }"
              placeholder="输入证书名称"
              :disabled="generating"
            />
            <div v-if="errors.name" class="form-error">{{ errors.name }}</div>
          </div>
          <div class="form-group">
            <label class="form-label">通用名称 CN <span class="required">*</span></label>
            <input
              v-model="form.common_name"
              type="text"
              class="form-input"
              :class="{ 'has-error': errors.common_name }"
              placeholder="example.com"
              :disabled="generating"
            />
            <div v-if="errors.common_name" class="form-error">{{ errors.common_name }}</div>
          </div>
        </div>

        <!-- 组织信息 -->
        <div class="form-row">
          <div class="form-group">
            <label class="form-label">组织 (O)</label>
            <input
              v-model="form.organization"
              type="text"
              class="form-input"
              placeholder="默认 EMBRACE"
              :disabled="generating"
            />
            <div class="form-hint">机构/公司名称，不填使用默认值</div>
          </div>
          <div class="form-group">
            <label class="form-label">组织单位 (OU)</label>
            <input
              v-model="form.organizational_unit"
              type="text"
              class="form-input"
              placeholder="默认 EDGE"
              :disabled="generating"
            />
            <div class="form-hint">部门名称，不填使用默认值</div>
          </div>
        </div>

        <!-- 域名 SAN + IP SAN（modal-scroll-redesign ③：两栏配对） -->
        <div class="form-row">
          <div class="form-group">
            <label class="form-label">域名 SAN <span class="required">*</span></label>
            <div class="sni-tag-input" :class="{ 'has-error': errors.dns_sans }" @click="dnsInputRef?.focus()">
              <span
                v-for="(tag, i) in dnsTags"
                :key="i"
                class="sni-tag"
                :class="{ 'sni-tag-locked': isReservedSni(tag) }"
              >
                <span class="sni-tag-text">{{ tag }}</span>
                <span v-if="isReservedSni(tag)" class="sni-tag-reserved">系统保留</span>
                <span v-else class="sni-tag-remove" @click.stop="removeDnsTag(i)">&times;</span>
              </span>
              <input
                ref="dnsInputRef"
                v-model="dnsInput"
                type="text"
                class="sni-input-inline"
                placeholder="Enter 或逗号添加"
                :disabled="generating"
                @keydown.enter.prevent="addDnsTag"
                @keydown="addDnsTagOnComma"
              />
            </div>
            <div v-if="errors.dns_sans" class="form-error" style="margin-top: 4px">{{ errors.dns_sans }}</div>
            <div v-else class="form-hint">保留域名 {{ RESERVED_SNIS.join(', ') }} 已预置</div>
          </div>
          <div class="form-group">
            <label class="form-label">IP SAN</label>
            <div class="sni-tag-input" :class="{ 'has-error': errors.ip_sans }" @click="ipInputRef?.focus()">
              <span v-for="(tag, i) in ipTags" :key="i" class="sni-tag">
                <span class="sni-tag-text">{{ tag }}</span>
                <span class="sni-tag-remove" @click.stop="removeIpTag(i)">&times;</span>
              </span>
              <input
                ref="ipInputRef"
                v-model="ipInput"
                type="text"
                class="sni-input-inline"
                placeholder="Enter 或逗号添加"
                :disabled="generating"
                @keydown.enter.prevent="addIpTag"
                @keydown="addIpTagOnComma"
              />
            </div>
            <div v-if="errors.ip_sans" class="form-error" style="margin-top: 4px">{{ errors.ip_sans }}</div>
          </div>
        </div>

        <!-- 高级选项：默认折叠，mTLS 与客户端证书不在首屏（ssl-ux-review-fixes 11.1） -->
        <div class="collapse-section">
          <div class="collapse-header" @click="advancedExpanded = !advancedExpanded">
            <span class="collapse-arrow">{{ advancedExpanded ? '▼' : '▶' }}</span>
            <span class="collapse-title">高级选项</span>
            <span class="collapse-desc">mTLS · 客户端证书</span>
            <span class="collapse-badge" v-if="form.algorithm === 'sm2' && (mtlsEnabled || form.client_ca)"
              >已配置</span
            >
          </div>
          <template v-if="advancedExpanded">
            <div class="collapse-body">
              <div v-if="form.algorithm === 'sm2'" class="form-group">
                <label class="checkbox-label">
                  <input type="checkbox" :checked="form.generate_client_certs" disabled />
                  同时生成客户端证书
                  <a-tooltip title="国密 SM2 默认同时生成客户端双证书">
                    <span class="tooltip-icon">ⓘ</span>
                  </a-tooltip>
                </label>
              </div>
              <!-- 双向认证 (mTLS) — SM2 时显示开关；非国密显示灰字说明（ssl-ux-review-fixes 6.7） -->
              <div v-if="form.algorithm === 'sm2'">
                <div class="form-group" style="margin-top: 8px">
                  <label class="checkbox-label">
                    <input type="checkbox" v-model="mtlsEnabled" /> <span>启用双向认证 (mTLS)</span>
                  </label>
                </div>
              </div>
              <div v-else class="form-hint" style="margin-top: 8px">双向认证仅支持国密 SM2 证书</div>
              <template v-if="form.algorithm === 'sm2' && mtlsEnabled">
                <div class="collapse-section">
                  <div class="collapse-header" @click="mtlsExpanded = !mtlsExpanded">
                    <span class="collapse-arrow">{{ mtlsExpanded ? '▼' : '▶' }}</span>
                    <span class="collapse-title">mTLS 配置</span>
                    <span class="collapse-badge" v-if="form.client_ca">已配置</span>
                  </div>
                  <div v-show="mtlsExpanded" class="collapse-body">
                    <div class="form-group">
                      <label class="form-label">客户端 CA 证书 (client_ca)</label>
                      <textarea
                        v-model="form.client_ca"
                        class="form-input"
                        rows="6"
                        placeholder="留空则自动使用当前 CA 的证书（勾选同时生成客户端证书时）&#10;-----BEGIN CERTIFICATE-----&#10;...&#10;-----END CERTIFICATE-----"
                      ></textarea>
                      <div class="form-hint">客户端的 CA 根证书 PEM，勾选"同时生成客户端证书"且留空时自动填充</div>
                    </div>
                    <div class="form-row">
                      <div class="form-group">
                        <label class="form-label">证书链深度 (client_depth)</label>
                        <input
                          v-model.number="form.client_depth"
                          type="number"
                          class="form-input"
                          min="0"
                          max="10"
                          placeholder="默认 1"
                        />
                        <div class="form-hint">默认 1，0 表示不限制</div>
                      </div>
                      <div class="form-group" style="flex: 2">
                        <label class="form-label">跳过 mTLS 的 URI 正则</label>
                        <div class="mtls-uri-list">
                          <div v-for="(tag, i) in mtlsSkipTags" :key="i" class="mtls-uri-item">
                            <code class="mtls-uri-code">{{ tag }}</code>
                            <button class="btn btn-ghost btn-sm" @click="removeMtlsSkipTag(i)">删除</button>
                          </div>
                          <div class="mtls-uri-add-row">
                            <input
                              v-model="mtlsSkipInput"
                              type="text"
                              class="form-input"
                              placeholder="输入正则表达式"
                              @keydown.enter.prevent="addMtlsSkipTag"
                            />
                            <button class="btn btn-primary btn-sm" @click="addMtlsSkipTag">添加</button>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </template>
            </div>
          </template>
        </div>

        <!-- 生成中状态 -->
        <div v-if="generating" class="progress-section">
          <div class="progress-step active">
            <span class="step-icon">◌</span>
            <span class="step-text">正在生成证书...</span>
          </div>
        </div>

        <!-- 命令日志（生成完成后展示） -->
        <div v-if="commandLog.length > 0" class="log-section">
          <div class="log-title">执行记录</div>
          <div
            v-for="(entry, i) in commandLog"
            :key="i"
            class="log-entry"
            :class="{ 'log-error': entry.exit_code !== 0 }"
          >
            <span class="log-icon">{{ entry.exit_code === 0 ? '✓' : '✗' }}</span>
            <div class="log-body">
              <div class="log-step">{{ entry.step }}</div>
              <div class="log-command" @click="toggleLog(i)">
                <code>{{ entry.command.length > 120 ? entry.command.slice(0, 120) + '...' : entry.command }}</code>
                <span class="log-toggle">{{ expandedLogs[i] ? '▲' : '▼' }}</span>
              </div>
              <div v-if="expandedLogs[i]" class="log-detail">
                <pre class="log-pre">{{ entry.command }}</pre>
                <div v-if="entry.stderr" class="log-stderr">
                  错误输出:
                  <pre>{{ entry.stderr }}</pre>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- 生成成功结果 -->
        <div
          v-if="resultData"
          class="result-section"
          style="margin-top: 12px; padding: 12px; background: var(--bg); border-radius: var(--radius)"
        >
          <div style="font-size: 13px; font-weight: 600; margin-bottom: 8px">生成成功</div>
          <div style="font-size: 12px">
            服务端证书：<strong>{{ resultData.server?.name }}</strong>
          </div>
          <div v-if="resultData.client" style="font-size: 12px; margin-top: 4px">
            客户端证书：<strong>{{ resultData.client.name }}</strong>
            <button
              class="btn btn-ghost btn-sm"
              style="margin-left: 8px"
              @click="downloadClientBundle(resultData.client)"
            >
              下载客户端证书包
            </button>
          </div>
        </div>

        <!-- 错误信息 -->
        <div v-if="errorMsg" class="error-detail-box">
          <div class="error-detail-header">操作失败</div>
          <div class="error-detail-body">{{ errorMsg }}</div>
        </div>
      </div>

      <div class="modal-footer">
        <button class="btn btn-ghost" @click="handleClose" :disabled="generating">
          {{ commandLog.length > 0 ? '关闭' : '取消' }}
        </button>
        <button
          v-if="commandLog.length === 0"
          class="btn btn-primary"
          @click="handleGenerate"
          :disabled="generating || !canGenerate"
          :title="canGenerate ? undefined : '请先选择签发 CA 根证书'"
        >
          {{ generating ? '生成中...' : '生成并保存' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch } from 'vue'
import ClusterSelect from '@/components/ClusterSelect.vue'
import { message } from 'ant-design-vue'
import { generateSslCertificate } from '@/api/ssl'
import { buildCertZip, downloadBlob } from '@/utils/download'
import { splitSniTags, isReservedSni, mergeReservedDnsTags, RESERVED_SNIS } from '@/utils/sniTags'
import { isIpAddress } from '@/utils/ip'
import { useModalA11y } from '@/composables/useModalA11y'

const props = defineProps<{
  visible: boolean
  clusters: any[]
  /** ssl-ux-review-fixes 6.6：列表集群筛选非空时预选该集群 */
  initialClusterId?: string | null
}>()

const emit = defineEmits<{
  close: []
  success: [cert: any]
  openCaCreate: []
}>()

const dnsInputRef = ref<HTMLInputElement | null>(null)
const ipInputRef = ref<HTMLInputElement | null>(null)

// 头部元信息 chips（modal-universal-redesign J 语言）：作用对象=所选集群，选集群后显示
const headerChips = computed(() => {
  const c = props.clusters?.find((x) => String(x.id) === String(form.cluster_id))
  return c ? [{ label: `集群 · ${c.display_name || c.name}` }] : []
})
const form = reactive({
  algorithm: 'rsa' as 'sm2' | 'rsa' | 'ecc',
  cluster_id: '' as number | string,
  name: '',
  common_name: '',
  organization: '',
  organizational_unit: '',
  validity_days: 365,
  ca_cert_id: null as number | null,
  generate_client_certs: false,
  client_ca: '',
  client_depth: 1,
})

const dnsInput = ref('')
const ipInput = ref('')
const dnsTags = ref<string[]>([...RESERVED_SNIS])
const ipTags = ref<string[]>([])
const mtlsEnabled = ref(false)
const mtlsSkipTags = ref<string[]>([])
const mtlsSkipInput = ref('')
const mtlsExpanded = ref(false)
// ssl-ux-review-fixes 11.1：高级选项（mTLS/客户端证书）默认折叠
const advancedExpanded = ref(false)
// 有效期 → 到期日即时预览
const validityExpiryPreview = computed(() => {
  const days = Number(form.validity_days)
  if (!Number.isFinite(days) || days <= 0) return ''
  const d = new Date(Date.now() + days * 86400000)
  return `${d.getFullYear()}/${String(d.getMonth() + 1).padStart(2, '0')}/${String(d.getDate()).padStart(2, '0')}`
})
const generating = ref(false)
const errorMsg = ref('')
const commandLog = ref<any[]>([])
const expandedLogs = ref<boolean[]>([])
const resultData = ref<any>(null)

const caCerts = ref<any[]>([])
const caCertsLoading = ref(false)
const caCertsError = ref(false)

const algorithmLabel = computed(() => {
  const map: Record<string, string> = { sm2: 'SM2', rsa: 'RSA', ecc: 'ECC' }
  return map[form.algorithm] || form.algorithm
})

const filteredCaCerts = computed(() => {
  return caCerts.value.filter((ca: any) => {
    return (ca.algorithm || 'sm2') === form.algorithm
  })
})

const errors = reactive({
  cluster_id: '',
  name: '',
  common_name: '',
  dns_sans: '',
  ip_sans: '',
})

const canGenerate = computed(() => {
  return form.name.trim() && form.common_name.trim() && form.cluster_id && form.ca_cert_id !== null
})

function validate(): boolean {
  errors.cluster_id = ''
  errors.name = ''
  errors.common_name = ''
  errors.dns_sans = ''
  let valid = true
  if (!form.cluster_id) {
    errors.cluster_id = '请选择集群'
    valid = false
  }
  if (!form.name.trim()) {
    errors.name = '请输入证书名称'
    valid = false
  }
  if (!form.common_name.trim()) {
    errors.common_name = '请输入通用名称'
    valid = false
  }
  if (dnsTags.value.length === 0 && ipTags.value.length === 0) {
    errors.dns_sans = '请至少添加一个域名 SAN 或 IP SAN'
    valid = false
  }
  return valid
}

function toggleLog(index: number) {
  expandedLogs.value[index] = !expandedLogs.value[index]
}

async function loadCaCerts() {
  if (!form.cluster_id) {
    caCerts.value = []
    caCertsError.value = false
    return
  }
  caCertsLoading.value = true
  caCertsError.value = false
  try {
    const { default: api } = await import('@/api')
    const res = await api.get(`/clusters/${form.cluster_id}/ssl`, { params: { page_size: 500 } })
    const items: any[] = res.data?.items || []
    caCerts.value = items.filter((c: any) => c.is_ca)
    if (caCerts.value.length === 0) {
      form.ca_cert_id = null
    }
  } catch {
    caCerts.value = []
    caCertsError.value = true
  } finally {
    caCertsLoading.value = false
  }
}

function onAlgorithmChange() {
  form.ca_cert_id = null
}

async function onClusterChange() {
  form.ca_cert_id = null
  caCerts.value = []
  await loadCaCerts()
}

watch([mtlsEnabled, () => form.ca_cert_id], ([enabled, caId]) => {
  if (form.algorithm === 'sm2' && enabled && caId && !form.client_ca) {
    const ca = caCerts.value.find((c: any) => c.id === caId)
    if (ca) form.client_ca = ca.cert
  }
})

async function handleGenerate() {
  flushPendingTags()
  if (!validate()) return
  generating.value = true
  errorMsg.value = ''
  commandLog.value = []
  expandedLogs.value = []
  resultData.value = null

  try {
    const result = await generateSslCertificate(Number(form.cluster_id), {
      name: form.name.trim(),
      common_name: form.common_name.trim(),
      dns_sans: mergeReservedDnsTags(dnsTags.value),
      ip_sans: ipTags.value.length > 0 ? ipTags.value : undefined,
      validity_days: form.validity_days,
      algorithm: form.algorithm,
      cert_type: 'server',
      ca_cert_id: form.ca_cert_id || undefined,
      generate_client_certs: form.algorithm === 'sm2' ? form.generate_client_certs : undefined,
      organization: form.organization.trim() || undefined,
      organizational_unit: form.organizational_unit.trim() || undefined,
      client_ca: mtlsEnabled.value && form.algorithm === 'sm2' ? form.client_ca || undefined : undefined,
      client_depth: mtlsEnabled.value && form.algorithm === 'sm2' ? form.client_depth : undefined,
      skip_mtls_uri_regex:
        mtlsEnabled.value && form.algorithm === 'sm2' && mtlsSkipTags.value.length > 0
          ? JSON.stringify(mtlsSkipTags.value)
          : undefined,
    })

    const resp = result?.data || result
    const serverCert = resp.server || resp
    resultData.value = resp
    const logs = serverCert.generate_log || []
    commandLog.value = logs
    expandedLogs.value = logs.map(() => false)
    generating.value = false
    emit('success', serverCert)
  } catch (e: any) {
    const detail = e?.response?.data?.detail || e?.message || '生成失败'
    errorMsg.value = typeof detail === 'string' ? detail : '生成失败'
    generating.value = false
  }
}

/** 弹窗可访问性（modal-a11y-shell）：Esc 只关最上层 + 焦点进/出 */
const dialogEl = ref<HTMLElement | null>(null)
useModalA11y(() => props.visible, handleClose, dialogEl)

function handleClose() {
  if (generating.value) return
  emit('close')
}

function addDnsTag() {
  for (const t of splitSniTags(dnsInput.value)) {
    const v = t.toLowerCase()
    if (!dnsTags.value.some((x) => x.toLowerCase() === v)) dnsTags.value.push(v)
  }
  dnsInput.value = ''
}

function addIpTag() {
  const tokens = splitSniTags(ipInput.value)
  const invalid: string[] = []
  for (const t of tokens) {
    if (!isIpAddress(t)) {
      invalid.push(t)
      continue
    }
    if (!ipTags.value.includes(t)) ipTags.value.push(t)
  }
  if (invalid.length > 0) {
    errors.ip_sans = `无效的 IP 地址: ${invalid.join(', ')}`
  } else if (tokens.length > 0) {
    errors.ip_sans = ''
  }
  ipInput.value = ''
}

function flushPendingTags() {
  if (dnsInput.value.trim()) addDnsTag()
  if (ipInput.value.trim()) addIpTag()
}

function addDnsTagOnComma(e: KeyboardEvent) {
  if (e.key === ',' || e.key === '，') {
    e.preventDefault()
    addDnsTag()
  }
}
function addIpTagOnComma(e: KeyboardEvent) {
  if (e.key === ',' || e.key === '，') {
    e.preventDefault()
    addIpTag()
  }
}

function removeDnsTag(i: number) {
  if (isReservedSni(dnsTags.value[i])) return
  dnsTags.value.splice(i, 1)
}
function removeIpTag(i: number) {
  ipTags.value.splice(i, 1)
}

function addMtlsSkipTag() {
  const v = mtlsSkipInput.value.trim()
  if (v && !mtlsSkipTags.value.includes(v)) mtlsSkipTags.value.push(v)
  mtlsSkipInput.value = ''
}
function removeMtlsSkipTag(i: number) {
  mtlsSkipTags.value.splice(i, 1)
}

async function downloadClientBundle(clientCert: any) {
  try {
    const blob = await buildCertZip(clientCert, ['sign_cert', 'sign_key', 'cert', 'key'])
    downloadBlob(blob, `${clientCert.name}_client_bundle.zip`)
    message.success('客户端证书包已下载')
  } catch {
    message.error('打包下载失败')
  }
}

// Reset form when opened
watch(
  () => props.visible,
  (v) => {
    if (v) {
      form.algorithm = 'rsa'
      // ssl-ux-review-fixes 6.6：预选列表当前集群筛选
      form.cluster_id = props.initialClusterId ? Number(props.initialClusterId) : ''
      form.name = ''
      form.common_name = ''
      form.validity_days = 365
      form.ca_cert_id = null
      form.generate_client_certs = true
      form.client_ca = ''
      form.client_depth = 1
      form.organization = ''
      form.organizational_unit = ''
      dnsTags.value = [...RESERVED_SNIS]
      ipTags.value = []
      mtlsSkipTags.value = []
      mtlsExpanded.value = false
      caCerts.value = []
      caCertsError.value = false
      errorMsg.value = ''
      commandLog.value = []
      expandedLogs.value = []
      resultData.value = null
    }
  },
)
// ssl-cert-management：生成框保持打开时，供页面在「对话框内创建 CA」成功后刷新 CA 下拉
defineExpose({ loadCaCerts })
</script>

<style scoped>
.radio-group {
  display: flex;
  gap: 20px;
  padding: 8px 0;
}
.radio-label {
  cursor: pointer;
  font-size: 14px;
  display: flex;
  align-items: center;
  gap: 6px;
}
.radio-label input {
  margin: 0;
}
.checkbox-label {
  cursor: pointer;
  font-size: 14px;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 0;
}
.checkbox-label input {
  margin: 0;
}
.tooltip-icon {
  cursor: help;
  font-size: 14px;
  color: var(--muted);
  transition: color 0.15s;
}
.tooltip-icon:hover {
  color: var(--accent);
}
.sni-tag-input {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
  padding: 6px 10px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface);
  cursor: text;
  min-height: 40px;
  transition: border-color 0.15s;
}
.sni-tag-input:focus-within {
  border-color: var(--accent);
}
.sni-tag-input.has-error {
  border-color: #ff4d4f;
}
.sni-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 6px 2px 10px;
  border-radius: 12px;
  font-size: 12px;
  font-family: var(--font-mono);
  background: var(--accent-bg);
  border: 1px solid var(--accent-mid);
  color: var(--accent);
  white-space: nowrap;
}
.sni-tag-locked {
  background: var(--surface);
  border-color: var(--border);
  color: var(--muted);
}
.sni-tag-locked::before {
  content: '🔒';
  margin-right: 2px;
  font-size: 11px;
}
.sni-tag-reserved {
  font-size: 11px;
  color: var(--muted);
  background: oklch(0% 0 0 / 6%);
  padding: 0 4px;
  border-radius: 8px;
}
.sni-tag-text {
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.sni-tag-remove {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  font-size: 14px;
  line-height: 1;
  cursor: pointer;
  color: var(--muted);
  transition: all 0.1s;
}
.sni-tag-remove:hover {
  background: var(--danger);
  color: #fff;
}
.sni-input-inline {
  border: none;
  outline: none;
  flex: 1;
  min-width: 120px;
  font-size: 13px;
  background: transparent;
  padding: 2px 0;
  font-family: var(--font-mono);
}
.sni-input-inline::placeholder {
  color: var(--muted);
  font-size: 12px;
  font-family: var(--font-body);
}
.form-hint {
  font-size: 11px;
  color: var(--muted);
  margin-top: 2px;
}
.progress-section {
  margin-top: 16px;
  padding: 12px;
  background: var(--bg);
  border-radius: var(--radius);
}
.progress-step {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 0;
  font-size: 13px;
  color: var(--muted);
}
.progress-step.active {
  color: var(--primary);
}
.step-icon {
  width: 18px;
  text-align: center;
  font-weight: bold;
}

/* ── Collapse Section ── */
.collapse-section {
  margin-top: 12px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  overflow: hidden;
}
.collapse-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  cursor: pointer;
  user-select: none;
  background: var(--surface);
  transition: background 0.15s;
}
.collapse-header:hover {
  background: var(--accent-whisper);
}
.collapse-arrow {
  font-size: 11px;
  color: var(--muted);
  flex-shrink: 0;
}
.collapse-title {
  font-size: 13px;
  font-weight: 600;
  flex: 1;
}
/* 折叠行内容摘要（modal-scroll-redesign ③）：未展开也知道里面有什么 */
.collapse-desc {
  font-size: 11.5px;
  color: var(--muted);
  margin-right: 10px;
}
.collapse-badge {
  font-size: 11px;
  padding: 1px 8px;
  border-radius: 10px;
  background: oklch(65% 0.2 150 / 15%);
  color: oklch(45% 0.18 150);
}
.collapse-body {
  padding: 12px;
  border-top: 1px solid var(--border);
  background: var(--bg);
}

/* ── mTLS URI List ── */
.mtls-uri-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.mtls-uri-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
}
.mtls-uri-code {
  flex: 1;
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--fg);
  word-break: break-all;
}
.mtls-uri-add-row {
  display: flex;
  gap: 8px;
  align-items: center;
}
.mtls-uri-add-row .form-input {
  flex: 1;
}
.log-section {
  margin-top: 16px;
}
.log-title {
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 8px;
  color: var(--text);
}
.log-entry {
  display: flex;
  gap: 8px;
  padding: 6px 8px;
  margin-bottom: 4px;
  border-radius: var(--radius-sm);
  background: var(--surface);
  border: 1px solid var(--border);
}
.log-entry.log-error {
  border-color: var(--danger);
  background: oklch(65% 0.2 20 / 6%);
}
.log-icon {
  width: 18px;
  text-align: center;
  font-weight: bold;
  flex-shrink: 0;
  color: var(--success);
}
.log-error .log-icon {
  color: var(--danger);
}
.log-body {
  flex: 1;
  min-width: 0;
}
.log-step {
  font-size: 13px;
  font-weight: 500;
  margin-bottom: 2px;
}
.log-command {
  font-size: 12px;
  font-family: var(--font-mono);
  color: var(--muted);
  cursor: pointer;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  word-break: break-all;
}
.log-command code {
  flex: 1;
  min-width: 0;
}
.log-toggle {
  flex-shrink: 0;
  font-size: 11px;
  color: var(--muted);
}
.log-detail {
  margin-top: 6px;
}
.log-pre {
  font-size: 11px;
  background: oklch(20% 0 0 / 5%);
  padding: 8px;
  border-radius: 4px;
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 160px;
  overflow-y: auto;
}
.log-stderr {
  margin-top: 4px;
}
.log-stderr pre {
  font-size: 11px;
  color: var(--danger);
  background: oklch(65% 0.2 20 / 8%);
  padding: 8px;
  border-radius: 4px;
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 120px;
  overflow-y: auto;
}

/* ── Error Detail Box ── */
.error-detail-box {
  margin-top: 12px;
  padding: 12px;
  background: #fff2f0;
  border: 1px solid #ffccc7;
  border-radius: var(--radius-md, 6px);
}
.error-detail-header {
  font-size: 13px;
  font-weight: 600;
  color: #ff4d4f;
  margin-bottom: 4px;
}
.error-detail-body {
  font-size: 12px;
  line-height: 1.6;
  color: #333;
  white-space: pre-wrap;
  word-break: break-all;
  font-family: var(--font-mono, monospace);
}
</style>
