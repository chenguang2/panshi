<template>
  <a-drawer
    v-model:open="visible"
    :title="`配置插件 - ${pluginInfo?.name || editingPlugin?.plugin_name || ''}`"
    width="560"
    :closable="true"
    @close="handleClose"
  >
    <template #extra>
      <label class="toggle" v-if="hasFormFields"
        ><input type="checkbox" :checked="isJsonMode" @change="isJsonMode = !isJsonMode" /><span
          class="toggle-slider"
        ></span
      ></label>
    </template>

    <!-- JSON 模式 -->
    <div v-if="isJsonMode" class="json-editor">
      <JsonEditorVue
        v-model="jsonEditorValue"
        v-model:mode="jsonEditorMode"
        :navigation-bar="false"
        :status-bar="false"
        class="json-editor-component"
      />
      <div v-if="jsonError" class="json-error">{{ jsonError }}</div>
    </div>

    <!-- 表单模式 -->
    <div v-else class="form-editor">
      <a-form layout="vertical" class="form-editor-fields">
        <template v-for="(schema, key) in visibleSchemaFields" :key="key">
          <!-- select 类型：根据 schema.component 标记渲染下拉选择 -->
          <template v-if="schema.component === 'select'">
            <div :id="fieldAnchorId(key)" class="field-block" data-anchor="1">
              <div class="field-block-header">
                <span class="field-block-title">{{ key }}</span>
                <span v-if="schema.description" class="field-block-desc">{{ schema.description }}</span>
              </div>
              <a-select
                v-model:value="formData[key]"
                :placeholder="schema.description || `请选择 ${key}`"
                :allow-clear="true"
                class="field-input"
              >
                <a-select-option v-for="opt in upstreamOptions" :key="opt.value" :value="opt.value">
                  {{ opt.label }}
                </a-select-option>
              </a-select>
              <div v-if="schema.examples?.length" class="field-example">
                示例：{{ formatExample(schema.examples[0]) }}
              </div>
              <div v-if="schema.hints" class="field-hints">
                <InfoCircleOutlined class="hint-icon" />
                {{ schema.hints }}
              </div>
            </div>
          </template>

          <!-- object 类型：检测是否为 headers 字段 -->
          <template v-else-if="getFieldType(schema) === 'object' && isHeadersField(schema)">
            <div class="field-block headers-accordion">
              <!-- headers 标签 -->
              <div class="field-block-header">
                <span class="field-block-title">{{ key }}</span>
                <span v-if="schema.description" class="field-block-desc">{{ schema.description }}</span>
              </div>

              <!-- Set Section -->
              <div class="accordion-item">
                <div
                  class="accordion-header set"
                  :class="{ expanded: accordionExpanded.set }"
                  @click="toggleAccordion('set')"
                >
                  <DownOutlined v-if="accordionExpanded.set" />
                  <RightOutlined v-else />
                  <span>Set - 设置 Header</span>
                  <span class="count-badge">({{ headersData.set.filter((h) => h.key).length }})</span>
                </div>
                <div v-if="accordionExpanded.set" class="accordion-content">
                  <div v-for="(item, idx) in headersData.set" :key="item.id" class="kv-row">
                    <a-input v-model:value="item.key" placeholder="Header 名称" class="key-input" />
                    <a-input v-model:value="item.value" placeholder="值" class="value-input" />
                    <DeleteOutlined class="delete-btn" @click="removeRow('set', idx)" />
                  </div>
                  <a-button type="link" @click="addRow('set')" class="add-row-btn">+ 添加一行</a-button>
                </div>
              </div>

              <!-- Add Section -->
              <div class="accordion-item">
                <div
                  class="accordion-header add"
                  :class="{ expanded: accordionExpanded.add }"
                  @click="toggleAccordion('add')"
                >
                  <DownOutlined v-if="accordionExpanded.add" />
                  <RightOutlined v-else />
                  <span>Add - 追加 Header</span>
                  <span class="count-badge">({{ headersData.add.filter((h) => h.key).length }})</span>
                </div>
                <div v-if="accordionExpanded.add" class="accordion-content">
                  <div v-for="(item, idx) in headersData.add" :key="item.id" class="kv-row">
                    <a-input v-model:value="item.key" placeholder="Header 名称" class="key-input" />
                    <a-input v-model:value="item.value" placeholder="值" class="value-input" />
                    <DeleteOutlined class="delete-btn" @click="removeRow('add', idx)" />
                  </div>
                  <a-button type="link" @click="addRow('add')" class="add-row-btn">+ 添加一行</a-button>
                </div>
              </div>

              <!-- Remove Section（仅 proxy-rewrite 有，response-rewrite 无） -->
              <div v-if="schema.properties?.remove" class="accordion-item">
                <div
                  class="accordion-header remove"
                  :class="{ expanded: accordionExpanded.remove }"
                  @click="toggleAccordion('remove')"
                >
                  <DownOutlined v-if="accordionExpanded.remove" />
                  <RightOutlined v-else />
                  <span>Remove - 删除 Header</span>
                  <span class="count-badge">({{ headersData.remove.filter((h) => h.key).length }})</span>
                </div>
                <div v-if="accordionExpanded.remove" class="accordion-content remove-content">
                  <div v-for="(item, idx) in headersData.remove" :key="item.id" class="kv-row remove-row">
                    <a-input v-model:value="item.key" placeholder="Header 名称" class="key-only-input" />
                    <DeleteOutlined class="delete-btn" @click="removeRow('remove', idx)" />
                  </div>
                  <a-button type="link" @click="addRow('remove')" class="add-row-btn">+ 添加一项</a-button>
                </div>
              </div>
              <div v-if="schema.examples?.length" class="field-example" style="margin-top: 8px">
                <template v-if="isComplexExample(schema.examples[0])">
                  <a-button size="small" type="link" @click="toggleExample(key)">
                    {{ expandedExamples[key] === false ? '展开' : '收起' }} 示例
                  </a-button>
                  <JsonEditorVue
                    v-if="expandedExamples[key] !== false"
                    :model-value="schema.examples[0]"
                    :mode="textMode"
                    read-only
                    :navigation-bar="false"
                    :status-bar="false"
                    class="json-example-viewer"
                  />
                </template>
                <template v-else> 示例：{{ formatExample(schema.examples[0]) }} </template>
              </div>
              <div v-if="schema.hints" class="field-hints">
                <InfoCircleOutlined class="hint-icon" />
                {{ schema.hints }}
              </div>
            </div>
          </template>

          <!-- string 类型 -->
          <template v-else-if="getFieldType(schema) === 'string'">
            <div :id="fieldAnchorId(key)" class="field-block" data-anchor="1">
              <div class="field-block-header">
                <span class="field-block-title">{{ key }}</span>
                <span v-if="schema.description" class="field-block-desc">{{ schema.description }}</span>
              </div>
              <a-input
                v-model:value="formData[key]"
                :placeholder="schema.description || `请输入 ${key}`"
                class="field-input"
              />
              <div v-if="schema.examples?.length" class="field-example">
                <template v-if="isComplexExample(schema.examples[0])">
                  <a-button size="small" type="link" @click="toggleExample(key)">
                    {{ expandedExamples[key] === false ? '展开' : '收起' }} 示例
                  </a-button>
                  <JsonEditorVue
                    v-if="expandedExamples[key] !== false"
                    :model-value="schema.examples[0]"
                    :mode="textMode"
                    read-only
                    :navigation-bar="false"
                    :status-bar="false"
                    class="json-example-viewer"
                  />
                </template>
                <template v-else> 示例：{{ formatExample(schema.examples[0]) }} </template>
              </div>
              <div v-if="schema.hints" class="field-hints">
                <InfoCircleOutlined class="hint-icon" />
                {{ schema.hints }}
              </div>
            </div>
          </template>

          <!-- number 类型 -->
          <template v-else-if="getFieldType(schema) === 'number'">
            <div :id="fieldAnchorId(key)" class="field-block" data-anchor="1">
              <div class="field-block-header">
                <span class="field-block-title">{{ key }}</span>
                <span v-if="schema.description" class="field-block-desc">{{ schema.description }}</span>
              </div>
              <a-input-number v-model:value="formData[key]" style="width: 100%" class="field-input" />
              <div v-if="schema.examples?.length" class="field-example">示例：{{ schema.examples[0] }}</div>
              <div v-if="schema.hints" class="field-hints">
                <InfoCircleOutlined class="hint-icon" />
                {{ schema.hints }}
              </div>
            </div>
          </template>

          <!-- boolean 类型 -->
          <template v-else-if="getFieldType(schema) === 'boolean'">
            <div :id="fieldAnchorId(key)" class="field-block" data-anchor="1">
              <div class="field-block-header">
                <span class="field-block-title">{{ key }}</span>
                <span v-if="schema.description" class="field-block-desc">{{ schema.description }}</span>
              </div>
              <label class="toggle field-input"
                ><input type="checkbox" :checked="formData[key]" @change="formData[key] = !formData[key]" /><span
                  class="toggle-slider"
                ></span
              ></label>
              <div v-if="schema.examples?.length" class="field-example">示例：{{ schema.examples[0] }}</div>
              <div v-if="schema.hints" class="field-hints">
                <InfoCircleOutlined class="hint-icon" />
                {{ schema.hints }}
              </div>
            </div>
          </template>

          <!-- traffic_split 的 splits 卡片编辑器 -->
          <template v-else-if="key === 'splits'">
            <div :id="fieldAnchorId(key)" class="field-block" data-anchor="1">
              <div class="field-block-header">
                <span class="field-block-title">分发策略列表</span>
                <span v-if="schema.description" class="field-block-desc">{{ schema.description }}</span>
              </div>

              <div v-for="(split, si) in splitsData" :key="si" class="split-card">
                <div class="split-card-header">
                  <span class="split-card-title">策略 #{{ si + 1 }}</span>
                  <div class="split-card-actions">
                    <template v-if="split._exprRaw">
                      <a-tag color="orange">条件表达式 (JSON)</a-tag>
                    </template>
                    <a-button type="link" size="small" @click="toggleExprMode(si)">{{
                      split._exprRaw ? '切换表单' : '切换JSON'
                    }}</a-button>
                    <DeleteOutlined class="delete-btn" @click="removeSplit(si)" />
                  </div>
                </div>

                <!-- 匹配条件 -->
                <div class="split-section">
                  <div class="section-title">匹配条件</div>
                  <template v-if="split._exprRaw">
                    <a-textarea
                      v-model:value="split._exprRaw"
                      :rows="2"
                      placeholder='[["key", "op", "value"]]'
                      style="font-family: monospace"
                      @change="syncSplitExprRaw(si)"
                    />
                    <div v-if="split._exprError" class="field-error">{{ split._exprError }}</div>
                  </template>
                  <template v-else>
                    <div v-for="(cond, ci) in split.ups_expr" :key="ci" class="condition-row">
                      <a-input v-model:value="cond[0]" placeholder="字段名" class="cond-key" size="small" />
                      <a-select v-model:value="cond[1]" class="cond-op" size="small">
                        <a-select-option value="==">==</a-select-option>
                        <a-select-option value="!=">!=</a-select-option>
                        <a-select-option value=">">></a-select-option>
                        <a-select-option :value="'<'">&lt;</a-select-option>
                        <a-select-option value="~~">~~ (正则)</a-select-option>
                        <a-select-option value="~*">~* (正则忽略大小写)</a-select-option>
                        <a-select-option value="IN">IN</a-select-option>
                        <a-select-option value="NOT IN">NOT IN</a-select-option>
                      </a-select>
                      <a-input v-model:value="cond[2]" placeholder="值" class="cond-val" size="small" />
                      <DeleteOutlined class="delete-btn" @click="removeCondition(si, ci)" />
                    </div>
                    <a-button type="link" size="small" @click="addCondition(si)" class="add-row-btn"
                      >+ 添加条件</a-button
                    >
                  </template>
                </div>

                <!-- 上游分发目标 -->
                <div class="split-section">
                  <div class="section-title">上游分发目标</div>
                  <div v-for="(up, ui) in split.upstreams" :key="ui" class="upstream-row">
                    <a-select
                      v-model:value="up.upstream_id"
                      placeholder="选择上游（留空=当前路由上游）"
                      :allow-clear="true"
                      class="upstream-select"
                      size="small"
                    >
                      <a-select-option v-for="opt in upstreamOptions" :key="opt.value" :value="opt.value">
                        {{ opt.label }}
                      </a-select-option>
                    </a-select>
                    <a-input-number
                      v-model:value="up.weight"
                      :min="1"
                      placeholder="权重"
                      class="weight-input"
                      size="small"
                    />
                    <span class="weight-label">权重</span>
                    <DeleteOutlined class="delete-btn" @click="removeUpstream(si, ui)" />
                  </div>
                  <a-button type="link" size="small" @click="addUpstream(si)" class="add-row-btn"
                    >+ 添加上游目标</a-button
                  >
                </div>
              </div>

              <a-button type="dashed" block @click="addSplit" class="add-split-btn">
                <PlusOutlined /> 添加分发策略
              </a-button>

              <div class="split-example-section">
                <a-button type="link" size="small" @click="expandedSplitExample = !expandedSplitExample">
                  {{ expandedSplitExample ? '收起' : '展开' }} 配置示例
                </a-button>
                <JsonEditorVue
                  v-if="expandedSplitExample"
                  :model-value="splitExampleData"
                  :mode="textMode"
                  read-only
                  :navigation-bar="false"
                  :status-bar="false"
                  class="json-example-viewer"
                />
              </div>

              <div v-if="schema.hints" class="field-hints" style="margin-top: 8px">
                <InfoCircleOutlined class="hint-icon" />
                {{ schema.hints }}
              </div>
            </div>
          </template>

          <!-- array 类型 -->
          <template v-else-if="getFieldType(schema) === 'array'">
            <div :id="fieldAnchorId(key)" class="field-block" data-anchor="1">
              <div class="field-block-header">
                <span class="field-block-title">{{ key }}</span>
                <span v-if="schema.description" class="field-block-desc">{{ schema.description }}</span>
              </div>
              <a-textarea
                v-model:value="formData[key]"
                :rows="2"
                :placeholder="schema.description || '逗号分隔或 JSON 数组'"
                class="field-input"
              />
              <div v-if="schema.examples?.length" class="field-example">
                <template v-if="isComplexExample(schema.examples[0])">
                  <a-button size="small" type="link" @click="toggleExample(key)">
                    {{ expandedExamples[key] === false ? '展开' : '收起' }} 示例
                  </a-button>
                  <JsonEditorVue
                    v-if="expandedExamples[key] !== false"
                    :model-value="schema.examples[0]"
                    :mode="textMode"
                    read-only
                    :navigation-bar="false"
                    :status-bar="false"
                    class="json-example-viewer"
                  />
                </template>
                <template v-else> 示例：{{ formatExample(schema.examples[0]) }} </template>
              </div>
              <div v-if="schema.hints" class="field-hints">
                <InfoCircleOutlined class="hint-icon" />
                {{ schema.hints }}
              </div>
            </div>
          </template>

          <!-- enum 类型 -->
          <template v-else-if="getFieldType(schema) === 'enum'">
            <div :id="fieldAnchorId(key)" class="field-block" data-anchor="1">
              <div class="field-block-header">
                <span class="field-block-title">{{ key }}</span>
                <span v-if="schema.description" class="field-block-desc">{{ schema.description }}</span>
              </div>
              <a-select v-model:value="formData[key]" placeholder="选择" class="field-input">
                <a-select-option v-for="opt in schema.enum" :key="opt" :value="opt">
                  {{ opt === '' ? '保持原样' : opt }}
                </a-select-option>
              </a-select>
              <div v-if="schema.examples?.length" class="field-example">可选值：{{ schema.examples[0] }}</div>
              <div v-if="schema.hints" class="field-hints">
                <InfoCircleOutlined class="hint-icon" />
                {{ schema.hints }}
              </div>
            </div>
          </template>

          <!-- object 类型（无嵌套 properties 的简单对象） -->
          <template v-else-if="getFieldType(schema) === 'object'">
            <div :id="fieldAnchorId(key)" class="field-block" data-anchor="1">
              <div class="field-block-header">
                <span class="field-block-title">{{ key }}</span>
                <span v-if="schema.description" class="field-block-desc">{{ schema.description }}</span>
              </div>
              <a-textarea
                v-model:value="formData[key]"
                :rows="4"
                :placeholder="'请输入 JSON 配置'"
                style="font-family: monospace"
              />
              <div v-if="schema.examples?.length" class="field-example">
                <template v-if="isComplexExample(schema.examples[0])">
                  <a-button size="small" type="link" @click="toggleExample(key)">
                    {{ expandedExamples[key] === false ? '展开' : '收起' }} 示例
                  </a-button>
                  <JsonEditorVue
                    v-if="expandedExamples[key] !== false"
                    :model-value="schema.examples[0]"
                    :mode="textMode"
                    read-only
                    :navigation-bar="false"
                    :status-bar="false"
                    class="json-example-viewer"
                  />
                </template>
                <template v-else> 示例：{{ formatExample(schema.examples[0]) }} </template>
              </div>
              <div v-if="schema.hints" class="field-hints">
                <InfoCircleOutlined class="hint-icon" />
                {{ schema.hints }}
              </div>
            </div>
          </template>
        </template>
      </a-form>
      <FormToc :items="formTocItems" />
    </div>

    <template #footer>
      <a-space>
        <a-button @click="handleClose">取消</a-button>
        <a-button type="primary" @click="handleSave">保存</a-button>
      </a-space>
    </template>
  </a-drawer>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch } from 'vue'
