<template>
  <Teleport to="body">
    <div class="modal-overlay" :style="{ display: visible ? 'flex' : 'none' }">
      <div ref="drawerEl" tabindex="-1" role="dialog" aria-modal="true" class="modal" style="max-width: 600px">
        <div class="modal-header">
          <h2>查看 {{ proxy?.proxy_type === 'dns' ? 'DNS 代理' : '四层代理' }} - {{ proxy?.name }}</h2>
          <button class="modal-close" @click="emit('update:visible', false)">&times;</button>
        </div>
        <div class="modal-body">
          <div v-if="proxy" class="spvd-body">
            <div class="spvd-field">
              <span class="spvd-label">名称</span>
              <span class="spvd-value">{{ proxy.name }}</span>
            </div>
            <div class="spvd-field">
              <span class="spvd-label">集群</span>
              <span class="spvd-value">{{ proxy.cluster_name || '-' }}</span>
            </div>
            <div class="spvd-field" v-if="proxy.description">
              <span class="spvd-label">描述</span>
              <span class="spvd-value">{{ proxy.description }}</span>
            </div>
            <div class="spvd-field">
              <span class="spvd-label">监听端口</span>
              <span class="spvd-value spvd-port">{{ proxy.listen_port }}</span>
            </div>
            <div class="spvd-field">
              <span class="spvd-label">协议</span>
              <span class="spvd-value">{{ schemeLabel(proxy.scheme) }}</span>
            </div>
            <div v-if="!isDnsProxy" class="spvd-field">
              <span class="spvd-label">负载均衡</span>
              <span class="spvd-value">{{ lbLabel }}</span>
            </div>
            <div v-if="!isDnsProxy" class="spvd-field">
              <span class="spvd-label">生成日志</span>
              <span class="spvd-value">{{ proxy.log_enabled ? '开启' : '关闭' }}</span>
            </div>
            <div class="spvd-field">
              <span class="spvd-label">状态</span>
              <PublishStatusTag
                :version="proxy.current_version"
                :published-at="proxy.published_at"
                :pending="proxy.pending_publish === true"
                :last-publish-status="proxy.last_publish_status"
              />
            </div>
            <div class="spvd-field" v-if="proxy.current_version">
              <span class="spvd-label">版本</span>
              <span class="spvd-value">v{{ proxy.current_version }}</span>
            </div>
            <div class="spvd-field" v-if="isDnsProxy">
              <span class="spvd-label">内外网分离</span>
              <span>
                <span v-if="isWanEnabled" class="badge badge-success">已启用</span>
                <span v-else class="badge badge-neutral">未启用</span>
              </span>
            </div>
            <div class="spvd-field" v-if="proxy.published_at">
              <span class="spvd-label">发布时间</span>
              <span class="spvd-value">{{ formatDate(proxy.published_at) }}</span>
            </div>

            <div class="spvd-section">目标节点</div>
            <div v-if="proxy.targets && proxy.targets.length > 0" class="spvd-tags">
              <span v-for="(t, i) in proxy.targets" :key="i" class="spvd-tag"
                >{{ t.target }}<span class="spvd-tag-wt">:{{ t.weight }}</span></span
              >
            </div>
            <div v-else class="spvd-muted">无目标</div>

            <div v-if="hasTimeout" class="spvd-section">超时配置</div>
            <div v-if="hasTimeout" class="spvd-inline-fields">
              <div class="spvd-inline-item">
                <span class="spvd-ilabel">connect</span>
                <span class="spvd-ivalue">{{ proxy.timeout?.connect ?? '-' }}s</span>
              </div>
              <div class="spvd-inline-item">
                <span class="spvd-ilabel">send</span>
                <span class="spvd-ivalue">{{ proxy.timeout?.send ?? '-' }}s</span>
              </div>
              <div class="spvd-inline-item">
                <span class="spvd-ilabel">read</span>
                <span class="spvd-ivalue">{{ proxy.timeout?.read ?? '-' }}s</span>
              </div>
            </div>

            <div v-if="hasKeepalivePool" class="spvd-section">连接池配置</div>
            <div v-if="hasKeepalivePool" class="spvd-inline-fields">
              <div class="spvd-inline-item">
                <span class="spvd-ilabel">大小</span>
                <span class="spvd-ivalue">{{ proxy.keepalive_pool?.size ?? '-' }}</span>
              </div>
              <div class="spvd-inline-item">
                <span class="spvd-ilabel">空闲超时</span>
                <span class="spvd-ivalue">{{ proxy.keepalive_pool?.idle_timeout ?? '-' }}s</span>
              </div>
              <div class="spvd-inline-item">
                <span class="spvd-ilabel">请求数</span>
                <span class="spvd-ivalue">{{ proxy.keepalive_pool?.requests ?? '-' }}</span>
              </div>
            </div>

            <div class="spvd-section">健康检查与重试</div>
            <div class="spvd-field">
              <span class="spvd-label">健康检查</span>
              <span class="spvd-value">
                <span v-if="checksSummary" class="spvd-mono">{{ checksSummary }}</span>
                <span v-else class="spvd-muted">未配置</span>
              </span>
            </div>
            <div class="spvd-field">
              <span class="spvd-label">重试次数</span>
              <span class="spvd-value">{{ proxy.retries ?? '未配置' }}</span>
            </div>
            <div class="spvd-field">
              <span class="spvd-label">重试超时</span>
              <span class="spvd-value">{{ proxy.retry_timeout != null ? proxy.retry_timeout + 's' : '未配置' }}</span>
            </div>

            <div v-if="isDnsProxy && dnsHosts" class="spvd-section">DNS 域名映射</div>
            <div v-if="isDnsProxy && dnsHosts" class="spvd-tags">
              <span v-for="(host, domain) in dnsHosts" :key="domain" class="spvd-tag"
                >{{ domain
                }}<span class="spvd-tag-wt">（{{ host.type }} · {{ Object.keys(host.nodes).length }} 节点）</span></span
              >
            </div>
            <div v-if="isDnsProxy && !dnsHosts" class="spvd-muted">无 DNS 配置</div>

            <div v-if="proxy.remote_addr || proxy.sni" class="spvd-section">匹配条件</div>
            <div class="spvd-field" v-if="proxy.remote_addr">
              <span class="spvd-label">remote_addr</span>
              <span class="spvd-value spvd-mono">{{ proxy.remote_addr }}</span>
            </div>
            <div class="spvd-field" v-if="proxy.sni">
              <span class="spvd-label">SNI</span>
              <span class="spvd-value spvd-mono">{{ proxy.sni }}</span>
            </div>

            <div class="spvd-section">时间信息</div>
            <div class="spvd-field">
              <span class="spvd-label">创建时间</span>
              <span class="spvd-value">{{ formatDate(proxy.created_at) }}</span>
            </div>
            <div class="spvd-field">
              <span class="spvd-label">更新时间</span>
              <span class="spvd-value">{{ formatDate(proxy.updated_at) }}</span>
            </div>
          </div>
          <div v-else class="spvd-empty">暂无数据</div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="emit('update:visible', false)">关闭</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { loadBalanceLabel } from '@/utils/loadBalanceLabel'
