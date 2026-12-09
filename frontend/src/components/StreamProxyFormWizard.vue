<template>
  <Teleport to="body">
    <div class="modal-overlay" :style="{ display: visible ? 'flex' : 'none' }">
      <div ref="dialogEl" tabindex="-1" role="dialog" aria-modal="true" class="modal" style="max-width: 680px">
        <div class="modal-header">
          <div class="ht">
            <h2>{{ editingProxy ? `编辑 ${resourceLabel}` : `新建 ${resourceLabel}` }}</h2>
            <p class="modal-desc">
              {{
                resourceLabel === 'DNS 代理' ? '按域名转发 DNS 查询流量' : '按端口转发 TCP/UDP 流量到目标节点'
              }}；发布后写入 Edge 并生成版本
            </p>
          </div>
          <div v-if="headerChips.length" class="modal-meta">
            <span v-for="c in headerChips" :key="c.label" class="chip">{{ c.label }}</span>
          </div>
          <button class="modal-close" @click="handleCancel">&times;</button>
        </div>

        <!-- Step Indicator -->
        <div class="spwf-steps">
          <div class="spwf-step" :class="{ active: currentStep === 1, done: currentStep > 1 }">
            <div class="spwf-circle">
              <span v-if="currentStep > 1" class="spwf-check">&#10003;</span>
              <span v-else>1</span>
            </div>
            <span class="spwf-label">端口选择</span>
          </div>
          <div class="spwf-connector" :class="{ done: currentStep > 1 }"></div>
          <div class="spwf-step" :class="{ active: currentStep === 2 }">
            <div class="spwf-circle"><span>2</span></div>
            <span class="spwf-label">配置详情</span>
          </div>
        </div>

        <div class="modal-body">
          <!-- ═══ Step 1: Port Selection ═══ -->
          <div v-show="currentStep === 1">
            <div class="form-row">
              <div class="form-group">
                <label class="form-label">所属集群 <span class="required">*</span></label>
                <ClusterSelect
                  v-model="form.cluster_id"
                  :clusters="clusters"
                  :disabled="!!editingProxy"
                  :class="{ 'input-error': formErrors.cluster_id }"
                  @change="onClusterChange"
                  @blur="formErrors.cluster_id = form.cluster_id ? '' : '请选择集群'"
                />
                <span v-if="formErrors.cluster_id" class="form-error">{{ formErrors.cluster_id }}</span>
              </div>
              <div class="form-group">
                <label class="form-label">参考节点 <span class="required">*</span></label>
                <select
                  v-model="form.node_id"
                  class="form-input"
                  :class="{ 'input-error': formErrors.node_id }"
                  :disabled="!form.cluster_id"
                  @blur="formErrors.node_id = form.node_id ? '' : '请选择节点'"
                >
                  <option value="">请选择节点</option>
                  <option v-for="n in nodes" :key="n.id" :value="n.id" :disabled="n.status === 0">
                    {{ n.ip }}:{{ n.management_port || n.service_port }}{{ n.status === 0 ? '（离线）' : '' }}
                  </option>
                </select>
                <span v-if="formErrors.node_id" class="form-error">{{ formErrors.node_id }}</span>
              </div>
            </div>

            <div class="form-group">
              <button
                class="btn btn-primary"
                :disabled="!form.cluster_id || !form.node_id || detecting"
                @click="handleDetectPorts"
              >
                {{ detecting ? '检测中...' : '检测可用端口' }}
              </button>
            </div>

            <!-- SSE Log Panel -->
            <div v-if="logLines.length > 0" class="spwf-log">
              <div v-for="(line, i) in logLines" :key="i" class="spwf-log-line">{{ line }}</div>
            </div>

            <!-- Error -->
            <div v-if="portError" class="form-error" style="margin-bottom: 12px">{{ portError }}</div>

            <!-- Port Grid -->
            <div v-if="ports.length > 0" class="form-group">
              <label class="form-label">可用端口（点击选择可用端口）</label>
              <div class="spwf-port-grid">
                <div
                  v-for="p in ports"
                  :key="p.port"
                  class="spwf-port-card"
                  :class="{
                    'spwf-port-available': p.status === 'available',
                    'spwf-port-inuse': p.status === 'in_use',
                    'spwf-port-noconfig': p.status === 'not_in_config',
                    'spwf-port-selected': selectedPort === p.port,
                  }"
                  @click="selectPort(p)"
                >
                  <div class="spwf-port-number">{{ p.port }}</div>
                  <div class="spwf-port-status">
                    <span class="spwf-port-badge badge-success" v-if="p.status === 'available'">可用</span>
                    <span class="spwf-port-badge badge-danger" v-else-if="p.status === 'in_use'">占用</span>
                    <span class="spwf-port-badge badge-neutral" v-else>未在配置</span>
                  </div>
                  <div v-if="p.status === 'in_use' && p.used_by" class="spwf-port-usedby">{{ p.used_by }}</div>
                </div>
              </div>
              <span v-if="formErrors.port" class="form-error">{{ formErrors.port }}</span>
            </div>

            <!-- Proxy Type：页面入口（defaultProxyType）已定类型，整组不渲染（stream-proxy-ux-review-fixes D5） -->
            <div v-if="!props.defaultProxyType" class="form-group" style="margin-top: 12px">
              <label class="form-label">代理类型 <span class="required">*</span></label>
              <div class="spwf-toggle">
                <template v-if="!props.defaultProxyType">
                  <button
                    class="spwf-toggle-btn"
                    :class="{ active: form.proxy_type === 'normal' }"
                    @click="form.proxy_type = 'normal'"
                  >
                    四层代理
                  </button>
                  <button
                    class="spwf-toggle-btn"
                    :class="{ active: form.proxy_type === 'dns' }"
                    @click="form.proxy_type = 'dns'"
                  >
                    DNS 代理
                  </button>
                </template>
              </div>
            </div>

            <!-- Manual fallback -->
            <div class="form-group" style="margin-top: 12px">
              <label class="checkbox-label">
                <input type="checkbox" v-model="manualPortEnabled" />
                <span>手动输入端口（检测失败或跳过检测时使用）</span>
              </label>
              <input
                v-if="manualPortEnabled"
                ref="manualPortInputRef"
                v-model.number="manualPort"
                type="number"
                class="form-input"
                placeholder="输入端口号 1-65535"
                min="1"
                max="65535"
                style="width: 200px; margin-top: 6px"
              />
            </div>

            <!-- No ports after detection -->
            <div v-if="!detecting && ports.length === 0 && hasSearched && !portError" class="empty-state">
              <div class="empty-state-icon">&#9881;</div>
              <p>未检测到端口信息，请确认集群 Stream 模块已启用</p>
            </div>
          </div>

          <!-- ═══ Step 2: Config Details ═══ -->
          <div v-show="currentStep === 2">
            <div v-if="props.editingProxy" class="spwf-edit-summary">
              集群
              {{
                clusters.find((c: any) => c.id === Number(form.cluster_id))?.display_name ||
                clusters.find((c: any) => c.id === Number(form.cluster_id))?.name ||
                '-'
              }}
              · 端口 {{ form.listen_port }} · 参考节点 {{ nodeLabelOf(form.node_id) || '未设置' }}
              <a class="spwf-edit-summary-edit" @click="currentStep = 1">修改</a>
            </div>
            <div class="form-row">
              <div class="form-group">
                <label class="form-label">名称 <span class="required">*</span></label>
                <input v-model="form.name" type="text" class="form-input" placeholder="请输入代理名称" />
                <span v-if="formErrors.name" class="form-error">{{ formErrors.name }}</span>
              </div>
              <div class="form-group">
                <label class="form-label">监听端口</label>
                <input
                  :value="form.listen_port"
                  type="text"
                  class="form-input"
                  disabled
                  style="background: var(--bg); color: var(--muted)"
                />
              </div>
            </div>

            <div class="form-row" style="margin-bottom: 8px">
              <div class="form-group">
                <label class="form-label">协议 <span class="required">*</span></label>
                <div v-if="form.proxy_type === 'dns'" style="display: flex; align-items: center; gap: 10px">
                  <span class="spwf-protocol-badge">UDP</span>
                  <span style="font-size: 12px; color: var(--muted)"
                    >DNS 模式下，请求将使用 dns_upstream 插件进行域名解析，不配置标准上游节点。</span
                  >
                </div>
                <div v-else class="spwf-protocol-radio">
                  <label
                    v-for="opt in protocolOptions"
                    :key="opt.value"
                    class="spwf-protocol-card"
                    :class="{ active: form.scheme === opt.value }"
                  >
                    <input
                      type="radio"
                      :name="'sp-scheme'"
                      :value="opt.value"
                      v-model="form.scheme"
                      class="spwf-protocol-input"
                    />
                    <span class="spwf-protocol-name">{{ opt.label }}</span>
                    <span class="spwf-protocol-desc">{{ opt.desc }}</span>
                  </label>
                </div>
                <div v-if="form.proxy_type !== 'dns'" class="form-hint">{{ schemeHint }}</div>
              </div>
            </div>

            <!-- Normal Mode Content -->
            <template v-if="form.proxy_type !== 'dns'">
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
                  <input v-model="form.description" type="text" class="form-input" placeholder="描述信息（可选）" />
                </div>
              </div>
              <!-- chash: show hash key info -->
              <template v-if="form.load_balance === 'chash'">
                <div class="form-row" style="margin-bottom: 16px">
                  <div class="form-group">
                    <label class="form-label">Hash Key</label>
                    <input
                      :value="'remote_addr'"
                      type="text"
                      class="form-input"
                      disabled
                      style="background: var(--bg); color: var(--accent); font-weight: 600"
                    />
                    <div class="form-hint">一致性哈希使用来源 IP（remote_addr）作为哈希键</div>
                  </div>
                </div>
              </template>

              <!-- Targets Table -->
              <div class="form-group">
                <label class="form-label">目标节点 <span class="required">*</span></label>
                <div class="spwf-targets-box">
                  <div class="spwf-target-header">
                    <span class="spwf-th-cell" style="flex: 2">主机/域名</span>
                    <span class="spwf-th-cell" style="flex: 1">端口</span>
                    <span class="spwf-th-cell" style="flex: 1">权重</span>
                    <span class="spwf-th-cell" style="width: 60px">操作</span>
                  </div>
                  <div v-for="(t, i) in form.targets" :key="t.key" class="spwf-target-row">
                    <input
                      v-model="t.host"
                      type="text"
                      class="form-input"
                      placeholder="主机地址（IP 或域名）"
                      style="flex: 2"
                    />
                    <input
                      v-model.number="t.port"
                      type="number"
                      class="form-input"
                      placeholder="端口"
                      min="1"
                      max="65535"
                      style="flex: 1"
                    />
                    <input
                      v-model.number="t.weight"
                      type="number"
                      class="form-input"
                      placeholder="权重"
                      min="1"
                      max="100"
                      style="flex: 1"
                    />
                    <button
                      class="btn btn-ghost btn-sm"
                      style="width: 60px; color: var(--danger)"
                      @click="removeTarget(i)"
                    >
                      删除
                    </button>
                  </div>
                  <div v-if="targetErrors.length > 0" class="spwf-target-errors">
                    <div v-for="(err, i) in targetErrors" :key="i" class="form-error">{{ err }}</div>
                  </div>
                  <button class="btn btn-ghost btn-sm spwf-add-target" @click="addTarget">+ 添加目标</button>
                </div>
                <span v-if="formErrors.targets" class="form-error">{{ formErrors.targets }}</span>
              </div>
            </template>

            <!-- DNS Mode Content -->
            <template v-if="form.proxy_type === 'dns'">
              <!-- WAN/LAN Separation Panel -->
              <div v-if="dnsWanEnabled" class="form-group" style="margin-bottom: 12px">
                <div style="padding: 10px; background: var(--bg); border-radius: 6px; border: 1px solid var(--border)">
                  <div
                    style="
                      display: flex;
                      align-items: center;
                      gap: 8px;
                      font-size: 12px;
                      color: var(--muted);
                      margin-bottom: 6px;
                    "
                  >
                    <span style="font-weight: 600; color: var(--fg)"
                      >外网访问来源过滤 <span class="required">*</span></span
                    >
                    <span style="font-size: 11px">至少填写一项（包含或排除），输入后回车或点击「添加」</span>
                  </div>
                  <div class="spwf-target-row" style="gap: 8px">
                    <div style="flex: 1; display: flex; gap: 6px; align-items: center">
                      <label class="form-label" style="font-size: 11px; flex-shrink: 0">包含</label>
                      <input
                        v-model="wanFilterInput.include"
                        type="text"
                        class="form-input"
                        placeholder="10.158.40.51 或 10.0.0.0/8"
                        style="flex: 1"
                        @keydown.enter.prevent="addWanFilter('include')"
                      />
                      <button class="btn btn-ghost btn-sm" style="flex-shrink: 0" @click="addWanFilter('include')">
                        添加
                      </button>
                    </div>
                    <div style="flex: 1; display: flex; gap: 6px; align-items: center">
                      <label class="form-label" style="font-size: 11px; flex-shrink: 0">排除</label>
                      <input
                        v-model="wanFilterInput.exclude"
                        type="text"
                        class="form-input"
                        placeholder="192.168.0.3 或 127.0.0.1/8"
                        style="flex: 1"
                        @keydown.enter.prevent="addWanFilter('exclude')"
                      />
                      <button class="btn btn-ghost btn-sm" style="flex-shrink: 0" @click="addWanFilter('exclude')">
                        添加
                      </button>
                    </div>
                  </div>
                  <div v-if="wanFilterError" class="form-error" style="margin-top: 4px">{{ wanFilterError }}</div>
                  <div style="display: flex; flex-wrap: wrap; gap: 4px; margin-top: 6px">
                    <span v-for="ip in dnsWanFilterInclude" :key="'i' + ip" class="wan-filter-tag">
                      包含 {{ ip }}
                      <a
                        style="margin-left: 4px; color: var(--danger); cursor: pointer"
                        @click="removeWanFilter('include', ip)"
                        >×</a
                      >
                    </span>
                    <span
                      v-for="ip in dnsWanFilterExclude"
                      :key="'e' + ip"
                      class="wan-filter-tag wan-filter-tag-exclude"
                    >
                      排除 {{ ip }}
                      <a
                        style="margin-left: 4px; color: var(--danger); cursor: pointer"
                        @click="removeWanFilter('exclude', ip)"
                        >×</a
                      >
                    </span>
                  </div>
                </div>
              </div>

              <!-- Domain List -->
              <div class="form-group">
                <label
                  v-if="form.proxy_type === 'dns'"
                  class="checkbox-label spwf-wan-switch"
                  style="margin-bottom: 10px; font-size: 12px"
                >
                  <input type="checkbox" v-model="dnsWanEnabled" />
                  <span>启用内外网分离（按来源 IP 返回内/外网地址）</span>
                </label>
                <label class="form-label">域名映射 <span class="required">*</span></label>
                <div
                  v-for="(dom, di) in form.dns_domains"
                  :key="dom.key"
                  class="spwf-dns-domain"
                  style="margin-bottom: 12px"
                >
                  <div class="spwf-target-header">
                    <span class="spwf-th-cell" style="flex: 2">域名</span>
                    <span class="spwf-th-cell" style="flex: 1">负载均衡</span>
                    <span class="spwf-th-cell" style="width: 70px">TTL(秒)</span>
                    <span class="spwf-th-cell" style="width: 60px">操作</span>
                  </div>
                  <div class="spwf-target-row">
                    <div style="flex: 2; display: flex; flex-direction: column">
                      <input
                        v-model="dom.domain"
                        type="text"
                        class="form-input"
                        placeholder="test.local"
                        :class="{ 'input-error': dnsFieldErrors[`${di}.domain`] }"
                        @blur="validateDnsDomain(di)"
                      />
                      <span
                        v-if="dnsFieldErrors[`${di}.domain`]"
                        class="form-error"
                        style="font-size: 10px; margin-top: 2px"
                        >{{ dnsFieldErrors[`${di}.domain`] }}</span
                      >
                    </div>
                    <select v-model="dom.lb_type" class="form-input" style="flex: 1">
                      <option value="roundrobin">轮询</option>
                      <option value="chash">一致性哈希</option>
                      <option value="least_conn">最少连接</option>
                    </select>
                    <input
                      v-model.number="dom.ttl"
                      type="number"
                      class="form-input"
                      min="0"
                      style="width: 70px"
                      placeholder="10"
                    />
                    <button
                      class="btn btn-ghost btn-sm"
                      style="width: 60px; color: var(--danger)"
                      @click="removeDnsDomain(di)"
                    >
                      删除
                    </button>
                  </div>
                  <div style="margin: 4px 8px 0">
                    <div class="spwf-target-header" style="font-size: 10px">
                      <span style="flex: 2">IP 地址</span>
                      <span style="flex: 1">端口</span>
                      <span v-if="showDnsCidr" style="flex: 1">客户端 CIDR（可选）</span>
                      <span v-if="dnsWanEnabled" style="flex: 1.5">外网地址（内外网分离）</span>
                      <span style="width: 60px">操作</span>
                    </div>
                    <div v-for="(dt, dti) in dom.targets" :key="dt.key" class="spwf-target-row">
                      <div style="flex: 2; display: flex; flex-direction: column">
                        <input
                          v-model="dt.ip"
                          type="text"
                          class="form-input"
                          placeholder="10.0.0.1"
                          :class="{ 'input-error': dnsFieldErrors[`${di}.t${dti}.ip`] }"
                          @blur="validateDnsTarget(di, dti)"
                        />
                        <span
                          v-if="dnsFieldErrors[`${di}.t${dti}.ip`]"
                          class="form-error"
                          style="font-size: 10px; margin-top: 2px"
                          >{{ dnsFieldErrors[`${di}.t${dti}.ip`] }}</span
                        >
                      </div>
                      <div style="flex: 1; display: flex; flex-direction: column">
                        <input
                          v-model.number="dt.port"
                          type="number"
                          class="form-input"
                          placeholder="53"
                          min="1"
                          max="65535"
                          :class="{ 'input-error': dnsFieldErrors[`${di}.t${dti}.port`] }"
                          @blur="validateDnsTarget(di, dti)"
                        />
                        <span
                          v-if="dnsFieldErrors[`${di}.t${dti}.port`]"
                          class="form-error"
                          style="font-size: 10px; margin-top: 2px"
                          >{{ dnsFieldErrors[`${di}.t${dti}.port`] }}</span
                        >
                      </div>
                      <input
                        v-if="showDnsCidr"
                        v-model="dt.cidr"
                        type="text"
                        class="form-input"
                        placeholder="192.168.0.0/16 或留空"
                        style="flex: 1"
                      />
                      <div v-if="dnsWanEnabled" style="flex: 1.5; display: flex; flex-direction: column">
                        <input
                          v-model="dt.wan"
                          type="text"
                          class="form-input"
                          placeholder="10.158.40.51"
                          :class="{ 'input-error': dnsFieldErrors[`${di}.t${dti}.wan`] }"
                          @blur="validateDnsTarget(di, dti)"
                        />
                        <span
                          v-if="dnsFieldErrors[`${di}.t${dti}.wan`]"
                          class="form-error"
                          style="font-size: 10px; margin-top: 2px"
                          >{{ dnsFieldErrors[`${di}.t${dti}.wan`] }}</span
                        >
                      </div>
                      <button
                        class="btn btn-ghost btn-sm"
                        style="width: 60px; color: var(--danger)"
                        @click="removeDnsTarget(di, dti)"
                      >
                        删除
                      </button>
                    </div>
                    <button
                      class="btn btn-ghost btn-sm"
                      style="width: 100%; border: 1px dashed var(--border); font-size: 11px"
                      @click="addDnsTarget(di)"
                    >
                      + 添加目标节点
                    </button>
                  </div>
                  <div style="margin-top: 6px; padding: 0 8px">
                    <label class="checkbox-label" style="font-size: 12px">
                      <input type="checkbox" v-model="dom.enableChecks" />
                      <span>健康检查</span>
                    </label>
                    <div v-if="dom.enableChecks" style="margin-top: 6px">
                      <textarea
                        v-model="dom.checksJson"
                        class="form-input"
                        rows="4"
                        style="font-family: var(--font-mono); font-size: 12px; resize: vertical"
                        placeholder='{"type":"http","active":{},"passive":{}}'
                      ></textarea>
                    </div>
                  </div>
                </div>
                <button class="btn btn-ghost btn-sm" @click="addDnsDomain">+ 添加域名</button>
                <span v-if="formErrors.dns" class="form-error">{{ formErrors.dns }}</span>
              </div>

              <!-- DNS Log Toggle -->
              <div class="form-group" style="margin-bottom: 8px">
                <label class="checkbox-label">
                  <input type="checkbox" v-model="dnsEnableLog" />
                  <span>生成日志（DNS 请求日志）</span>
                </label>
              </div>
            </template>

            <!-- 生成日志 + 高级配置（普通模式，两行平级；stream-proxy-log-toggle） -->
            <template v-if="form.proxy_type !== 'dns'">
              <div class="form-group" style="margin-bottom: 8px">
                <label class="checkbox-label">
                  <input type="checkbox" v-model="streamEnableLog" />
                  <span>生成日志（四层代理请求日志）</span>
                </label>
              </div>
              <div class="form-group">
                <label class="checkbox-label">
                  <input type="checkbox" v-model="advancedEnabled" />
                  <span>高级配置</span>
                </label>
              </div>

              <div v-if="advancedEnabled" class="spwf-advanced">
                <div class="form-group">
                  <label class="form-label">健康检查（JSON）</label>
                  <textarea
                    v-model="checksJson"
                    class="form-input"
                    rows="6"
                    style="font-family: var(--font-mono); font-size: 12px; resize: vertical"
                  ></textarea>
                </div>

                <div class="form-row">
                  <div class="form-group">
                    <label class="form-label">重试次数</label>
                    <input
                      v-model.number="form.retries"
                      type="number"
                      class="form-input"
                      min="0"
                      placeholder="默认等于可用节点数"
                    />
                    <div class="form-hint">0 = 不启用重试，留空 = 自动使用节点数</div>
                  </div>
                  <div class="form-group">
                    <label class="form-label">重试超时（秒）</label>
                    <input
                      v-model.number="form.retry_timeout"
                      type="number"
                      class="form-input"
                      min="0"
                      placeholder="秒"
                    />
                    <div class="form-hint">0 = 不限制重试时间</div>
                  </div>
                </div>
              </div>
            </template>
          </div>
        </div>

        <div class="modal-footer" style="justify-content: space-between">
          <button class="btn btn-secondary" @click="currentStep === 1 ? handleCancel() : (currentStep = 1)">
            {{ currentStep === 1 ? '取消' : '上一步' }}
          </button>
          <div style="display: flex; gap: 8px">
            <button v-if="currentStep === 1" class="btn btn-primary" :disabled="!canGoNext" @click="goToStep2">
              下一步
            </button>
            <button v-if="currentStep === 2" class="btn btn-primary" :disabled="submitting" @click="handleSubmit">
              {{ submitting ? '提交中...' : editingProxy ? '保存' : `创建 ${resourceLabel}` }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { loadBalanceOptionLabel } from '@/utils/loadBalanceLabel'
import { ref, reactive, computed, watch, nextTick } from 'vue'
import ClusterSelect from '@/components/ClusterSelect.vue'
import { message } from 'ant-design-vue'
import type { Cluster, PortItem, StreamProxy } from '@/types'
import * as streamProxyApi from '@/api/streamProxy'
import { showOverlayModal } from '@/composables/useOverlayModal'
import { fetchAllClusterNodes } from '@/composables/useClusterUtils'
import { useModalA11y } from '@/composables/useModalA11y'

const props = defineProps<{
  visible: boolean
  clusters: Cluster[]
  editingProxy?: StreamProxy | null
  defaultProxyType?: 'normal' | 'dns'
  /** 保存后发布引导（publish-guide 批 4）：开启后保存成功弹「立即发布/稍后」引导并停发 toast */
  withPublishGuide?: boolean
}>()

const emit = defineEmits<{
  close: []
  saved: []
  /** 引导弹窗「立即发布」→ 调用方打开该代理的既有发布确认弹窗，系统不自动发布 */
  'publish-requested': [
    payload: {
      clusterId: number
      proxyId: number | null
      name: string
    },
  ]
}>()

const currentStep = ref(1)

// ── API state ──
const nodes = ref<any[]>([])
const ports = ref<PortItem[]>([])
const detecting = ref(false)
const portError = ref('')
const hasSearched = ref(false)
const selectedPort = ref<number | null>(null)
const logLines = ref<string[]>([])

const submitting = ref(false)
const manualPortEnabled = ref(false)
const manualPort = ref<number | null>(null)
const manualPortInputRef = ref<HTMLInputElement | null>(null)
// 资源名词单点（dns-udp-proxy-ux-parity D4）：标题/按钮/toast 统一走此映射
const resourceLabel = computed(() =>
  props.defaultProxyType === 'dns' || form.proxy_type === 'dns' ? 'DNS 代理' : '四层代理',
)
const nodeLabelOf = (id: unknown) => {
  const n = nodes.value.find((x: any) => x.id === Number(id))
  return n ? `${n.ip}:${n.management_port || n.service_port}` : ''
}
const dnsEnableLog = ref(false)
const showDnsCidr = false

// ── Protocol options (normal mode: TCP/UDP/TLS) ──
const protocolOptions = [
  { value: 'tcp', label: 'TCP', desc: '面向连接的流式传输，可靠有序' },
  { value: 'udp', label: 'UDP', desc: '无连接的报文传输，低延迟' },
  { value: 'tls', label: 'TLS', desc: '加密的 TCP 传输，保密性更高' },
]

const schemeHint = computed(() => {
  if (form.scheme === 'udp') return '按 UDP 数据报转发，无连接语义'
  if (form.scheme === 'tls') return '以 TLS 加密方式转发 TCP 流量'
  return '按 TCP 协议转发到上游节点'
})

// ── Form ──
interface DnsTarget {
  key: number
  ip: string
  port: number
  cidr: string
  wan: string
}
interface DnsDomain {
  key: number
  domain: string
  lb_type: string
  ttl: number
  enableChecks: boolean
  checksJson: string
  targets: DnsTarget[]
}

// 头部元信息 chips（modal-universal-redesign J 语言）：作用对象=所选集群，选集群后显示
const headerChips = computed(() => {
  const c = props.clusters.find((x) => String(x.id) === String(form.cluster_id))
  return c ? [{ label: `集群 · ${c.display_name || c.name}` }] : []
})
const form = reactive({
  cluster_id: '' as number | string,
  node_id: '' as number | string,
  listen_port: 0,
  name: '',
  description: '',
  proxy_type: 'normal' as 'normal' | 'dns',
  scheme: 'tcp',
  load_balance: 'weighted_roundrobin',
  hash_on: 'vars',
  key: 'remote_addr',
  targets: [] as { key: number; host: string; port: number; weight: number }[],
  dns_domains: [] as DnsDomain[],
  retries: undefined as number | undefined,
  retry_timeout: 0,
  checks: null as Record<string, unknown> | null,
})

const advancedEnabled = ref(false)
/** 四层代理「生成日志」（stream-proxy-log-toggle）：默认不勾选 */
const streamEnableLog = ref(false)
// 编辑打开时高级配置的初始状态（批 1 checks 保真：仅「初始勾选→被用户取消」路径需要清除确认）
const advancedWasOnAtEdit = ref(false)
const formErrors = reactive<Record<string, string>>({})
const wanFilterError = ref('')
const targetErrors = ref<string[]>([])

// Per-field DNS validation errors: key = `${di}.${field}` or `${di}.t${ti}.${field}`
const dnsFieldErrors = reactive<Record<string, string>>({})

function validateDnsDomain(di: number): boolean {
  const dom = form.dns_domains[di]
  if (!dom) return false
  let valid = true
  if (!dom.domain.trim()) {
    dnsFieldErrors[`${di}.domain`] = '域名不能为空'
    valid = false
  } else {
    delete dnsFieldErrors[`${di}.domain`]
  }
  return valid
}

function validateDnsTarget(di: number, ti: number): boolean {
  const dt = form.dns_domains[di]?.targets[ti]
  if (!dt) return false
  let valid = true
  if (!dt.ip.trim()) {
    dnsFieldErrors[`${di}.t${ti}.ip`] = 'IP 不能为空'
    valid = false
  } else if (!IP_PATTERN.test(dt.ip)) {
    dnsFieldErrors[`${di}.t${ti}.ip`] = 'IP 格式不合法'
    valid = false
  } else {
    delete dnsFieldErrors[`${di}.t${ti}.ip`]
  }
  if (!dt.port || dt.port < 1 || dt.port > 65535) {
    dnsFieldErrors[`${di}.t${ti}.port`] = '端口范围 1-65535'
    valid = false
  } else {
    delete dnsFieldErrors[`${di}.t${ti}.port`]
  }
  if (dnsWanEnabled.value) {
    if (!dt.wan || !dt.wan.trim()) {
      dnsFieldErrors[`${di}.t${ti}.wan`] = '内外网分离时外网地址必填'
      valid = false
    } else if (!IP_PATTERN.test(dt.wan.trim())) {
      dnsFieldErrors[`${di}.t${ti}.wan`] = '外网地址需为合法 IPv4'
      valid = false
    } else {
      delete dnsFieldErrors[`${di}.t${ti}.wan`]
    }
  } else {
    delete dnsFieldErrors[`${di}.t${ti}.wan`]
  }
  return valid
}

function validateDnsDomainAndTargets(di: number): void {
  validateDnsDomain(di)
  for (let ti = 0; ti < (form.dns_domains[di]?.targets.length || 0); ti++) {
    validateDnsTarget(di, ti)
  }
}

const defaultChecksJson = JSON.stringify({ passive: {}, active: { unhealthy: {} } }, null, 2)
const dnsDefaultChecksJson = JSON.stringify({ type: 'tcp', active: {}, passive: {} }, null, 2)
const checksJson = ref(defaultChecksJson)

let targetKey = 0

const IP_PATTERN = /^(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)$/
const DOMAIN_LABEL_RE = /^[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?$/

function validateHost(host: string): { valid: boolean; error: string } {
  if (!host) return { valid: false, error: '主机地址不能为空' }
  if (IP_PATTERN.test(host)) return { valid: true, error: '' }
  if (/^(\d+)\.(\d+)\.(\d+)\.(\d+)$/.test(host)) {
    return { valid: false, error: 'IPv4 地址不合法：每段取值范围 0-255' }
  }
  const ipv6 = host.startsWith('[') ? host.slice(1, -1) : host
  if (ipv6.includes(':') && /^[0-9a-fA-F:.]+$/.test(ipv6)) {
    return { valid: true, error: '' }
  }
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

function buildTarget(host: string, port: number): string {
  if (host.includes(':') && !host.startsWith('[')) return `[${host}]:${port}`
  return `${host}:${port}`
}

function parseTarget(target: string): { host: string; port: number } {
  if (target.startsWith('[')) {
    const close = target.indexOf(']')
    const host = target.slice(0, close + 1)
    const port = target[close + 1] === ':' ? parseInt(target.slice(close + 2)) || 80 : 80
    return { host, port }
  }
  const colon = target.lastIndexOf(':')
  if (colon === -1) return { host: target, port: 80 }
  return { host: target.slice(0, colon), port: parseInt(target.slice(colon + 1)) || 80 }
}

// ── Watches ──

// When chash is selected, fix hash_on/key to remote_addr
watch(
  () => form.load_balance,
  (val) => {
    if (val === 'chash') {
      form.hash_on = 'vars'
      form.key = 'remote_addr'
    }
  },
)

// When proxy_type changes, update scheme and default checks
watch(
  () => form.proxy_type,
  (val) => {
    if (val === 'dns') {
      form.scheme = 'udp'
      checksJson.value = dnsDefaultChecksJson
    } else if (val === 'normal') {
      form.scheme = 'tcp'
      checksJson.value = defaultChecksJson
    }
  },
)

// Sync checksJson textarea → form.checks
watch(checksJson, (val) => {
  try {
    form.checks = JSON.parse(val) as Record<string, unknown>
  } catch {
    /* ignore */
  }
})

watch(advancedEnabled, async (val) => {
  const isDns = form.proxy_type === 'dns'
  if (!val) {
    form.checks = null
    checksJson.value = isDns ? dnsDefaultChecksJson : defaultChecksJson
    form.retries = undefined
    form.retry_timeout = 0
  } else {
    form.checks = JSON.parse(checksJson.value) as Record<string, unknown>
    // 展开后滚动定位 + 短暂高亮（stream-proxy-ux-review-fixes D5 / P2-10）
    await nextTick()
    const el = document.querySelector('.spwf-advanced')
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' })
      el.classList.add('spwf-advanced-flash')
      setTimeout(() => el.classList.remove('spwf-advanced-flash'), 1200)
    }
  }
})

// ── Computed ──

const canGoNext = computed(() => {
  // 必填项：集群和节点
  if (!form.cluster_id) return false
  if (!form.node_id) return false
  // 端口：手动输入或自动检测选中皆可
  if (manualPortEnabled.value && manualPort.value && manualPort.value >= 1 && manualPort.value <= 65535) return true
  if (selectedPort.value !== null) return true
  // 编辑模式：未选端口也允许下一步（保持原端口不变）
  if (props.editingProxy) return true
  return false
})

// ── Methods ──

function selectPort(p: PortItem) {
  if (p.status !== 'available') return
  selectedPort.value = p.port
  form.listen_port = p.port
  formErrors.port = ''
  manualPortEnabled.value = false
}

async function onClusterChange() {
  form.node_id = ''
  nodes.value = []
  ports.value = []
  selectedPort.value = null
  hasSearched.value = false
  portError.value = ''
  logLines.value = []
  if (!form.cluster_id) return
  try {
    nodes.value = await fetchAllClusterNodes(Number(form.cluster_id))
  } catch {
    nodes.value = []
  }
}

async function handleDetectPorts() {
  if (!form.cluster_id || !form.node_id) return
  detecting.value = true
  portError.value = ''
  ports.value = []
  selectedPort.value = null
  hasSearched.value = false
  logLines.value = ['正在连接远程主机...']

  try {
    const node = nodes.value.find((n: any) => n.id === Number(form.node_id))
    logLines.value.push(`读取 ${node?.ip || ''} edge.env 配置...`)
    logLines.value.push('解析 stream 配置...')

    const excludeId = props.editingProxy?.id
    const excludePort = props.editingProxy?.listen_port
    const res = await streamProxyApi.detectPorts(Number(form.cluster_id), Number(form.node_id), excludeId, excludePort)
    ports.value = res.data.ports || []
    hasSearched.value = true
    logLines.value.push('查询已用端口...')
    logLines.value.push('✅ 配置读取完成')
  } catch (e: any) {
    const nodeIp = nodes.value.find((n: any) => n.id === Number(form.node_id))?.ip || ''
    const detail = e.response?.data?.detail
    portError.value =
      typeof detail === 'string' && detail !== '端口检测失败'
        ? detail
        : `节点 ${nodeIp} 当前不可达或 Edge 未安装，无法读取端口配置；可勾选下方「手动输入端口」继续，或到「节点管理」检查节点状态`
    logLines.value.push('❌ 端口检测失败')
    hasSearched.value = true
    // 失败联动：自动展开手动输入并聚焦（stream-proxy-ux-review-fixes D5）
    manualPortEnabled.value = true
    await nextTick()
    manualPortInputRef.value?.focus()
  } finally {
    detecting.value = false
  }
}

function goToStep2() {
  formErrors.cluster_id = ''
  formErrors.node_id = ''
  formErrors.port = ''
  if (!form.cluster_id) {
    formErrors.cluster_id = '请选择集群'
    return
  }
  if (!form.node_id) {
    formErrors.node_id = '请选择节点'
    return
  }
  if (manualPortEnabled.value) {
    if (!manualPort.value || manualPort.value < 1 || manualPort.value > 65535) {
      formErrors.port = '请输入有效的端口号（1-65535）'
      return
    }
    form.listen_port = manualPort.value
  } else if (selectedPort.value) {
    form.listen_port = selectedPort.value
  } else if (props.editingProxy) {
    // 编辑模式：未选择新端口则保持原端口不变
    form.listen_port = props.editingProxy.listen_port
  } else {
    formErrors.port = '请选择一个可用端口或启用手动输入'
    return
  }
  currentStep.value = 2
}

// ── Targets ──

function addTarget() {
  form.targets.push({ key: ++targetKey, host: '', port: 80, weight: 100 })
}

function removeTarget(index: number) {
  form.targets.splice(index, 1)
}

// ── DNS Domain Management ──

function addDnsDomain() {
  form.dns_domains.push({
    key: ++targetKey,
    domain: '',
    lb_type: 'roundrobin',
    ttl: 10,
    enableChecks: true,
    checksJson: JSON.stringify({ type: 'http', active: {}, passive: {} }, null, 2),
    targets: [],
  })
}

function removeDnsDomain(index: number) {
  form.dns_domains.splice(index, 1)
}

function addDnsTarget(di: number) {
  form.dns_domains[di].targets.push({ key: ++targetKey, ip: '', port: 53, cidr: '', wan: '' })
}

function removeDnsTarget(di: number, ti: number) {
  form.dns_domains[di].targets.splice(ti, 1)
}

// ── WAN/LAN separation ────────────────────────────────

const dnsWanEnabled = ref(false)
const dnsWanFilterInclude = ref<string[]>([])
const dnsWanFilterExclude = ref<string[]>([])
const wanFilterInput = reactive<{ include: string; exclude: string }>({ include: '', exclude: '' })

function addWanFilter(kind: 'include' | 'exclude') {
  const raw = (kind === 'include' ? wanFilterInput.include : wanFilterInput.exclude).trim()
  if (!raw) return
  if (!isValidIpOrCidr(raw)) {
    wanFilterError.value = `「${raw}」不是合法的 IPv4 地址或网段`
    return
  }
  wanFilterError.value = ''
  const list = kind === 'include' ? dnsWanFilterInclude : dnsWanFilterExclude
  if (!list.value.includes(raw)) {
    list.value.push(raw)
  }
  if (kind === 'include') wanFilterInput.include = ''
  else wanFilterInput.exclude = ''
}

function isValidIpOrCidr(value: string): boolean {
  const m = value.match(/^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(\/(\d{1,2}))?$/)
  if (!m) return false
  const octets = [m[1], m[2], m[3], m[4]].map(Number)
  if (octets.some((o) => o > 255)) return false
  if (m[6] !== undefined) {
    const prefix = Number(m[6])
    if (prefix < 0 || prefix > 32) return false
  }
  return true
}

function removeWanFilter(kind: 'include' | 'exclude', ip: string) {
  const list = kind === 'include' ? dnsWanFilterInclude : dnsWanFilterExclude
  list.value = list.value.filter((x) => x !== ip)
}

function buildDnsConfig(): Record<string, any> {
  const hosts: Record<string, any> = {}
  for (const dom of form.dns_domains) {
    if (!dom.domain.trim()) continue
    const nodes: Record<string, string[]> = {}
    const exportNodes: Record<string, string> = {}
    for (const dt of dom.targets) {
      if (!dt.ip.trim() || !dt.port) continue
      const key = `${dt.ip}:${dt.port}`
      nodes[key] = []
      if (dnsWanEnabled.value && dt.wan && dt.wan.trim()) {
        exportNodes[key] = dt.wan.trim()
      }
    }
    const domainCfg: Record<string, any> = { nodes, type: dom.lb_type }
    if (dnsWanEnabled.value && Object.keys(exportNodes).length > 0) {
      domainCfg.export_nodes = exportNodes
    }
    if (dom.ttl !== undefined && dom.ttl !== null) {
      domainCfg.ttl_valid = dom.ttl
    }
    if (dom.enableChecks && dom.checksJson) {
      try {
        domainCfg.checks = JSON.parse(dom.checksJson)
      } catch {
        /* ignore invalid json */
      }
    }
    hosts[dom.domain.trim()] = domainCfg
  }
  const dnsConfig: Record<string, any> = { hosts }
  if (dnsEnableLog.value) {
    dnsConfig.log_process = { logs: ['logs/process.dns.log'] }
  }
  if (dnsWanEnabled.value) {
    dnsConfig.wan_enabled = true
    if (dnsWanFilterInclude.value.length > 0 || dnsWanFilterExclude.value.length > 0) {
      dnsConfig.wan_filter = {
        include: [...dnsWanFilterInclude.value],
        exclude: [...dnsWanFilterExclude.value],
      }
    }
  }
  return dnsConfig
}

function validateDnsWan(): boolean {
  if (!dnsWanEnabled.value) return true
  const IP_PATTERN_LOCAL = /^(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)$/
  for (const dom of form.dns_domains) {
    if (!dom.domain.trim()) continue
    if (dom.targets.length === 0) return false
    for (const dt of dom.targets) {
      if (!dt.wan || !dt.wan.trim()) return false
      if (!IP_PATTERN_LOCAL.test(dt.wan.trim())) return false
    }
  }
  if (dnsWanFilterInclude.value.length === 0 && dnsWanFilterExclude.value.length === 0) {
    return false
  }
  return true
}

// ── Validation ──

function validateForm(): boolean {
  formErrors.name = ''
  formErrors.targets = ''
  formErrors.dns = ''
  wanFilterError.value = ''
  targetErrors.value = []

  if (!form.name.trim()) {
    formErrors.name = '请输入代理名称'
    return false
  }

  if (form.proxy_type === 'dns') {
    if (form.dns_domains.length === 0) {
      formErrors.dns = '请至少添加一个域名'
      return false
    }
    for (const dom of form.dns_domains) {
      if (!dom.domain.trim()) {
        formErrors.dns = '域名不能为空'
        return false
      }
      if (dom.targets.length === 0) {
        formErrors.dns = `域名 ${dom.domain} 至少需要一个目标节点`
        return false
      }
      for (const dt of dom.targets) {
        if (!dt.ip.trim()) {
          formErrors.dns = `域名 ${dom.domain} 的 IP 不能为空`
          return false
        }
        if (!IP_PATTERN.test(dt.ip)) {
          formErrors.dns = `域名 ${dom.domain} 的 IP 格式不合法`
          return false
        }
        if (!dt.port || dt.port < 1 || dt.port > 65535) {
          formErrors.dns = `域名 ${dom.domain} 的端口不合法`
          return false
        }
      }
    }
    if (dnsWanEnabled.value) {
      for (const dom of form.dns_domains) {
        for (const dt of dom.targets) {
          if (!dt.wan || !dt.wan.trim()) {
            formErrors.dns = `域名 ${dom.domain} 的节点 ${dt.ip} 外网地址必填`
            return false
          }
          if (!IP_PATTERN.test(dt.wan.trim())) {
            formErrors.dns = `域名 ${dom.domain} 的节点 ${dt.ip} 外网地址需为合法 IPv4`
            return false
          }
        }
      }
      if (dnsWanFilterInclude.value.length === 0 && dnsWanFilterExclude.value.length === 0) {
        wanFilterError.value = '外网访问来源过滤至少填写一项（包含或排除）'
        return false
      }
      wanFilterError.value = ''
    }
    return true
  }

  // Normal mode validation
  if (form.targets.length === 0) {
    formErrors.targets = '请至少添加一个目标节点'
    return false
  }

  let valid = true
  const errors: string[] = []
  const seen = new Set<string>()
  form.targets.forEach((t, i) => {
    if (!t.host) {
      errors.push(`第 ${i + 1} 行: 主机地址不能为空`)
      valid = false
    } else {
      const hostResult = validateHost(t.host)
      if (!hostResult.valid) {
        errors.push(`第 ${i + 1} 行: ${hostResult.error}`)
        valid = false
      }
    }
    if (!t.port || t.port < 1 || t.port > 65535) {
      errors.push(`第 ${i + 1} 行: 端口不合法`)
      valid = false
    }
    if (!t.weight || t.weight < 1 || t.weight > 100) {
      errors.push(`第 ${i + 1} 行: 权重不合法`)
      valid = false
    }
    if (t.host && t.port) {
      const key = buildTarget(t.host, t.port)
      if (seen.has(key)) {
        errors.push(`第 ${i + 1} 行: 主机和端口组合重复`)
        valid = false
      }
      seen.add(key)
    }
  })
  targetErrors.value = errors
  return valid
}

// ── Submit ──

async function handleSubmit() {
  if (!validateForm()) return
  // checks 保真（stream-proxy-ux-review-fixes D1）：编辑态从「勾选」改为「不勾选」且原 proxy 有 checks
  // 时，提交前必须确认清除后果；取消则恢复勾选、不提交。
  if (props.editingProxy?.checks && advancedWasOnAtEdit.value && !advancedEnabled.value) {
    showOverlayModal({
      title: '确认清除健康检查',
      content: '将清除该代理的健康检查配置，保存并发布后 Edge 侧健康检查将停止',
      okText: '清除并保存',
      onOk: () => doSubmit(),
      onCancel: () => {
        advancedEnabled.value = true
      },
    })
    return
  }
  await doSubmit()
}

async function doSubmit() {
  submitting.value = true

  try {
    const submitData: Record<string, any> = {
      name: form.name.trim(),
      listen_port: form.listen_port,
      scheme: form.scheme,
      proxy_type: form.proxy_type,
      ref_node_id: form.node_id || undefined,
    }

    if (form.proxy_type === 'dns') {
      if (!validateDnsWan()) {
        formErrors.dns = '内外网分离配置无效：请检查外网映射（内网节点必须在域名节点列表中，且每个域名都需有映射）'
        submitting.value = false
        return
      }
      submitData.scheme = 'udp' // DNS 代理固定 UDP 协议
      submitData.dns_config = buildDnsConfig()
    } else {
      submitData.load_balance = form.load_balance
      submitData.description = form.description.trim()
      submitData.targets = form.targets.map((t) => ({ target: buildTarget(t.host, t.port), weight: t.weight }))
      // 生成日志（幂等：关闭时显式 0，避免 exclude_unset 残留旧值）
      submitData.log_enabled = streamEnableLog.value ? 1 : 0
      if (form.load_balance === 'chash') {
        submitData.hash_on = form.hash_on
        submitData.key = form.key
      }
    }

    if (advancedEnabled.value) {
      submitData.checks = form.checks
      if (form.retries !== undefined) submitData.retries = form.retries
      if (form.retry_timeout !== undefined) submitData.retry_timeout = form.retry_timeout
    } else if (props.editingProxy?.checks) {
      // 已确认清除（handleSubmit 门控）：显式 checks=null 让后端清空（不传=不改）
      submitData.checks = null
    }

    const cid = Number(form.cluster_id)
    const savedName = form.name.trim()
    let savedId: number | null = null
    if (props.editingProxy) {
      savedId = props.editingProxy.id ?? null
      await streamProxyApi.updateStreamProxy(cid, props.editingProxy.id, submitData)
      if (!props.withPublishGuide) message.success(`${resourceLabel.value}已更新`)
    } else {
      const res = await streamProxyApi.createStreamProxy(cid, submitData)
      savedId = res?.data?.id ?? null
      if (!props.withPublishGuide) message.success(`${resourceLabel.value}已创建`)
    }
    emit('saved')
    emit('close')
    if (props.withPublishGuide) {
      // publish-guide 批 4：单通道——保存成功由引导弹窗呈现（save-guide-single-channel），
      // 「立即发布」emit 交调用方打开既有发布确认弹窗（选节点），不自动发布
      showOverlayModal({
        title: '保存成功',
        content: '配置尚未发布，发布后才会推送到 Edge 节点生效。',
        okText: '立即发布',
        cancelText: '稍后',
        onOk: () => {
          emit('publish-requested', { clusterId: cid, proxyId: savedId, name: savedName })
        },
      })
    }
  } catch (e: any) {
    const detail = e.response?.data?.detail
    message.error(typeof detail === 'string' ? detail : '操作失败')
  } finally {
    submitting.value = false
  }
}

/** 弹窗可访问性（modal-a11y-shell）：Esc 只关最上层 + 焦点进/出 */
const dialogEl = ref<HTMLElement | null>(null)
useModalA11y(() => props.visible, handleCancel, dialogEl)

function handleCancel() {
  emit('close')
}

// ── Watch ──

watch(
  () => props.visible,
  async (v) => {
    if (!v) return
    currentStep.value = 1
    hasSearched.value = false
    portError.value = ''
    logLines.value = []
    manualPortEnabled.value = false
    manualPort.value = null
    formErrors.name = ''
    formErrors.cluster_id = ''
    formErrors.node_id = ''
    formErrors.port = ''
    formErrors.targets = ''
    formErrors.dns = ''
    wanFilterError.value = ''
    targetErrors.value = []
    selectedPort.value = null
    dnsWanEnabled.value = false
    dnsWanFilterInclude.value = []
    dnsWanFilterExclude.value = []
    streamEnableLog.value = false

    if (props.editingProxy) {
      const p = props.editingProxy
      form.cluster_id = p.cluster_id
      form.listen_port = p.listen_port
      form.name = p.name
      form.proxy_type = p.proxy_type === 'dns' ? 'dns' : 'normal'
      form.description = p.description || ''
      form.scheme = p.scheme === 'tcp' || p.scheme === 'udp' || p.scheme === 'tls' ? p.scheme : 'tcp'
      form.load_balance = p.load_balance || 'weighted_roundrobin'
      form.hash_on = p.hash_on || 'vars'
      form.key = p.key || 'remote_addr'
      // 生成日志回填（普通类型）：1 = 勾选；0/NULL = 不勾选
      streamEnableLog.value = !!p.log_enabled

      if (form.proxy_type === 'dns') {
        // Load DNS config
        const dc = typeof p.dns_config === 'object' ? p.dns_config : undefined
        const exportNodesMap: Record<string, string> = {}
        if (dc && dc.wan_enabled && dc.hosts) {
          for (const [domain, cfg] of Object.entries(dc.hosts) as [string, any][]) {
            if (cfg.export_nodes) {
              for (const [lan, wan] of Object.entries(cfg.export_nodes) as [string, string][]) {
                exportNodesMap[lan] = wan.includes(':') ? wan.split(':')[0] : wan
              }
            }
          }
        }
        if (dc && dc.hosts) {
          form.dns_domains = Object.entries(dc.hosts).map(([domain, cfg]: [string, any]) => {
            const domainKey = ++targetKey
            const targets = Object.entries(cfg.nodes || {}).map(([ipPort, cidrs]: [string, any]) => {
              const [ip, portStr] = ipPort.split(':')
              return {
                key: ++targetKey,
                ip: ip || '',
                port: portStr ? parseInt(portStr) : 53,
                cidr: Array.isArray(cidrs) ? cidrs.join(', ') : '',
                wan: exportNodesMap[ipPort] || '',
              }
            })
            return {
              key: domainKey,
              domain,
              lb_type: cfg.type || 'roundrobin',
              ttl: cfg.ttl_valid ?? 10,
              enableChecks: !!cfg.checks,
              checksJson: cfg.checks
                ? JSON.stringify(cfg.checks, null, 2)
                : JSON.stringify({ type: 'http', active: {}, passive: {} }, null, 2),
              targets,
            }
          })
        }
        // Load log_process state from existing config
        dnsEnableLog.value = !!(dc && dc.log_process)
        // Load WAN/LAN separation state
        dnsWanEnabled.value = !!(dc && dc.wan_enabled)
        dnsWanFilterInclude.value = dc && dc.wan_filter && dc.wan_filter.include ? [...dc.wan_filter.include] : []
        dnsWanFilterExclude.value = dc && dc.wan_filter && dc.wan_filter.exclude ? [...dc.wan_filter.exclude] : []
      } else {
        form.targets = (p.targets || []).map((t: any) => {
          const parsed = parseTarget(t.target)
          return { key: ++targetKey, host: parsed.host, port: parsed.port, weight: t.weight || 100 }
        })
      }

      // Detect if proxy has advanced config
      form.retries = p.retries ?? undefined
      form.retry_timeout = p.retry_timeout ?? 0
      const isDns = form.proxy_type === 'dns'
      const dfltCheck = isDns ? dnsDefaultChecksJson : defaultChecksJson
      if (p.checks) {
        const c = typeof p.checks === 'string' ? JSON.parse(p.checks) : p.checks
        form.checks = c
        checksJson.value = JSON.stringify(c, null, 2)
      } else {
        form.checks = JSON.parse(dfltCheck) as Record<string, unknown>
        checksJson.value = dfltCheck
      }
      const hasChecks = p.checks && JSON.stringify(form.checks) !== dfltCheck
      const hasRetries = p.retries !== undefined && p.retries !== null
      // retry_timeout 为 null 是 API 常态（未配置过高级配置的代理）——null 不算已配置
      const hasRetryTimeout = p.retry_timeout !== undefined && p.retry_timeout !== null && p.retry_timeout !== 0
      advancedEnabled.value = !!(hasChecks || hasRetries || hasRetryTimeout)
      advancedWasOnAtEdit.value = advancedEnabled.value

      try {
        nodes.value = await fetchAllClusterNodes(p.cluster_id)
        // 恢复保存的参考节点；无记录时保持空让用户手动选择
        if (p.ref_node_id) {
          form.node_id = p.ref_node_id
        } else {
          form.node_id = ''
        }
      } catch {
        nodes.value = []
      }

      // 编辑直达配置步（stream-proxy-ux-review-fixes D5 / P3-3）：摘要条可回第 1 步
      currentStep.value = 2
    } else {
      form.cluster_id = ''
      form.node_id = ''
      form.listen_port = 0
      form.name = ''
      form.description = ''
      form.proxy_type = props.defaultProxyType || 'normal'
      form.scheme = 'tcp'
      form.load_balance = 'weighted_roundrobin'
      form.hash_on = 'vars'
      form.key = 'remote_addr'
      form.targets = [{ key: ++targetKey, host: '', port: 80, weight: 100 }]
      form.dns_domains = []
      form.retries = undefined
      form.retry_timeout = 0
      form.checks = JSON.parse(defaultChecksJson) as Record<string, unknown>
      checksJson.value = defaultChecksJson
      advancedEnabled.value = false
      dnsEnableLog.value = false
      dnsWanEnabled.value = false
      dnsWanFilterInclude.value = []
      dnsWanFilterExclude.value = []
      wanFilterInput.include = ''
      wanFilterInput.exclude = ''
      nodes.value = []
      ports.value = []
    }
  },
)
</script>

<style scoped>
/* ── WAN filter tags ── */
.wan-filter-tag {
  display: inline-flex;
  align-items: center;
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 10px;
  background: oklch(55% 0.18 280 / 12%);
  color: oklch(40% 0.18 280);
  border: 1px solid oklch(55% 0.18 280 / 20%);
}
.wan-filter-tag-exclude {
  background: oklch(55% 0.18 45 / 12%);
  color: oklch(50% 0.18 45);
  border-color: oklch(55% 0.18 45 / 20%);
}
/* ── Step Indicator ── */
.spwf-steps {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px 20px 0;
  gap: 0;
}
.spwf-step {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
}
.spwf-circle {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 600;
  font-family: var(--font-mono);
  border: 2px solid var(--border);
  color: var(--muted);
  background: var(--surface);
  transition: all 0.2s;
}
.spwf-step.active .spwf-circle {
  border-color: var(--accent);
  color: var(--accent);
  background: var(--accent-bg);
}
.spwf-step.done .spwf-circle {
  border-color: var(--accent);
  background: var(--accent);
  color: #fff;
}
.spwf-check {
  font-size: 14px;
}
.spwf-label {
  font-size: 12px;
  color: var(--muted);
  font-weight: 500;
}
.spwf-step.active .spwf-label {
  color: var(--fg);
}
.spwf-connector {
  width: 80px;
  height: 2px;
  background: var(--border);
  margin: 0 12px;
  margin-bottom: 28px;
  transition: background 0.2s;
}
.spwf-connector.done {
  background: var(--accent);
}

/* ── SSE Log Panel ── */
.spwf-log {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 10px 14px;
  margin-bottom: 12px;
  max-height: 120px;
  overflow-y: auto;
  font-family: var(--font-mono);
  font-size: 11px;
  line-height: 1.6;
  color: var(--muted);
}

/* ── Port Grid ── */
.spwf-port-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(100px, 1fr));
  gap: 8px;
  margin-top: 8px;
}
.spwf-port-card {
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 10px 8px;
  text-align: center;
  transition: all 0.15s;
  background: var(--surface);
  user-select: none;
}
.spwf-port-available {
  cursor: pointer;
}
.spwf-port-available:hover {
  border-color: var(--accent);
  box-shadow: 0 0 0 2px var(--accent-bg);
}
.spwf-port-inuse {
  background: var(--danger-bg);
  opacity: 0.65;
  cursor: not-allowed;
}
.spwf-port-noconfig {
  background: var(--bg);
  opacity: 0.5;
  cursor: not-allowed;
}
.spwf-port-selected {
  border-color: var(--accent);
  background: var(--accent-faint);
  box-shadow: 0 0 0 2px var(--accent-mid);
}
.spwf-port-number {
  font-size: 16px;
  font-weight: 700;
  font-family: var(--font-mono);
  color: var(--fg);
  margin-bottom: 4px;
}
.spwf-port-status {
  margin-bottom: 2px;
}
.spwf-port-badge {
  display: inline-flex;
  padding: 1px 6px;
  border-radius: 8px;
  font-size: 11px;
  font-weight: 600;
  font-family: var(--font-mono);
}
.spwf-port-usedby {
  font-size: 11px;
  color: var(--muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* ── Scheme Toggle ── */
.spwf-toggle {
  display: flex;
  align-items: center;
  gap: 0;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  overflow: hidden;
  width: fit-content;
}
.spwf-toggle-btn {
  padding: 6px 18px;
  border: none;
  background: var(--surface);
  color: var(--muted);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.15s;
  font-family: var(--font-body);
}
.spwf-toggle-btn:first-child {
  border-right: 1px solid var(--border);
}
.spwf-toggle-btn.active {
  background: var(--accent);
  color: #fff;
}

/* ── Targets Table ── */
.spwf-targets-box {
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  overflow: hidden;
}
.spwf-target-header {
  display: flex;
  gap: 8px;
  padding: 8px 8px;
  background: oklch(97% 0.005 250);
  border-bottom: 1px solid var(--border);
}
.spwf-th-cell {
  font-size: 11px;
  font-weight: 600;
  color: var(--muted);
}
.spwf-target-row {
  display: flex;
  gap: 8px;
  padding: 6px 8px;
  align-items: center;
  border-bottom: 1px solid var(--border);
}
.spwf-target-row:last-child {
  border-bottom: none;
}
.spwf-target-errors {
  padding: 6px 8px;
  border-bottom: 1px solid var(--border);
}
.spwf-add-target {
  width: 100%;
  border: 1px dashed var(--border) !important;
  border-radius: 0 !important;
  padding: 6px !important;
  font-size: 12px !important;
}

/* ── Advanced Config ── */
.spwf-advanced {
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 16px;
  background: var(--surface);
  margin-bottom: 16px;
}
.spwf-advanced-flash {
  animation: spwf-adv-flash 1.2s ease-out;
}
@keyframes spwf-adv-flash {
  0% {
    background: color-mix(in srgb, var(--accent) 18%, var(--surface));
  }
  100% {
    background: var(--surface);
  }
}
.spwf-edit-summary {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--muted);
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 8px 12px;
  margin-bottom: 12px;
}
.spwf-edit-summary-edit {
  color: var(--accent);
  cursor: pointer;
  text-decoration: underline;
}

/* ── Protocol Badge (DNS fixed) ── */
.spwf-protocol-badge {
  display: inline-flex;
  padding: 6px 18px;
  border-radius: var(--radius-md);
  background: var(--accent);
  color: #fff;
  font-size: 13px;
  font-weight: 500;
  font-family: var(--font-body);
  border: 1px solid var(--accent);
}

/* ── Protocol Radio Cards (normal: TCP/UDP/TLS) ── */
.spwf-protocol-radio {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}
.spwf-protocol-card {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 10px 14px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface);
  cursor: pointer;
  min-width: 140px;
  transition:
    border-color 0.2s,
    box-shadow 0.2s;
}
.spwf-protocol-card:hover {
  border-color: var(--accent);
}
.spwf-protocol-card.active {
  border-color: var(--accent);
  box-shadow: 0 0 0 1px var(--accent) inset;
  background: var(--accent-faint);
}
.spwf-protocol-input {
  position: absolute;
  opacity: 0;
  pointer-events: none;
}
.spwf-protocol-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--fg);
}
.spwf-protocol-desc {
  font-size: 11px;
  color: var(--muted);
  line-height: 1.4;
}

/* ── Checkbox ── */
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

/* ── Form overrides ── */
.form-row {
  display: flex;
  gap: 16px;
  margin-bottom: 0;
}
.form-row .form-group {
  flex: 1;
}
.input-error {
  border-color: var(--danger) !important;
}
</style>