import { InfoCircleOutlined, DownOutlined, RightOutlined, DeleteOutlined, PlusOutlined } from '@ant-design/icons-vue'
import type { Plugin, RoutePlugin } from '@/types'
import JsonEditorVue from 'json-editor-vue'
import { Mode } from 'vanilla-jsoneditor'
import { usePluginConfigSync } from '@/composables/usePluginConfigSync'

const textMode = Mode.text

const expandedSplitExample = ref(false)

const splitExampleData = [
  {
    ups_expr: [['arg_dc', '==', '1']],
    upstreams: [{ upstream_id: 'ups_test1' }],
  },
  {
    ups_expr: [['arg_dc', '==', '2']],
    upstreams: [{ upstream_id: 'ups_test2' }],
  },
  {
    ups_expr: [['arg_dc', '==', '12']],
    upstreams: [{ upstream_id: 'ups_test1', weight: 1 }, { upstream_id: 'ups_test2', weight: 2 }, { weight: 3 }],
  },
]

interface UpstreamOption {
  label: string
  value: string
}

const props = defineProps<{
  open: boolean
  plugin: RoutePlugin | null
  pluginInfo: Partial<Plugin> | null
  upstreams?: UpstreamOption[]
}>()

const emit = defineEmits<{
  'update:open': [val: boolean]
  save: [config: string]
}>()