import { computed, ref } from 'vue'
import type { StreamProxy } from '@/types'
import { isDnsWanEnabled, parseDnsHosts, type DnsDomainConfig } from '@/utils/dnsConfig'
import { formatDateTime as formatDate } from '@/utils/format'
import PublishStatusTag from '@/components/PublishStatusTag.vue'
import { useModalA11y } from '@/composables/useModalA11y'

const props = defineProps<{
  visible: boolean
  proxy: StreamProxy | null
}>()

const emit = defineEmits<{
  'update:visible': [value: boolean]
}>()

function schemeLabel(scheme: string | undefined): string {
  if (scheme === 'tcp') return 'TCP'
  if (scheme === 'udp') return 'UDP'
  if (scheme === 'tls') return 'TLS'
  return scheme || 'TCP'
}

const isDnsProxy = computed(() => props.proxy?.proxy_type === 'dns')
const checksSummary = computed(() => {
  const c = props.proxy?.checks
  if (!c) return null
  const obj = (typeof c === 'string' ? safeParse(c) : c) as Record<string, any> | null
  if (!obj || typeof obj !== 'object') return null
  const parts: string[] = []
  if (obj.active && typeof obj.active === 'object') parts.push(`active${obj.active.type ? ':' + obj.active.type : ''}`)
  if (obj.passive && typeof obj.passive === 'object') parts.push('passive')
  return parts.length ? parts.join(' / ') : JSON.stringify(obj).slice(0, 60)
})
function safeParse(v: string): unknown {
  try {
    return JSON.parse(v)
  } catch {
    return null
  }
}
const dnsHosts = computed<Record<string, DnsDomainConfig> | null>(() => {
  if (!isDnsProxy.value || !props.proxy?.dns_config) return null
  const domains = parseDnsHosts(props.proxy) // 真实结构 hosts 键（dns-udp-proxy-ux-parity D5；解析单点 utils/dnsConfig）
  if (!domains) return null
  const out: Record<string, DnsDomainConfig> = {}
  for (const [domain, dc] of Object.entries(domains)) {
    out[domain] = { nodes: dc?.nodes || {}, type: dc?.type || 'roundrobin', ttl_valid: dc?.ttl_valid }
  }
  return out
})

