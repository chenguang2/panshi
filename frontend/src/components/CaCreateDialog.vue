<template>
  <div class="modal-overlay" :style="{ display: visible ? 'flex' : 'none' }">
    <div ref="dialogEl" tabindex="-1" role="dialog" aria-modal="true" class="modal" style="max-width: 520px">
      <div class="modal-header">
        <div class="ht">
          <h2>创建 CA 根证书</h2>
          <p class="modal-desc">平台自建 CA 信任锚点，可向集群内用户分发签发服务器证书</p>
        </div>
        <div v-if="headerChips.length" class="modal-meta">
          <span v-for="c in headerChips" :key="c.label" class="chip">{{ c.label }}</span>
        </div>
        <button class="modal-close" @click="handleClose">&times;</button>
      </div>

      <div class="modal-body">
        <div class="form-row">
          <div class="form-group">
            <label class="form-label">证书算法 <span class="required">*</span></label>
            <a-select v-model:value="form.algorithm" style="width: 100%" :disabled="creating">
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
              :model-value="form.cluster_id"
              :clusters="clusters"
              :disabled="creating"
              @update:model-value="onClusterFieldChange"
            />
          </div>
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">证书名称 <span class="required">*</span></label>
            <input
              v-model="form.name"
              type="text"
              class="form-input"
              placeholder="例如：生产环境 CA"
              :disabled="creating"
            />
          </div>
          <div class="form-group">
            <label class="form-label">通用名称 CN</label>
            <input
              v-model="form.common_name"
              type="text"
              class="form-input"
              placeholder="默认取证书名称"
              :disabled="creating"
            />
            <div class="form-hint">可选，默认使用证书名称</div>
          </div>
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">组织 (O)</label>
            <input
              v-model="form.organization"
              type="text"
              class="form-input"
              placeholder="默认 EMBRACE"
              :disabled="creating"
            />
            <div class="form-hint">机构/公司名称，显示在证书的"颁发对象"中</div>
          </div>
          <div class="form-group">
            <label class="form-label">组织单位 (OU)</label>
            <input
              v-model="form.organizational_unit"
              type="text"
              class="form-input"
              placeholder="默认 EDGE"
              :disabled="creating"
            />
            <div class="form-hint">部门名称，显示在证书的"颁发对象"中</div>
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
            :disabled="creating"
          />
          <div class="form-hint">天，默认 3650（10 年）</div>
        </div>

        <div v-if="errorMsg" class="error-detail-box">
          <div class="error-detail-header">操作失败</div>
          <div class="error-detail-body">{{ errorMsg }}</div>
        </div>
      </div>

      <div class="modal-footer">
        <button class="btn btn-ghost" @click="handleClose" :disabled="creating">取消</button>
        <button
          class="btn btn-primary"
          @click="handleCreate"
          :disabled="creating || !form.cluster_id || !form.name.trim()"
        >
          {{ creating ? '创建中...' : '创建 CA' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, computed } from 'vue'
import ClusterSelect from '@/components/ClusterSelect.vue'
import { message } from 'ant-design-vue'
import { useModalA11y } from '@/composables/useModalA11y'

const props = defineProps<{
  visible: boolean
  clusters: any[]
}>()

const emit = defineEmits<{
  close: []
  success: []
}>()

// 头部元信息 chips（modal-universal-redesign J 语言）：作用对象=所选集群，选集群后显示
const headerChips = computed(() => {
  const c = props.clusters.find((x) => String(x.id) === String(form.cluster_id))
  return c ? [{ label: `集群 · ${c.display_name || c.name}` }] : []
})
const form = reactive({
  cluster_id: null as number | null,
  name: '',
  common_name: '',
  organization: '',
  organizational_unit: '',
  validity_days: 3650,
  algorithm: 'rsa' as 'sm2' | 'rsa' | 'ecc',
})

const creating = ref(false)
const errorMsg = ref('')

/** ClusterSelect emit number|string → 表单 number|null（null=未选，antd placeholder 语义） */
function onClusterFieldChange(value: number | string) {
  form.cluster_id = value === '' ? null : Number(value)
}

async function handleCreate() {
  if (!form.cluster_id || !form.name.trim()) return
  creating.value = true
  errorMsg.value = ''

  try {
    const { default: api } = await import('@/api')
    await api.post(`/clusters/${form.cluster_id}/ssl/ca`, {
      name: form.name.trim(),
      common_name: form.common_name.trim() || undefined,
      organization: form.organization.trim() || undefined,
      organizational_unit: form.organizational_unit.trim() || undefined,
      validity_days: form.validity_days,
      algorithm: form.algorithm,
    })
    message.success('CA 根证书创建成功')
    emit('success')
  } catch (e: any) {
    const detail = e?.response?.data?.detail || e?.message || '创建失败'
    errorMsg.value = typeof detail === 'string' ? detail : '创建失败'
  } finally {
    creating.value = false
  }
}

function handleClose() {
  if (creating.value) return
  emit('close')
}

watch(
  () => props.visible,
  (v) => {
    if (v) {
      form.cluster_id = null
      form.name = ''
      form.common_name = ''
      form.organization = ''
      form.organizational_unit = ''
      form.validity_days = 3650
      form.algorithm = 'rsa'
      errorMsg.value = ''
    }
  },
)

/** 弹窗可访问性（modal-a11y-shell 批次 2b）：Esc 只关最上层 + 焦点进/出 */
const dialogEl = ref<HTMLElement | null>(null)
useModalA11y(() => props.visible, handleClose, dialogEl)
</script>

<style scoped>
.form-row {
  display: flex;
  gap: 16px;
  margin-bottom: 0;
}
.form-row .form-group {
  flex: 1;
}
.error-detail-box {
  margin-top: 12px;
  padding: 12px;
  background: #fff2f0;
  border: 1px solid #ffccc7;
  border-radius: 6px;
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