const visible = computed({
  get: () => props.open,
  set: (val) => emit('update:open', val),
})

const editingPlugin = computed(() => props.plugin)
const currentSchema = computed(() => props.pluginInfo?.schema || {})

const upstreamOptions = computed(() => props.upstreams || [])

// ── traffic_split 卡片编辑器 ──────────────────────────────
interface SplitItem {
  ups_expr: string[][]
  upstreams: { upstream_id?: string; weight?: number }[]
  _exprRaw?: string
  _exprError?: string
}

const splitsData = ref<SplitItem[]>([])

const initSplitsData = () => {
  const raw = formData.value.splits
  if (!raw) {
    splitsData.value = []
    return
  }
  try {
    const parsed = JSON.parse(typeof raw === 'string' ? raw : '[]')
    if (Array.isArray(parsed)) {
      splitsData.value = parsed.map((s: any) => ({
        ups_expr: Array.isArray(s.ups_expr) ? s.ups_expr.map((c: any) => [...c]) : [],
        upstreams: Array.isArray(s.upstreams)
          ? s.upstreams.map((u: any) => ({ upstream_id: u.upstream_id, weight: u.weight }))
          : [],
        _exprRaw: undefined,
        _exprError: undefined,
      }))
    }
  } catch {
    splitsData.value = []
  }
}