const isWanEnabled = computed(() => isDnsWanEnabled(props.proxy))

const lbLabel = computed(() => {
  if (!props.proxy) return '-'
  return loadBalanceLabel(props.proxy.load_balance, props.proxy.load_balance)
})

const hasTimeout = computed(() => {
  return props.proxy?.timeout && Object.keys(props.proxy.timeout).length > 0
})

const hasKeepalivePool = computed(() => {
  return props.proxy?.keepalive_pool && Object.keys(props.proxy.keepalive_pool).length > 0
})

/** 弹窗可访问性（modal-a11y-shell 批次 2b）：Esc 只关最上层 + 焦点进/出 */
const drawerEl = ref<HTMLElement | null>(null)
useModalA11y(
  () => props.visible,
  () => emit('update:visible', false),
  drawerEl,
)
</script>

<style scoped>
.spvd-body {
  font-size: 13px;
}
.spvd-field {
  display: flex;
  align-items: baseline;
  gap: 12px;
  padding: 6px 0;
  border-bottom: 1px solid var(--border);
}
.spvd-field:last-child {
  border-bottom: none;
}
.spvd-label {
  flex-shrink: 0;
  width: 100px;
  font-size: 12px;
  font-weight: 500;
  color: var(--muted);
}
.spvd-value {
  color: var(--fg);
}
.spvd-port {
  font-family: var(--font-mono);
  font-weight: 600;
  color: var(--accent);
}
.spvd-mono {
  font-family: var(--font-mono);
  font-size: 12px;
}
.spvd-muted {
  color: var(--muted);
  font-style: italic;
  font-size: 12px;
}

.spvd-section {
  font-size: 11px;
  font-weight: 600;
  color: var(--muted);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-top: 14px;
  margin-bottom: 6px;
  padding-bottom: 4px;
  border-bottom: 1px solid var(--border);
}

.spvd-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.spvd-tag {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 2px 10px;
  border-radius: 10px;
  font-size: 11px;
  background: var(--accent-bg);
  color: var(--accent);
  border: 1px solid var(--accent-mid);
  font-family: var(--font-mono);
}
.spvd-tag-wt {
  color: var(--muted);
  font-size: 11px;
}

.spvd-inline-fields {
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
}
.spvd-inline-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.spvd-ilabel {
  font-size: 11px;
  color: var(--muted);
}
.spvd-ivalue {
  font-size: 12px;
  color: var(--fg);
  font-family: var(--font-mono);
}

.spvd-empty {
  text-align: center;
  padding: 40px 0;
  color: var(--muted);
}
</style>
