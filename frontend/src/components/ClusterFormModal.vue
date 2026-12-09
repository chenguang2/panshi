<template>
  <div class="modal-overlay" :style="{ display: visible ? 'flex' : 'none' }">
    <div ref="dialogEl" tabindex="-1" role="dialog" aria-modal="true" class="modal">
      <div class="modal-header">
        <div class="ht">
          <h2>{{ editingCluster ? '编辑集群' : '添加集群' }}</h2>
          <p class="modal-desc">登记网关集群；集群内可挂节点、路由、上游与插件</p>
        </div>
        <button class="modal-close" @click="handleCancel">&times;</button>
      </div>
      <div class="modal-body">
        <div class="form-row">
          <div class="form-group">
            <label class="form-label">名称 <span class="required">*</span></label>
            <input
              type="text"
              class="form-input"
              :class="{ 'has-error': formErrors.name }"
              v-model="form.name"
              @blur="validateName"
            />
            <span class="form-error" v-if="formErrors.name">{{ formErrors.name }}</span>
            <span class="form-hint" v-else-if="editingCluster"
              >技术标识：日志、审计与脚本引用按此名称记录；仅调整对外展示请改『显示名称』</span
            >
            <span class="form-hint" v-else>小写字母、数字、中划线组成，中划线不能在首尾</span>
          </div>
          <div class="form-group">
            <label class="form-label">显示名称 <span class="required">*</span></label>
            <input
              type="text"
              class="form-input"
              :class="{ 'has-error': formErrors.display_name }"
              v-model="form.display_name"
            />
            <span class="form-error" v-if="formErrors.display_name">{{ formErrors.display_name }}</span>
          </div>
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">分组</label>
            <select class="form-input" v-model="form.group_name" @change="onGroupChange">
              <option value="">未分组</option>
              <option v-for="g in allGroupOptions" :key="g" :value="g">{{ g }}</option>
              <option value="__new__">新建分组...</option>
            </select>
            <div v-if="showNewGroupInput" class="inline-group" style="display: flex; gap: 4px; margin-top: 6px">
              <input
                ref="newGroupInputRef"
                type="text"
                class="form-input"
                :class="{ 'has-error': newGroupError }"
                v-model="newGroupName"
                placeholder="新建分组名称"
                @keyup.enter="addNewGroup"
                style="flex: 1"
              />
              <button class="btn btn-sm btn-primary" @click="addNewGroup">添加</button>
            </div>
            <span v-if="newGroupError" class="form-error" style="margin-top: 4px">{{ newGroupError }}</span>
          </div>
          <div class="form-group">
            <label class="form-label">所属区域</label>
            <select class="form-input" v-model="form.region_code">
              <option value="">直连（无中继）</option>
              <option v-for="r in regionOptions" :key="r.code" :value="r.code">{{ r.name }}（{{ r.code }}）</option>
            </select>
            <span v-if="regionLoadError" class="form-hint" style="color: var(--warning)"
              >区域列表加载失败，当前仅可直连</span
            >
            <span v-else class="form-hint">跨中心中继：挂接区域后，该集群节点经对应路局网关执行</span>
          </div>
        </div>

        <div class="form-row" :class="{ 'form-row--single': !editingCluster }">
          <div class="form-group">
            <label class="form-label">Admin Key</label>
            <input
              type="password"
              class="form-input"
              v-model="form.admin_key"
              placeholder="Edge 节点 Admin API 密钥（编辑时留空 = 保持原值）"
            />
          </div>
          <div class="form-group" v-if="editingCluster">
            <label class="form-label">状态</label>
            <select class="form-input" v-model="form.status">
              <option value="1">已启用</option>
              <option value="0">已禁用</option>
            </select>
            <span class="form-hint">启用后集群可被发布与连接测试</span>
          </div>
        </div>

        <div class="form-group">
          <label class="form-label">描述</label>
          <textarea class="form-input" v-model="form.description" rows="3"></textarea>
        </div>
      </div>
      <div class="modal-footer">
        <button class="btn btn-secondary" @click="handleCancel">取消</button>
        <button class="btn btn-primary" :disabled="submitting" @click="handleSubmit">
          {{ submitting ? '保存中...' : editingCluster ? '保存' : '创建' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, watchEffect, computed, nextTick, h } from 'vue'
import { useRouter } from 'vue-router'
import { message } from 'ant-design-vue'
import api from '@/api'
import type { Cluster } from '@/types'
import { listRelayGateways, type RelayGateway } from '@/api/relay'
import { useFeaturesStore } from '@/stores/features'
import { showOverlayModal } from '@/composables/useOverlayModal'
import { useModalA11y } from '@/composables/useModalA11y'

const props = defineProps<{
  visible: boolean
  editingCluster: Cluster | null
  groupOptions: string[]
}>()

const emit = defineEmits<{
  close: []
  saved: []
}>()

const router = useRouter()

const submitting = ref(false)
const showNewGroupInput = ref(false)
const newGroupName = ref('')
const newGroupError = ref('')
const newGroupInputRef = ref<HTMLInputElement | null>(null)
/** Holds a newly created group name that isn't in groupOptions yet */
const pendingGroupName = ref('')
/** Combined options: prop groupOptions + any newly created group */
const allGroupOptions = computed(() => {
  const base = [...props.groupOptions]
  // Remove empty string (represented by dedicated "未分组" option)
  const filtered = base.filter((g) => g !== '')
  if (pendingGroupName.value && !filtered.includes(pendingGroupName.value)) {
    filtered.push(pendingGroupName.value)
  }
  return filtered
})
const NAME_PATTERN = /^[a-z0-9]([a-z0-9-]*[a-z0-9])?$/

const form = reactive({
  name: '',
  display_name: '',
  group_name: '',
  description: '',
  status: '1' as string | number,
  admin_key: '',
  region_code: '',
})

/** 表单字段序列化（快照对比用，含新建分组暂存） */
function formSnapshot(): string {
  return JSON.stringify([
    form.name,
    form.display_name,
    form.group_name,
    form.description,
    String(form.status),
    form.admin_key,
    form.region_code,
    pendingGroupName.value,
  ])
}

const initialFormSnapshot = ref('')
/** 表单相对打开时是否有未保存修改 */
const isDirty = computed(() => formSnapshot() !== initialFormSnapshot.value)

const regionOptions = ref<RelayGateway[]>([])
/** 区域下拉加载失败（cluster-ux-close-loop B6.3）：显式提示，不静默吞错 */
const regionLoadError = ref(false)
const featuresStore = useFeaturesStore()
watchEffect(() => {
  if (props.visible && regionOptions.value.length === 0) {
    // 延迟到微任务：api mock 缺 get 时同步抛错也能被 catch 吞掉，不阻塞表单
    Promise.resolve()
      .then(() => listRelayGateways())
      .then((res) => {
        regionOptions.value = res.data
      })
      .catch(() => {
        // 中继未开启时区域接口本就不可用，不算加载失败（避免误导性告警）
        regionLoadError.value = featuresStore.features.relay_gateway === true
      })
  }
})

const formErrors = reactive({
  name: '',
  display_name: '',
})

function initForm(cluster: Cluster | null) {
  if (cluster) {
    form.name = cluster.name
    form.display_name = cluster.display_name || ''
    form.group_name = cluster.group_name || ''
    form.description = cluster.description || ''
    form.status = String(cluster.status)
    form.region_code = cluster.region_code || ''
    // 后端响应已不回传 admin_key（脱敏）；留空提交 = update exclude_unset 保持原值
    form.admin_key = ''
  } else {
    form.name = ''
    form.display_name = ''
    form.group_name = ''
    form.description = ''
    form.status = '1'
    form.admin_key = ''
    form.region_code = ''
  }
  formErrors.name = ''
  formErrors.display_name = ''
  showNewGroupInput.value = false
  newGroupError.value = ''
  pendingGroupName.value = ''
  // 误关保护基线（cluster-ux-close-loop B6.1）：表单初始化完成即记录快照
  initialFormSnapshot.value = formSnapshot()
}

// Use watch to reactively init form when visible + editingCluster change.
// watch（非 watchEffect）：回调体不做依赖追踪——initForm 里的 formSnapshot() 读取
// 若被追踪会让 effect 依赖全部表单字段，打字即重置表单（2026-10 B6 实测踩坑）。
watch(
  [() => props.visible, () => props.editingCluster],
  ([visible]) => {
    if (visible) {
      initForm(props.editingCluster)
    }
  },
  { immediate: true },
)

function onGroupChange() {
  if (form.group_name === '__new__') {
    showNewGroupInput.value = true
    newGroupName.value = ''
    newGroupError.value = ''
    pendingGroupName.value = ''
    nextTick(() => newGroupInputRef.value?.focus())
  } else {
    showNewGroupInput.value = false
    newGroupError.value = ''
    pendingGroupName.value = ''
  }
}

function addNewGroup() {
  const name = newGroupName.value.trim()
  if (!name) {
    newGroupError.value = '请输入分组名称'
    newGroupInputRef.value?.focus()
    return
  }
  newGroupError.value = ''
  pendingGroupName.value = name
  form.group_name = name
  newGroupName.value = ''
  showNewGroupInput.value = false
}

function validateName(): boolean {
  if (!form.name) {
    formErrors.name = '请输入集群名称'
    return false
  }
  if (!NAME_PATTERN.test(form.name)) {
    formErrors.name = '集群名称只能包含小写字母、数字和中划线，中划线不能在首尾'
    return false
  }
  formErrors.name = ''
  return true
}

/** 弹窗可访问性（modal-a11y-shell）：Esc 只关最上层 + 焦点进/出 */
const dialogEl = ref<HTMLElement | null>(null)
useModalA11y(() => props.visible, handleCancel, dialogEl)

function handleCancel() {
  if (!isDirty.value) {
    emit('close')
    return
  }
  // 误关保护（cluster-ux-close-loop B6.1）：有未保存修改时经确认弹窗放弃
  showOverlayModal({
    title: '更改尚未保存，确定放弃？',
    content: '关闭后未保存的修改将丢失。',
    okText: '放弃修改',
    cancelText: '继续编辑',
    onOk: () => {
      emit('close')
    },
  })
}

/**
 * 成功挂接/变更区域后的引导：绑定区域只改平台路由 + 刷新路由快照，
 * 不会自动更新网关机上的节点白名单（edge_targets.conf）；未下发前该区域
 * 节点经网关访问一律 403，发布/节点任务会失败。
 */
function showRegionGuide(regionCode: string) {
  const region = regionOptions.value.find((r) => r.code === regionCode)
  const label = region ? `${region.name}（${region.code}）` : regionCode
  showOverlayModal({
    title: '需下发网关配置',
    content: h('div', null, [
      h('p', null, `已挂接区域「${label}」。`),
      h(
        'p',
        null,
        '绑定区域只改变平台路由，不会自动更新网关机上的节点白名单；未下发前该区域节点访问会返回 403，发布、节点任务等会失败。',
      ),
      h('p', { style: 'color: var(--muted); font-size: 12px' }, '请到「中继区域管理」对该区域执行一次「下发配置」。'),
      h(
        'p',
        { style: 'color: var(--muted); font-size: 12px' },
        '下发完成后，请回到集群卡片执行『连接测试』确认节点可达。',
      ),
    ]),
    okText: '去下发配置',
    cancelText: '稍后',
    onOk: () => {
      void router.push('/relay-gateways')
    },
  })
}

async function handleSubmit() {
  if (!validateName()) return
  if (!form.display_name) {
    formErrors.display_name = '请输入显示名称'
    return
  }
  // 改名二次确认（cluster-name-editable D2）：仅编辑且名称相对原值变化时出现
  if (props.editingCluster && form.name !== props.editingCluster.name) {
    const oldName = props.editingCluster.name
    const newName = form.name
    showOverlayModal({
      title: '确认修改集群名称？',
      content: h('div', null, [
        h('p', null, `名称将由「${oldName}」改为「${newName}」。`),
        h(
          'p',
          null,
          '集群名称是技术标识：审计日志与历史发布记录中已存在的旧名称不会回溯；按旧名称引用该集群的外部脚本、文档或书签将失效。',
        ),
        h('p', { style: 'color: var(--muted); font-size: 12px' }, '仅想调整展示名称时，改『显示名称』即可。'),
      ]),
      okText: '确认修改',
      cancelText: '取消',
      onOk: () => {
        void doSubmit()
      },
    })
    return
  }
  await doSubmit()
}

/** 实际提交（POST/PUT）：确认弹窗放行后调用 */
async function doSubmit() {
  submitting.value = true
  try {
    const data = {
      name: form.name,
      display_name: form.display_name,
      description: form.description,
      group_name: form.group_name === '__new__' ? '' : form.group_name || '',
      status: form.status === '1' ? 1 : 0,
      admin_key: form.admin_key || undefined,
      // 区域：仅选择时提交（空 = 直连；编辑时显式提交 null 才能清除挂接）
      region_code: props.editingCluster ? form.region_code || null : form.region_code || undefined,
    }
    if (props.editingCluster) {
      await api.put(`/clusters/${props.editingCluster.id}`, data)
      message.success('集群已更新')
    } else {
      await api.post('/clusters', data)
      message.success('集群已创建')
    }
    // 区域新挂或换绑（值确实变化且非空）→ 保存成功后引导下发网关配置
    const regionChanged = !!form.region_code && form.region_code !== (props.editingCluster?.region_code || '')
    emit('saved')
    emit('close')
    if (regionChanged) showRegionGuide(form.region_code)
  } catch (error: any) {
    message.error(error.response?.data?.detail || '操作失败')
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.form-group {
  margin-bottom: 16px;
}
.form-label {
  display: block;
  margin-bottom: 4px;
  font-size: 13px;
  font-weight: 500;
  color: var(--fg);
}
.form-input {
  width: 100%;
  padding: 6px 12px;
  font-size: 14px;
  color: var(--fg);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  outline: none;
  box-sizing: border-box;
}
.form-input:hover {
  border-color: var(--accent);
}
.form-input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-bg);
}
.form-input.has-error {
  border-color: #ff4d4f;
}
.form-input.has-error:focus {
  box-shadow: 0 0 0 3px oklch(56% 0.28 27 / 12%);
}
textarea.form-input {
  resize: vertical;
  min-height: 60px;
}
.form-error {
  display: block;
  margin-top: 2px;
  font-size: 12px;
  color: #ff4d4f;
}
.form-hint {
  display: block;
  margin-top: 2px;
  font-size: 12px;
  color: var(--muted);
}
select.form-input {
  cursor: pointer;
}
/* 编辑态 Admin Key 与状态同行（modal-scroll-redesign ②）；新建态 Admin Key 独占整行 */
.form-row--single {
  grid-template-columns: 1fr;
}
</style>