const syncSplitsToForm = () => {
  const cleaned = splitsData.value
    .map((s) => {
      const item: any = {}
      // ups_expr: 如果使用 raw JSON 模式
      if (s._exprRaw) {
        try {
          item.ups_expr = JSON.parse(s._exprRaw)
        } catch {
          item.ups_expr = s.ups_expr
        }
      } else {
        item.ups_expr = s.ups_expr
          .filter((c) => c[0] || c[2])
          .map((c) => {
            const val = c[2]
            let typedVal: any = val
            // 空值不处理
            if (val === '' || val === undefined || val === null) {
              typedVal = val
            }
            // 用引号包裹的字符串 → 去除引号，保留为字符串
            else if (/^".*"$/.test(val) || /^'.*'$/.test(val)) {
              typedVal = val.slice(1, -1)
            }
            // 纯数字 → 转为 number
            else if (/^-?\d+$/.test(val)) {
              typedVal = Number(val)
            }
            // 浮点数 → 转为 number
            else if (/^-?\d+\.\d+$/.test(val)) {
              typedVal = Number(val)
            }
            // 其他 → 保持字符串
            return [c[0], c[1], typedVal]
          })
      }
      // upstreams
      const us = s.upstreams.filter((u) => u.upstream_id || u.weight)
      if (us.length > 0) {
        item.upstreams = us.map((u) => {
          const entry: any = {}
          if (u.upstream_id) entry.upstream_id = u.upstream_id
          if (u.weight && u.weight > 0) entry.weight = u.weight
          return entry
        })
      }
      // 跳过空策略
      const hasExpr =
        Array.isArray(item.ups_expr) && item.ups_expr.length > 0 && item.ups_expr.some((c: any) => c[0] || c[2])
      const hasUpstreams = Array.isArray(item.upstreams) && item.upstreams.length > 0
      if (!hasExpr && !hasUpstreams) return null
      if (!hasExpr) delete item.ups_expr
      if (!hasUpstreams) delete item.upstreams
      return item
    })
    .filter(Boolean)

  formData.value.splits = cleaned.length > 0 ? JSON.stringify(cleaned) : ''
}

