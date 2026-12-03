<template>
  <div class="modal-overlay" :style="{ display: visible ? 'flex' : 'none' }">
    <div ref="dialogEl" tabindex="-1" role="dialog" aria-modal="true" class="modal modal-wide" style="max-width: 780px">
      <div class="modal-header">
        <div class="ht">
          <h2>{{ editingCert ? '编辑 SSL 证书' : '添加 SSL 证书' }}</h2>
          <p class="modal-desc">为集群登记/生成服务器证书，发布后绑定 Edge 域名生效</p>
        </div>
        <div v-if="headerChips.length" class="modal-meta">
          <span v-for="c in headerChips" :key="c.label" class="chip">{{ c.label }}</span>
        </div>
        <button class="modal-close" @click="handleClose">&times;</button>
      </div>

      <div class="modal-body">
        <div class="form-row">
          <div class="form-group">
            <label class="form-label">证书名称 <span class="required">*</span></label>
            <input
              v-model="form.name"
              type="text"
              class="form-input"
              :class="{ 'has-error': formErrors.name }"
              placeholder="输入证书名称"
            />
            <div v-if="formErrors.name" class="form-error">{{ formErrors.name }}</div>
          </div>
          <div class="form-group">
            <label class="form-label">所属集群 <span class="required">*</span></label>
            <ClusterSelect
              v-model="form.cluster_id"
              :clusters="clusters"
              :disabled="!!editingCert"
              :class="{ 'has-error': formErrors.cluster_id }"
            />
            <!-- ssl-ux-review-fixes 6.7：禁用原因说明 -->
            <div v-if="editingCert" class="form-hint">证书归属集群创建后不可更改</div>
            <div v-if="formErrors.cluster_id" class="form-error">{{ formErrors.cluster_id }}</div>
          </div>
        </div>
        <!-- 编辑模式：SNI 只读展示（DNS/IP 分组），不允许修改，避免匹配名单与证书 SAN 脱节 -->
        <div v-if="editingCert" class="form-group">
          <label class="form-label">SNI 匹配名单</label>
          <div class="sni-readonly">
            <div class="sni-readonly-row">
              <span class="sni-readonly-label">DNS 域名</span>
              <div class="sni-readonly-tags">
                <span
                  v-for="tag in dnsTags"
                  :key="tag"
                  class="sni-tag"
                  :class="{ 'sni-tag-locked': isReservedSni(tag) }"
                >
                  {{ tag }}<span v-if="isReservedSni(tag)" class="sni-tag-reserved">系统保留</span>
                </span>
                <span v-if="dnsTags.length === 0" class="sni-readonly-empty">无</span>
              </div>
            </div>
            <div class="sni-readonly-row">
              <span class="sni-readonly-label">IP 地址</span>
              <div class="sni-readonly-tags">
                <span v-for="tag in ipTags" :key="tag" class="sni-tag">{{ tag }}</span>
                <span v-if="ipTags.length === 0" class="sni-readonly-empty">无</span>
              </div>
            </div>
          </div>
          <div class="form-hint">
            匹配名单不可编辑。如需新增域名/IP，请重新生成证书（生成时填写 SAN），或在其他证书中调整。
          </div>
        </div>
        <!-- 创建/导入模式：可编辑 SNI 输入 -->
        <div v-else class="form-group">
          <label class="form-label">SNI 域名 <span class="required">*</span></label>
          <div class="sni-tag-input" :class="{ 'has-error': formErrors.sni }" @click="sniInputRef?.focus()">
            <span v-for="(tag, i) in sniTags" :key="i" class="sni-tag">
              <span class="sni-tag-text">{{ tag }}</span>
              <span class="sni-tag-remove" @click.stop="removeSniTag(i)">&times;</span>
            </span>
            <input
              ref="sniInputRef"
              v-model="sniInputValue"
              type="text"
              class="sni-input-inline"
              placeholder="Enter 或逗号添加，支持粘贴多个"
              @keydown.enter.prevent="addSniTag"
              @keydown.space.prevent="addSniTag"
              @keydown="onSniKeydown"
              @keydown.backspace="onSniBackspace"
            />
          </div>
          <div class="form-hint">每个域名独立添加，支持通配符如 *.example.com；IP 地址也会被 nginx 按字面匹配</div>
          <div v-if="formErrors.sni" class="form-error">{{ formErrors.sni }}</div>
          <div v-if="!editingCert && form.cert_type === 'server'" class="form-hint">
            建议 SNI 包含系统保留域名 edge.local，否则管理链路/健康检查可能握手失败
          </div>
        </div>
        <div class="form-row">
          <div class="form-group">
            <label class="form-label">证书类型</label>
            <a-select v-model:value="form.cert_type" style="width: 100%">
              <a-select-option value="server">
                <div style="font-weight: 600; font-size: 13px">server（服务端）</div>
                <div style="font-size: 11px; color: var(--muted); line-height: 1.4">接收浏览器访问</div>
              </a-select-option>
              <a-select-option value="client">
                <div style="font-weight: 600; font-size: 13px">client（客户端）</div>
                <div style="font-size: 11px; color: var(--muted); line-height: 1.4">访问后端负载</div>
              </a-select-option>
            </a-select>
          </div>
          <div class="form-group" style="flex: 2">
            <label class="form-label">SSL 协议版本</label>
            <div class="method-chips">
              <span
                v-for="p in SSL_PROTOCOLS"
                :key="p"
                class="method-chip"
                :class="{ selected: form.ssl_protocols.includes(p) }"
                @click="toggleProtocol(p)"
                >{{ p }}</span
              >
            </div>
          </div>
        </div>

        <div class="form-row">
          <div class="form-group" style="flex: 1">
            <label class="form-label">证书文件 (PEM) <span class="required">*</span></label>
            <div style="display: flex; gap: 8px; margin-bottom: 8px">
              <button
                class="btn btn-ghost btn-sm"
                :class="{ active: certInputMode === 'file' }"
                @click="certInputMode = 'file'"
              >
                上传文件
              </button>
              <button
                class="btn btn-ghost btn-sm"
                :class="{ active: certInputMode === 'text' }"
                @click="certInputMode = 'text'"
              >
                粘贴文本
              </button>
            </div>
            <input
              v-if="certInputMode === 'file'"
              type="file"
              accept=".crt,.pem,.cert"
              @change="onCertFileChange"
              style="width: 100%"
              :class="{ 'has-error': formErrors.cert }"
            />
            <!-- ssl-ux-review-fixes 5.1：文件读取反馈 + 一键切粘贴模式查看内容 -->
            <div v-if="certInputMode === 'file' && certFileName" class="form-hint file-loaded-hint">
              <span>已读取 {{ certFileName }}</span>
              <button class="btn btn-ghost btn-sm" type="button" @click="certInputMode = 'text'">查看内容</button>
            </div>
            <textarea
              v-else
              v-model="form.cert"
              class="form-input"
              :class="{ 'has-error': formErrors.cert }"
              rows="8"
              placeholder="-----BEGIN CERTIFICATE-----&#10;...&#10;-----END CERTIFICATE-----"
            ></textarea>
            <div v-if="formErrors.cert" class="form-error">{{ formErrors.cert }}</div>
          </div>
          <div class="form-group" style="flex: 1">
            <label class="form-label">私钥文件 (PEM) <span class="required">*</span></label>
            <div style="display: flex; gap: 8px; margin-bottom: 8px">
              <button
                class="btn btn-ghost btn-sm"
                :class="{ active: keyInputMode === 'file' }"
                @click="keyInputMode = 'file'"
              >
                上传文件
              </button>
              <button
                class="btn btn-ghost btn-sm"
                :class="{ active: keyInputMode === 'text' }"
                @click="keyInputMode = 'text'"
              >
                粘贴文本
              </button>
            </div>
            <input
              v-if="keyInputMode === 'file'"
              type="file"
              accept=".key,.pem"
              @change="onKeyFileChange"
              style="width: 100%"
              :class="{ 'has-error': formErrors.key }"
            />
            <!-- ssl-ux-review-fixes 5.1：同款读取反馈 -->
            <div v-if="keyInputMode === 'file' && keyFileName" class="form-hint file-loaded-hint">
              <span>已读取 {{ keyFileName }}</span>
              <button class="btn btn-ghost btn-sm" type="button" @click="keyInputMode = 'text'">查看内容</button>
            </div>
            <textarea
              v-else
              v-model="form.key"
              class="form-input"
              :class="{ 'has-error': formErrors.key }"
              rows="8"
              :placeholder="editingKeyPlaceholder"
            ></textarea>
            <div v-if="formErrors.key" class="form-error">{{ formErrors.key }}</div>
          </div>
        </div>

        <!-- ssl-ux-review-fixes 10.2：PEM 即时预览（CN/有效期/算法/配对；不配对红色警示） -->
        <div
          v-if="pemPreview"
          class="pem-preview-row"
          :class="{ 'pem-preview-mismatch': pemPreview.key_match === false }"
        >
          <template v-if="pemPreview.cert">
            <span>证书 CN：{{ pemPreview.cert.subject_cn || '（无 CN）' }}</span>
            <span v-if="pemPreview.cert.not_after">有效期至 {{ formatDateOnly(pemPreview.cert.not_after) }}</span>
            <span>{{ sslAlgorithmLabel(pemPreview.cert.algorithm) }}</span>
            <span v-if="pemPreview.key_match === true" class="pem-preview-match-ok">✓ 证书与私钥配对</span>
            <span v-else-if="pemPreview.key_match === false" class="pem-preview-match-bad"
              >✗ 证书与私钥不配对，请检查</span
            >
          </template>
          <template v-else>
            <span class="pem-preview-invalid">证书内容无法解析，请检查粘贴/上传的内容</span>
          </template>
        </div>

        <div v-if="showGmCheckbox" class="form-group">
          <label class="checkbox-label">
            <input type="checkbox" v-model="form.gm" /> <span>国密双证书 (GM/NTLS)</span>
          </label>
        </div>

        <template v-if="form.gm">
          <div class="form-row">
            <div class="form-group" style="flex: 1">
              <label class="form-label">签名证书 (sign_cert) <span class="required">*</span></label>
              <div style="display: flex; gap: 8px; margin-bottom: 8px">
                <button
                  class="btn btn-ghost btn-sm"
                  :class="{ active: signCertInputMode === 'file' }"
                  @click="signCertInputMode = 'file'"
                >
                  上传文件
                </button>
                <button
                  class="btn btn-ghost btn-sm"
                  :class="{ active: signCertInputMode === 'text' }"
                  @click="signCertInputMode = 'text'"
                >
                  粘贴文本
                </button>
              </div>
              <input
                v-if="signCertInputMode === 'file'"
                type="file"
                accept=".crt,.pem"
                @change="onSignCertFileChange"
                style="width: 100%"
                :class="{ 'has-error': formErrors.sign_cert }"
              />
              <textarea
                v-else
                v-model="form.sign_cert"
                class="form-input"
                :class="{ 'has-error': formErrors.sign_cert }"
                rows="6"
                placeholder="-----BEGIN CERTIFICATE-----&#10;...&#10;-----END CERTIFICATE-----"
              ></textarea>
              <div v-if="formErrors.sign_cert" class="form-error">{{ formErrors.sign_cert }}</div>
            </div>
            <div class="form-group" style="flex: 1">
              <label class="form-label">签名私钥 (sign_key) <span class="required">*</span></label>
              <div style="display: flex; gap: 8px; margin-bottom: 8px">
                <button
                  class="btn btn-ghost btn-sm"
                  :class="{ active: signKeyInputMode === 'file' }"
                  @click="signKeyInputMode = 'file'"
                >
                  上传文件
                </button>
                <button
                  class="btn btn-ghost btn-sm"
                  :class="{ active: signKeyInputMode === 'text' }"
                  @click="signKeyInputMode = 'text'"
                >
                  粘贴文本
                </button>
              </div>
              <input
                v-if="signKeyInputMode === 'file'"
                type="file"
                accept=".key,.pem"
                @change="onSignKeyFileChange"
                style="width: 100%"
                :class="{ 'has-error': formErrors.sign_key }"
              />
              <textarea
                v-else
                v-model="form.sign_key"
                class="form-input"
                :class="{ 'has-error': formErrors.sign_key }"
                rows="6"
                :placeholder="editingKeyPlaceholder"
              ></textarea>
              <div v-if="formErrors.sign_key" class="form-error">{{ formErrors.sign_key }}</div>
            </div>
          </div>
        </template>

        <!-- 双向认证 (mTLS) -->
        <template v-if="form.gm && form.cert_type === 'server'">
          <div class="form-group" style="margin-top: 8px">
            <label class="checkbox-label">
              <input type="checkbox" v-model="mtlsEnabled" /> <span>启用双向认证 (mTLS)</span>
            </label>
          </div>
          <template v-if="mtlsEnabled">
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
                    placeholder="-----BEGIN CERTIFICATE-----&#10;...&#10;-----END CERTIFICATE-----"
                  ></textarea>
                  <div class="form-hint">客户端的 CA 根证书 PEM，用于验证客户端证书</div>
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
                    <div class="form-hint">客户端证书链最大深度，0 表示不限制</div>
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
                          v-model="mtlsSkipInputValue"
                          type="text"
                          class="form-input"
                          placeholder="输入正则表达式"
                          @keydown.enter.prevent="addMtlsSkipTag"
                        />
                        <button class="btn btn-primary btn-sm" @click="addMtlsSkipTag">添加</button>
                      </div>
                    </div>
                    <div class="form-hint">匹配这些 URI 的请求跳过 mTLS 验证</div>
                  </div>
                </div>
              </div>
            </div>
          </template>
        </template>

        <div class="form-group">
          <label class="form-label">描述</label>
          <textarea v-model="form.description" class="form-input" rows="2" placeholder="可选描述"></textarea>
        </div>
        <div class="form-row">
          <div class="form-group">
            <label class="form-label">组织 (O)</label>
            <input v-model="form.organization" type="text" class="form-input" placeholder="如 EMBRACE" />
            <div class="form-hint">显示在证书的"颁发对象"中</div>
          </div>
          <div class="form-group">
            <label class="form-label">组织单位 (OU)</label>
            <input v-model="form.organizational_unit" type="text" class="form-input" placeholder="如 EDGE" />
            <div class="form-hint">显示在证书的"颁发对象"中</div>
          </div>
        </div>
      </div>

      <div class="modal-footer">
        <button class="btn btn-secondary" @click="handleClose">取消</button>
        <button class="btn btn-primary" :disabled="submitting" @click="handleSubmit">
          {{ submitting ? '保存中...' : editingCert ? '保存' : '创建' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, computed, onScopeDispose } from 'vue'
import ClusterSelect from '@/components/ClusterSelect.vue'
import { message } from 'ant-design-vue'
import { createSslCertificate, updateSslCertificate, previewSslPem } from '@/api/ssl'
import { isReservedSni, splitSniTags } from '@/utils/sniTags'
import { isIpAddress } from '@/utils/ip'
import { sslAlgorithmLabel } from '@/utils/sslLabel'
import { showOverlayModal } from '@/composables/useOverlayModal'
import { formatDateOnly } from '@/utils/format'
import type { SslCertificate, SslPemPreviewResponse } from '@/types/ssl'
import { useModalA11y } from '@/composables/useModalA11y'

const props = defineProps<{
  visible: boolean
  clusters: any[]
  editingCert?: SslCertificate | null
  /** ssl-ux-review-fixes 6.6：列表集群筛选非空时预选该集群（仅创建模式） */
  initialClusterId?: string | null
  /** 保存后发布引导（publish-guide 批 5）：开启后保存成功弹「立即发布/稍后」引导并停发 toast */
  withPublishGuide?: boolean
}>()

const emit = defineEmits<{
  close: []
  /** 引导弹窗「立即发布」→ 调用方打开该证书的既有发布确认弹窗，系统不自动发布 */
  'publish-requested': [payload: { clusterId: number; certId: number | null; name: string }]
}>()

// ssl-ux-review-fixes 9.3：编辑模式私钥不回填明文，占位符提示留空语义
const editingKeyPlaceholder = computed(() =>
  props.editingCert ? '已保存，留空表示不修改' : '-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----',
)

const SSL_PROTOCOLS = ['TLSv1.1', 'TLSv1.2', 'TLSv1.3']

const certInputMode = ref<'file' | 'text'>('file')
const keyInputMode = ref<'file' | 'text'>('file')
const signCertInputMode = ref<'file' | 'text'>('file')
const signKeyInputMode = ref<'file' | 'text'>('file')
const submitting = ref(false)

const sniTags = ref<string[]>([])
const sniInputValue = ref('')
const sniInputRef = ref<HTMLInputElement | null>(null)
// ssl-ux-review-fixes 5.1：文件读取反馈（文件名 + 一键查看内容）
const certFileName = ref('')
const keyFileName = ref('')

// 编辑模式只读展示：DNS/IP 分组
const dnsTags = ref<string[]>([])
const ipTags = ref<string[]>([])

function splitSniByType(tags: string[]) {
  dnsTags.value = tags.filter((t) => !isIpAddress(t))
  ipTags.value = tags.filter((t) => isIpAddress(t))
}

const mtlsEnabled = ref(false)
const mtlsExpanded = ref(false)
const mtlsSkipTags = ref<string[]>([])
const mtlsSkipInputValue = ref('')

function addSniTag() {
  // ssl-ux-review-fixes 5.2：粘贴 a.com,b.com 一次拆为多标签（与生成弹窗同语义）
  const tokens = splitSniTags(sniInputValue.value)
  if (tokens.length === 0) return
  for (const t of tokens) {
    if (!sniTags.value.includes(t)) sniTags.value.push(t)
  }
  sniInputValue.value = ''
}

function onSniKeydown(e: KeyboardEvent) {
  if (e.key === ',' || e.key === '，') {
    e.preventDefault()
    addSniTag()
  }
}

function removeSniTag(index: number) {
  sniTags.value.splice(index, 1)
}

function onSniBackspace() {
  if (sniInputValue.value === '' && sniTags.value.length > 0) {
    sniTags.value.pop()
  }
}

function addMtlsSkipTag() {
  const val = mtlsSkipInputValue.value.trim()
  if (!val) return
  if (mtlsSkipTags.value.includes(val)) {
    mtlsSkipInputValue.value = ''
    return
  }
  mtlsSkipTags.value.push(val)
  mtlsSkipInputValue.value = ''
}

function removeMtlsSkipTag(index: number) {
  mtlsSkipTags.value.splice(index, 1)
}

// 头部元信息 chips（modal-universal-redesign J 语言）：作用对象=所选集群，选集群后显示
const headerChips = computed(() => {
  const c = props.clusters.find((x) => String(x.id) === String(form.cluster_id))
  return c ? [{ label: `集群 · ${c.display_name || c.name}` }] : []
})
const form = reactive({
  name: '',
  cluster_id: '' as number | string,
  cert_type: 'server',
  sni: '',
  cert: '',
  key: '',
  ssl_protocols: [] as string[],
  description: '',
  gm: false,
  sign_cert: '',
  sign_key: '',
  organization: '',
  organizational_unit: '',
  client_ca: '',
  client_depth: '' as number | string,
  skip_mtls_uri_regex: [] as string[],
})

// ssl-ux-review-fixes 10.2：PEM 即时预览（防抖 500ms；证书为空不预览；置于 form 声明后避免 TDZ）
const pemPreview = ref<SslPemPreviewResponse | null>(null)
let pemPreviewTimer: ReturnType<typeof setTimeout> | null = null
// 卸载时清理挂起的防抖定时器（不清理会跨组件生命周期在测试/快速开关中误触发）
onScopeDispose(() => {
  if (pemPreviewTimer) clearTimeout(pemPreviewTimer)
})

watch([() => form.cert, () => form.key, () => form.cluster_id], ([cert, key]) => {
  if (pemPreviewTimer) clearTimeout(pemPreviewTimer)
  if (!cert || !form.cluster_id) {
    pemPreview.value = null
    return
  }
  pemPreviewTimer = setTimeout(async () => {
    try {
      const res = await previewSslPem(Number(form.cluster_id), { cert, key: key || undefined })
      pemPreview.value = res.data ?? null
    } catch {
      pemPreview.value = null
    }
  }, 500)
})

const showGmCheckbox = computed(() => {
  if (!props.editingCert) return true
  const algo = props.editingCert.algorithm
  return algo !== 'rsa' && algo !== 'ecc'
})

const formErrors = reactive<Record<string, string>>({})

function clearErrors() {
  for (const k of Object.keys(formErrors)) delete formErrors[k]
}

function validate(): boolean {
  clearErrors()
  let valid = true
  if (!form.name.trim()) {
    formErrors.name = '请输入证书名称'
    valid = false
  }
  if (!form.cluster_id) {
    formErrors.cluster_id = '请选择集群'
    valid = false
  }
  if (sniTags.value.length === 0 && !props.editingCert) {
    formErrors.sni = '请至少添加一个 SNI 域名'
    valid = false
  }
  if (!form.cert.trim()) {
    formErrors.cert = '请上传或粘贴证书文件'
    valid = false
  }
  // ssl-ux-review-fixes 9.3/9.4：编辑模式私钥留空=不修改（响应已掩码，不回填明文），校验放行
  if (!props.editingCert && !form.key.trim()) {
    formErrors.key = '请上传或粘贴私钥文件'
    valid = false
  }
  // 创建时国密模式要求签名证书必填；编辑时不强制（可能是单证书模式）
  if (form.gm && !props.editingCert) {
    if (!form.sign_cert.trim()) {
      formErrors.sign_cert = '国密模式下请上传签名证书'
      valid = false
    }
    if (!form.sign_key.trim()) {
      formErrors.sign_key = '国密模式下请上传签名私钥'
      valid = false
    }
  }
  return valid
}

function toggleProtocol(p: string) {
  const idx = form.ssl_protocols.indexOf(p)
  if (idx >= 0) form.ssl_protocols.splice(idx, 1)
  else form.ssl_protocols.push(p)
}

watch(
  () => props.visible,
  (v) => {
    if (!v) return
    clearErrors()
    pemPreview.value = null
    certInputMode.value = 'file'
    keyInputMode.value = 'file'
    signCertInputMode.value = 'file'
    signKeyInputMode.value = 'file'
    if (props.editingCert) {
      const c = props.editingCert
      form.name = c.name
      form.cluster_id = c.cluster_id
      form.cert_type = c.cert_type
      sniTags.value = c.sni
        ? c.sni
            .split(',')
            .map((s: string) => s.trim())
            .filter(Boolean)
        : []
      // uapm 修复：优先用证书 SAN（序列化期从 cert PEM 解析），sni 拆分仅作旧载荷回退
      if (Array.isArray(c.dns_sans) || Array.isArray(c.ip_sans)) {
        dnsTags.value = c.dns_sans || []
        ipTags.value = c.ip_sans || []
      } else {
        splitSniByType(sniTags.value)
      }
      form.cert = c.cert
      form.key = c.key || c.private_key || ''
      form.ssl_protocols = c.ssl_protocols
        ? (() => {
            try {
              return JSON.parse(c.ssl_protocols)
            } catch {
              return ['TLSv1.2', 'TLSv1.3']
            }
          })()
        : ['TLSv1.2', 'TLSv1.3']
      form.description = c.description || ''
      // gm 表示"国密双证书模式"：只有既有 gm 标记又有 sign_cert 时才视为双证书
      form.gm = !!(c.gm && c.sign_cert)
      form.sign_cert = c.sign_cert || ''
      form.sign_key = c.sign_key || ''
      form.organization = c.organization || ''
      form.organizational_unit = c.organizational_unit || ''
      // mTLS 回填：任一字段有值即视为已启用
      mtlsEnabled.value = !!(c.client_ca || c.client_depth != null || c.skip_mtls_uri_regex)
      form.client_ca = c.client_ca || ''
      form.client_depth = c.client_depth ?? ''
      if (c.skip_mtls_uri_regex) {
        try {
          mtlsSkipTags.value = JSON.parse(c.skip_mtls_uri_regex)
        } catch {
          mtlsSkipTags.value = [c.skip_mtls_uri_regex]
        }
      } else {
        mtlsSkipTags.value = []
      }
      mtlsExpanded.value = mtlsEnabled.value
    } else {
      form.name = ''
      // ssl-ux-review-fixes 6.6：预选列表当前集群筛选
      form.cluster_id = props.initialClusterId ? Number(props.initialClusterId) : ''
      form.cert_type = 'server'
      sniTags.value = []
      splitSniByType([])
      form.cert = ''
      form.key = ''
      form.ssl_protocols = ['TLSv1.2', 'TLSv1.3']
      form.description = ''
      form.gm = false
      form.sign_cert = ''
      form.sign_key = ''
      form.organization = ''
      form.organizational_unit = ''
      mtlsEnabled.value = false
      form.client_ca = ''
      form.client_depth = ''
      mtlsSkipTags.value = []
      mtlsExpanded.value = false
    }
  },
)

function onCertFileChange(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  if (!file) return
  const reader = new FileReader()
  reader.onload = () => {
    form.cert = reader.result as string
    certFileName.value = file.name
  }
  reader.readAsText(file)
}

function onKeyFileChange(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  if (!file) return
  const reader = new FileReader()
  reader.onload = () => {
    form.key = reader.result as string
    keyFileName.value = file.name
  }
  reader.readAsText(file)
}

function onSignCertFileChange(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  if (!file) return
  const reader = new FileReader()
  reader.onload = () => {
    form.sign_cert = reader.result as string
  }
  reader.readAsText(file)
}

function onSignKeyFileChange(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  if (!file) return
  const reader = new FileReader()
  reader.onload = () => {
    form.sign_key = reader.result as string
  }
  reader.readAsText(file)
}

async function handleSubmit() {
  if (!validate()) return
  submitting.value = true
  try {
    const data: any = {
      name: form.name,
      cluster_id: form.cluster_id,
      cert_type: form.cert_type,
      cert: form.cert,
      private_key: form.key,
      description: form.description || undefined,
      gm: form.gm || undefined,
      organization: form.organization.trim() || undefined,
      organizational_unit: form.organizational_unit.trim() || undefined,
    }
    // ssl-ux-review-fixes 9.4：编辑模式留空私钥不进 payload（留空=不修改；后端 9.4 同款单字段跳过双防）
    if (props.editingCert && !form.key.trim()) {
      delete data.private_key
    }
    // 创建/导入时提交 sni；编辑时 SNI 只读，不提交（后端 exclude_unset 不会改动它）
    if (!props.editingCert) {
      data.sni = sniTags.value.join(',')
    }
    if (form.gm) {
      data.sign_cert = form.sign_cert
      // ssl-ux-review-fixes 9.4：编辑模式留空签名私钥不进 payload（掩码空串严禁回写清库）
      if (!props.editingCert || form.sign_key.trim()) {
        data.sign_key = form.sign_key
      }
    }
    if (form.ssl_protocols.length > 0) {
      data.ssl_protocols = JSON.stringify(form.ssl_protocols)
    }
    if (mtlsEnabled.value && form.gm && form.cert_type === 'server') {
      if (form.client_ca) data.client_ca = form.client_ca
      if (form.client_depth !== '' && form.client_depth != null) data.client_depth = Number(form.client_depth)
      if (mtlsSkipTags.value.length > 0) data.skip_mtls_uri_regex = JSON.stringify(mtlsSkipTags.value)
    }
    const cid = Number(form.cluster_id)
    const savedName = form.name
    let savedId: number | null = null
    if (props.editingCert) {
      savedId = props.editingCert.id ?? null
      await updateSslCertificate(cid, props.editingCert.id, data)
      // ssl-ux-review-fixes 组 2.4：已发布证书的修改仅平台侧生效
      if (!props.withPublishGuide) {
        message.success(props.editingCert.pending_publish ? '已更新（平台侧），重新发布后 Edge 生效' : '已更新')
      }
    } else {
      const res = await createSslCertificate(cid, data)
      savedId = res?.data?.id ?? null
      if (!props.withPublishGuide) message.success('已创建')
    }
    emit('close')
    if (props.withPublishGuide) {
      // publish-guide 批 5：单通道——保存成功由引导弹窗呈现（save-guide-single-channel），
      // 「立即发布」emit 交调用方打开既有发布确认弹窗（选节点），不自动发布
      showOverlayModal({
        title: '保存成功',
        content: '配置尚未发布，发布后才会推送到 Edge 节点生效。',
        okText: '立即发布',
        cancelText: '稍后',
        onOk: () => {
          emit('publish-requested', { clusterId: cid, certId: savedId, name: savedName })
        },
      })
    }
  } catch (e: any) {
    // ssl-ux-review-fixes 5.3：422 detail 数组逐条拼接，不再直出 [object Object]
    const d = e.response?.data?.detail
    let reason: string
    if (Array.isArray(d)) reason = d.map((it: any) => it?.msg || JSON.stringify(it)).join('；')
    else if (typeof d === 'string' && d) reason = d
    else reason = '操作失败'
    message.error(`保存失败：${reason}`)
  } finally {
    submitting.value = false
  }
}

/** 弹窗可访问性（modal-a11y-shell）：Esc 只关最上层 + 焦点进/出 */
const dialogEl = ref<HTMLElement | null>(null)
useModalA11y(() => props.visible, handleClose, dialogEl)

function handleClose() {
  emit('close')
}
</script>

<style scoped>
.method-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding-top: 4px;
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

/* ── SNI Tag Input ── */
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
  border-color: var(--danger);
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
  margin-left: 2px;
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
  flex: 1;
  min-width: 140px;
  border: none;
  outline: none;
  background: transparent;
  font-size: 13px;
  color: var(--fg);
  padding: 2px 0;
  font-family: var(--font-mono);
}
.sni-input-inline::placeholder {
  color: var(--muted);
  font-size: 12px;
  font-family: var(--font-body);
}

/* ── SNI Readonly (edit mode) ── */
.sni-readonly {
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface);
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.sni-readonly-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}
.sni-readonly-label {
  flex-shrink: 0;
  width: 76px;
  font-size: 12px;
  color: var(--muted);
  line-height: 22px;
  padding-top: 2px;
}
.sni-readonly-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  flex: 1;
}
.sni-readonly-empty {
  font-size: 12px;
  color: var(--muted);
  line-height: 24px;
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

/* ssl-ux-review-fixes 10.2：PEM 即时预览行 */
.pem-preview-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 16px;
  padding: 8px 12px;
  margin-bottom: 12px;
  font-size: 13px;
  color: var(--muted, #666);
  background: var(--bg-secondary, #f5f5f5);
  border-radius: 6px;
}
.pem-preview-row.pem-preview-mismatch {
  background: oklch(65% 0.2 25 / 12%);
  color: oklch(50% 0.2 25);
}
.pem-preview-match-ok {
  color: var(--success);
}
.pem-preview-match-bad,
.pem-preview-invalid {
  color: oklch(50% 0.2 25);
  font-weight: 600;
}
</style>