const addSplit = () => {
  splitsData.value.push({ ups_expr: [], upstreams: [] })
  syncSplitsToForm()
}

const removeSplit = (idx: number) => {
  splitsData.value.splice(idx, 1)
  syncSplitsToForm()
}

const addCondition = (si: number) => {
  splitsData.value[si].ups_expr.push(['', '==', ''])
  syncSplitsToForm()
}

const removeCondition = (si: number, ci: number) => {
  splitsData.value[si].ups_expr.splice(ci, 1)
  syncSplitsToForm()
}

const toggleExprMode = (si: number) => {
  const split = splitsData.value[si]
  if (split._exprRaw) {
    // 切回表单: 解析 JSON
    try {
      const parsed = JSON.parse(split._exprRaw)
      if (Array.isArray(parsed)) {
        split.ups_expr = parsed.map((c: any) => [...c])
      }
      split._exprRaw = undefined
      split._exprError = undefined
    } catch {
      split._exprError = 'JSON 格式错误，无法切换'
      return
    }
  } else {
    // 切到 JSON: 序列化当前条件
    split._exprRaw = JSON.stringify(split.ups_expr.filter((c) => c[0] || c[2]))
    split._exprError = undefined
  }
  syncSplitsToForm()
}

const syncSplitExprRaw = (si: number) => {
  const raw = splitsData.value[si]._exprRaw || ''
  try {
    JSON.parse(raw)
    splitsData.value[si]._exprError = undefined
  } catch {
    splitsData.value[si]._exprError = 'JSON 格式错误'
  }
  syncSplitsToForm()
}

const addUpstream = (si: number) => {
  splitsData.value[si].upstreams.push({ upstream_id: undefined, weight: undefined })
  syncSplitsToForm()
}

const removeUpstream = (si: number, ui: number) => {
  splitsData.value[si].upstreams.splice(ui, 1)
  syncSplitsToForm()
}
// ── 监听 splits 数据变化自动同步 ──
watch(
  splitsData,
  () => {
    syncSplitsToForm()
  },
  { deep: true },
)

const hasFormFields = computed(() => Object.keys(currentSchema.value).length > 0)

// 长表单锚点 TOC（frontend-power-features 批次③ / G13）：字段块锚点 + 右侧目录（阈值组件内判）
import FormToc from './FormToc.vue'
const fieldAnchorId = (key: string): string => `form-sec-${String(key).replace(/[^a-zA-Z0-9\u4e00-\u9fa5]/g, '-')}`
const formTocItems = computed(() =>
  Object.keys(visibleSchemaFields.value).map((k) => ({ id: fieldAnchorId(k), title: k })),
)

const visibleSchemaFields = computed(() => {
  const result: Record<string, any> = {}
  for (const [key, schema] of Object.entries(currentSchema.value)) {
    if (key === 'redis_conf' && formData.value.policy !== 'redis') continue
    result[key] = schema
  }
  return result
})

const isJsonMode = ref(false)
const { jsonConfig, jsonError, jsonEditorValue } = usePluginConfigSync()
const jsonEditorMode = ref<Mode>(Mode.text)

const formData = ref<Record<string, any>>({})

// Headers 手风琴数据
interface HeaderItem {
  id: number
  key: string
  value?: string
}

const accordionExpanded = reactive({
  set: true,
  add: false,
  remove: false,
})

const headersData = reactive<{
  set: HeaderItem[]
  add: HeaderItem[]
  remove: HeaderItem[]
}>({
  set: [],
  add: [],
  remove: [],
})

// 检测是否为 headers 字段（proxy-rewrite 或 response-rewrite）
const isHeadersField = (schema: any): boolean => {
  if (!schema.properties) return false
  const keys = Object.keys(schema.properties)
  // response-rewrite: headers 只有 set，add 在 add_headers 字段
  // proxy-rewrite: headers 有 set + add + remove
  return keys.includes('set') || keys.includes('add') || keys.includes('remove')
}

// 切换手风琴展开状态
const toggleAccordion = (section: 'set' | 'add' | 'remove') => {
  accordionExpanded[section] = !accordionExpanded[section]
}

// 添加行
const addRow = (section: 'set' | 'add' | 'remove') => {
  const id = Date.now()
  if (section === 'remove') {
    headersData[section].push({ id, key: '' })
  } else {
    headersData[section].push({ id, key: '', value: '' })
  }
}

// 删除行
const removeRow = (section: 'set' | 'add' | 'remove', index: number) => {
  if (headersData[section].length > 0) {
    headersData[section].splice(index, 1)
  }
}

// 序列化 headers 数据
const serializeHeaders = (): Record<string, any> => {
  const result: Record<string, any> = {}

  const setEntries = headersData.set.filter((h) => h.key && h.value)
  if (setEntries.length > 0) {
    result.set = {}
    setEntries.forEach((h) => {
      result.set[h.key] = h.value || ''
    })
  }

  const addEntries = headersData.add.filter((h) => h.key && h.value)
  if (addEntries.length > 0) {
    result.add = {}
    addEntries.forEach((h) => {
      result.add[h.key] = h.value || ''
    })
  }

  const removeEntries = headersData.remove.filter((h) => h.key)
  if (removeEntries.length > 0) {
    result.remove = removeEntries.map((h) => h.key)
  }

  return result
}

// 反序列化 headers 数据
const deserializeHeaders = (json: Record<string, any>) => {
  headersData.set = []
  headersData.add = []
  headersData.remove = []
  let id = Date.now()

  if (json.set) {
    Object.entries(json.set).forEach(([key, value]) => {
      headersData.set.push({ id: id++, key, value: String(value) })
    })
  }
  if (headersData.set.length === 0) {
    headersData.set.push({ id: id++, key: '', value: '' })
  }

  if (json.add) {
    Object.entries(json.add).forEach(([key, value]) => {
      headersData.add.push({ id: id++, key, value: String(value) })
    })
  }
  if (headersData.add.length === 0) {
    headersData.add.push({ id: id++, key: '', value: '' })
  }

  if (json.remove) {
    json.remove.forEach((key: string) => {
      headersData.remove.push({ id: id++, key })
    })
  }
  if (headersData.remove.length === 0) {
    headersData.remove.push({ id: id++, key: '' })
  }
}

// 简单 KV 编辑器（用于无嵌套 properties 的 headers 对象）
interface KvItem {
  id: number
  key: string
  value: string
}
const simpleKvData = ref<KvItem[]>([{ id: 1, key: '', value: '' }])

const getFieldType = (schema: any): string => {
  if (schema.enum) return 'enum'
  if (schema.type === 'integer') return 'number'
  if (schema.type) return schema.type
  return 'string'
}

// 格式化示例值显示
const formatExample = (example: any): string => {
  if (typeof example === 'object') {
    return JSON.stringify(example, null, 2)
  }
  if (Array.isArray(example)) {
    return JSON.stringify(example, null, 2)
  }
  return String(example)
}

const isComplexExample = (example: any): boolean => {
  return typeof example === 'object' || Array.isArray(example)
}

// 示例展开状态
const expandedExamples = reactive<Record<string, boolean>>({})

const toggleExample = (fieldKey: string) => {
  expandedExamples[fieldKey] = !expandedExamples[fieldKey]
}

// 从 JSON 解析到表单数据
const parseConfig = (configStr: string) => {
  try {
    const config = JSON.parse(configStr || '{}')

    // 处理 headers 特殊字段
    let initialSimpleHeaders: Record<string, any> | null = null
    if (config.headers) {
      // 简单 KV（无 set/add/remove 嵌套）
      const headerSchema = currentSchema.value.headers
      if (
        !headerSchema?.properties ||
        !Object.keys(headerSchema.properties).some((k) => ['set', 'add', 'remove'].includes(k))
      ) {
        initialSimpleHeaders = { ...config.headers }
        simpleKvData.value = Object.entries(config.headers).map(([key, value], i) => ({
          id: i + 1,
          key,
          value: String(value),
        }))
        if (simpleKvData.value.length === 0) {
          simpleKvData.value = [{ id: 1, key: '', value: '' }]
        }
        delete config.headers
      } else {
        deserializeHeaders(config.headers)
        delete config.headers
      }
    } else {
      simpleKvData.value = [{ id: 1, key: '', value: '' }]
    }

    formData.value = buildFormDataFromConfig(currentSchema.value, config)

    // 初始化 traffic_split 编辑器
    initSplitsData()

    // 简单 KV headers 回填到 formData，让文本域显示初始值
    if (initialSimpleHeaders) {
      formData.value.headers = JSON.stringify(initialSimpleHeaders)
    }
    jsonError.value = ''
  } catch {
    jsonError.value = 'JSON 格式错误'
  }
}

// 根据 schema 构建表单数据
const buildFormDataFromConfig = (schema: Record<string, any>, config: Record<string, any>): Record<string, any> => {
  const data: Record<string, any> = {}

  for (const [key, fieldSchema] of Object.entries(schema)) {
    // 跳过 headers，单独处理
    if (key === 'headers') continue

    const configValue = config[key]
    const fieldType = getFieldType(fieldSchema)
    const fieldDefault = fieldSchema.default

    switch (fieldType) {
      case 'string':
        data[key] = configValue ?? fieldDefault ?? ''
        break
      case 'number':
        data[key] = configValue ?? fieldDefault ?? null
        break
      case 'boolean':
        data[key] = configValue ?? fieldDefault ?? false
        break
      case 'array':
        if (Array.isArray(configValue)) {
          data[key] = JSON.stringify(configValue)
        } else if (configValue !== undefined) {
          data[key] = configValue
        } else if (fieldDefault !== undefined) {
          if (Array.isArray(fieldDefault)) {
            data[key] = JSON.stringify(fieldDefault)
          } else {
            data[key] = fieldDefault
          }
        } else {
          data[key] = ''
        }
        break
      case 'enum':
        data[key] = configValue ?? fieldDefault ?? ''
        break
      case 'object':
        if (typeof configValue === 'object' && configValue !== null) {
          const props = fieldSchema.properties
          if (props && Object.keys(props).length > 0) {
            data[key] = buildFormDataFromConfig(props, configValue)
          } else {
            data[key] = JSON.stringify(configValue)
          }
        } else if (configValue !== undefined && configValue !== null) {
          data[key] = String(configValue)
        } else {
          data[key] = ''
        }
        break
      default:
        data[key] = configValue ?? fieldDefault ?? ''
    }
  }

  return data
}

// 从表单数据构建 JSON
const buildConfigFromForm = (): string => {
  const config: Record<string, any> = {}

  // 处理普通字段
  for (const [key, fieldSchema] of Object.entries(currentSchema.value)) {
    if (key === 'headers') continue // headers 单独处理

    const value = formData.value[key]
    const fieldType = getFieldType(fieldSchema)

    if (value === undefined || value === null || value === '') continue
    // 跳过空对象 {}
    if (fieldType === 'object' && value === '{}') continue
    if (fieldType === 'array' && value === '[]') continue

    // 跳过等于默认值的字段
    const fieldDefault = fieldSchema.default
    if (fieldDefault !== undefined) {
      let compareValue = value
      if (fieldType === 'array' && typeof value === 'string') {
        try {
          compareValue = JSON.parse(value)
        } catch {
          /* keep as string */
        }
      }
      if (JSON.stringify(compareValue) === JSON.stringify(fieldDefault)) continue
    }

    switch (fieldType) {
      case 'string':
        config[key] = value
        break
      case 'number':
        config[key] = Number(value)
        break
      case 'boolean':
        config[key] = Boolean(value)
        break
      case 'array':
        try {
          const parsed = JSON.parse(value)
          if (Array.isArray(parsed) && parsed.length === 0) continue
          config[key] = parsed
        } catch {
          config[key] = value
        }
        break
      case 'enum':
        config[key] = value
        break
      case 'object':
        if (typeof value === 'string') {
          try {
            config[key] = JSON.parse(value)
          } catch {
            config[key] = value
          }
        } else {
          config[key] = value
        }
        break
    }
  }

  // 条件依赖清理：policy 是 local 时不保存 redis_conf
  if (config.policy === 'local' || (!config.policy && currentSchema.value.policy?.default === 'local')) {
    delete config.redis_conf
  }

  // 处理 headers 特殊字段
  const headerSchema = currentSchema.value.headers
  const isSimpleHeaders =
    !headerSchema?.properties || !Object.keys(headerSchema.properties).some((k) => ['set', 'add', 'remove'].includes(k))

  if (isSimpleHeaders) {
    const rawHeaders = formData.value.headers
    if (rawHeaders && typeof rawHeaders === 'string') {
      try {
        const parsed = JSON.parse(rawHeaders)
        if (typeof parsed === 'object' && parsed !== null && !Array.isArray(parsed)) {
          if (Object.keys(parsed).length > 0) {
            config.headers = parsed
          }
        }
      } catch {
        // JSON 无效，不保存 headers
      }
    }
  } else {
    const headersResult = serializeHeaders()
    if (Object.keys(headersResult).length > 0) {
      config.headers = headersResult
    }
  }

  return JSON.stringify(config)
}

// 监听抽屉打开
watch(
  () => props.open,
  (newVal) => {
    if (newVal && props.plugin) {
      const schema = props.pluginInfo?.schema || {}
      const hasFields = Object.keys(schema).length > 0
      isJsonMode.value = !hasFields
      jsonConfig.value = props.plugin.config || '{}'
      try {
        jsonEditorValue.value = JSON.parse(props.plugin.config || '{}')
      } catch {
        jsonEditorValue.value = {}
      }
      parseConfig(jsonConfig.value)
    }
  },
)

// 监听 JSON 模式切换
watch(isJsonMode, (val) => {
  if (val) {
    // 切到 JSON 模式：有表单字段才从表单重建 JSON，否则保留已有内容
    if (hasFormFields.value) {
      jsonConfig.value = buildConfigFromForm()
    }
    try {
      jsonEditorValue.value = JSON.parse(jsonConfig.value)
    } catch {
      /* 非法 JSON：保留原文 */
    }
  } else {
    // 切到表单模式：从 JSON 重建表单
    parseConfig(jsonConfig.value)
  }
})

const handleSave = () => {
  let configStr: string

  if (isJsonMode.value) {
    try {
      JSON.parse(jsonConfig.value)
      jsonError.value = ''
      configStr = jsonConfig.value
    } catch {
      jsonError.value = 'JSON 格式错误'
      return
    }
  } else {
    configStr = buildConfigFromForm()
  }

  emit('save', configStr)
  emit('update:open', false)
}

const handleClose = () => {
  emit('update:open', false)
}
</script>

<style scoped>
.json-editor {
  position: relative;
}

.json-editor-component {
  height: 420px;
}

.json-error {
  color: var(--danger);
  font-size: 12px;
  margin-top: 4px;
}

.form-editor {
  padding: 0 4px;
  display: flex;
  gap: 16px;
  align-items: flex-start;
}
.form-editor-fields {
  flex: 1;
  min-width: 0;
}

.field-block {
  margin-bottom: 20px;
  padding: 12px;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 6px;
}

.field-block-header {
  margin-bottom: 8px;
}

.field-block-title {
  display: block;
  font-size: 16px;
  font-weight: 600;
  color: var(--fg);
  margin-bottom: 2px;
}

.field-block-desc {
  display: block;
  font-size: 12px;
  color: var(--muted);
}

.field-input {
  margin-bottom: 6px;
}

.field-example {
  font-size: 12px;
  color: var(--accent);
  background: var(--accent-bg);
  padding: 4px 8px;
  border-radius: var(--radius-sm);
  margin-bottom: 4px;
}

.json-example-viewer {
  margin-top: 6px;
  height: 260px;
}

.field-hints {
  font-size: 12px;
  color: var(--warning);
  display: flex;
  align-items: center;
  gap: 4px;
}

.hint-icon {
  flex-shrink: 0;
}

.headers-accordion {
  background: var(--bg);
  padding: 8px;
}

.accordion-item {
  margin-bottom: 8px;
}

.accordion-item:last-child {
  margin-bottom: 0;
}

.accordion-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  cursor: pointer;
  font-weight: 500;
  transition: all 0.2s;
  user-select: none;
}

.accordion-header:hover {
  background: var(--bg);
}

.accordion-header.set {
  border-left: 3px solid var(--success);
}

.accordion-header.add {
  border-left: 3px solid var(--accent);
}

.accordion-header.remove {
  border-left: 3px solid var(--danger);
}

.accordion-header.expanded {
  border-radius: var(--radius-sm) var(--radius-sm) 0 0;
}

.count-badge {
  margin-left: auto;
  background: var(--bg);
  padding: 2px 8px;
  border-radius: 10px;
  font-size: 12px;
  color: var(--muted);
}

.accordion-content {
  background: var(--bg);
  border: 1px solid var(--border);
  border-top: none;
  border-radius: 0 0 var(--radius-sm) var(--radius-sm);
  padding: 12px;
}

.kv-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.kv-row:last-child {
  margin-bottom: 0;
}

.key-input {
  flex: 1;
}

.value-input {
  flex: 2;
}

.remove-row .key-only-input {
  flex: 1;
}

.delete-btn {
  color: var(--danger);
  cursor: pointer;
  font-size: 16px;
  flex-shrink: 0;
}

.delete-btn:hover {
  color: var(--danger);
}

.add-row-btn {
  padding-left: 0;
  color: var(--accent);
}

.nested-fields {
  background: var(--bg);
  border-radius: 6px;
  padding: 12px;
}

.nested-field-item {
  margin-bottom: 12px;
}

.nested-field-item:last-child {
  margin-bottom: 0;
}

.nested-field-header {
  display: flex;
  flex-direction: column;
  margin-bottom: 4px;
}

.nested-field-name {
  font-weight: 500;
  color: var(--fg);
}

.nested-field-desc {
  font-size: 12px;
  color: var(--muted);
}

.nested-field-hint {
  color: var(--warning);
  font-size: 12px;
  margin-top: 4px;
  display: flex;
  align-items: center;
  gap: 4px;
}

/* ── traffic_split 卡片编辑器 ── */
.split-card {
  border: 1px solid var(--border);
  border-radius: 8px;
  margin-bottom: 12px;
  background: var(--bg);
  overflow: hidden;
}

.split-card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  background: var(--bg);
  border-bottom: 1px solid var(--border);
}

.split-card-title {
  font-weight: 600;
  font-size: 13px;
  color: var(--fg);
}

.split-card-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.split-section {
  padding: 10px 12px;
  border-bottom: 1px solid var(--border);
}

.split-section:last-child {
  border-bottom: none;
}

.section-title {
  font-size: 12px;
  font-weight: 500;
  color: var(--muted);
  margin-bottom: 8px;
}

.condition-row {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 6px;
}

.condition-row .cond-key {
  flex: 1.5;
}
.condition-row .cond-op {
  flex: 1;
}
.condition-row .cond-val {
  flex: 1.5;
}

.upstream-row {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 6px;
}

.upstream-row .upstream-select {
  flex: 1.5;
}
.upstream-row .weight-input {
  width: 80px;
}
.upstream-row .weight-label {
  font-size: 11px;
  color: var(--muted);
}

.add-split-btn {
  margin-top: 8px;
}

.field-error {
  color: #ff4d4f;
  font-size: 12px;
  margin-top: 2px;
}

.split-example-section {
  margin-top: 12px;
}

.split-example-section .json-example-viewer {
  margin-top: 6px;
  height: 200px;
}
</style>
