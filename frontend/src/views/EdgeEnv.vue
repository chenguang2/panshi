<template>
  <div class="ee-page">
    <PageHeader
      :title="isExpert ? 'edge.env 高级配置' : 'edge.env 配置'"
      :description="
        isExpert ? '全量 edge.env 配置项的结构化编辑（专家模式）' : '远程读取、编辑和部署 Edge 网关的 edge.env 配置文件'
      "
    >
      <template #stats>
        <span v-if="isExpert" class="ee-pill accent">专家模式</span>
      </template>
      <template #actions>
        <button class="btn btn-secondary" @click="showVersionManagement" :disabled="!activeClusterId">版本管理</button>
        <button class="btn btn-primary" @click="onPublishClick" :disabled="!activeClusterId || !allNodes.length">
          <StrokeIcon name="upload" :size="13" />发布
        </button>
      </template>
    </PageHeader>

    <div class="ee-workbench">
      <aside class="ee-rail">
        <div class="ee-rail-head">
          <div class="ee-rail-label">集群</div>
          <ClusterSelect
            :model-value="activeClusterId"
            :clusters="clusters"
            style="width: 100%"
            @change="onASelectClusterChange"
          />
        </div>
        <div class="ee-rail-body">
          <div class="ee-rail-label">
            <span>节点</span>
            <span class="ee-pill muted">{{ nodes.length }} 台</span>
          </div>
          <div v-if="nodes.length" class="ee-node-list">
            <div
              v-for="n in nodes"
              :key="n.id"
              class="ee-node-card"
              :class="{ active: String(selectedNodeId) === String(n.id), offline: n.status !== 1 }"
            >
              <button
                type="button"
                class="ee-node-select"
                :aria-pressed="String(selectedNodeId) === String(n.id)"
                @click="onNodeCardClick(n)"
              >
                <span class="ee-node-top">
                  <span class="ee-node-ip">{{ n.ip }}:{{ n.management_port }}</span>
                  <span class="ee-pill" :class="n.status === 1 ? 'ok' : 'muted'">{{
                    n.status === 1 ? '在线' : '离线'
                  }}</span>
                </span>
                <span class="ee-node-sub">
                  <span class="ee-dot" :class="n.status === 1 ? 'ok' : 'idle'"></span>
                  <template v-if="n.status !== 1">离线</template>
                  <template v-else>
                    在线 ·
                    <template v-if="nodeReadTimes[String(n.id)]">本会话读取 {{ nodeReadTimes[String(n.id)] }}</template>
                    <template v-else>未读取</template>
                  </template>
                </span>
                <span class="ee-node-path" :title="n.edge_path || ''">{{ n.edge_path || '未记录 Edge 路径' }}</span>
              </button>
              <button
                v-if="String(selectedNodeId) === String(n.id)"
                type="button"
                class="btn btn-secondary btn-sm ee-node-read"
                :disabled="readStreaming"
                :title="n.status === 1 ? `读取选中节点 ${n.ip} 的 edge.env` : `${n.ip} 离线，无法读取`"
                @click.stop="startReadTemplate"
              >
                <StrokeIcon name="rotate" :size="12" />{{ readStreaming ? '读取中...' : '读取配置' }}
              </button>
            </div>
          </div>
          <div v-else class="ee-rail-empty">{{ activeClusterId ? '暂无节点' : '请先选择集群' }}</div>
        </div>
        <div class="ee-rail-foot">
          读取 / 发布仍走 SSH；节点状态与其读取时间仅用于当前页面<br />
          <code>{{ selectedNodePath || '—' }}</code>
        </div>
      </aside>

      <section class="ee-center">
        <div class="ee-tabs">
          <button type="button" class="ee-tab" :class="{ active: activeTab === 'form' }" @click="activeTab = 'form'">
            {{ isExpert ? '全部参数' : '常用配置' }}
          </button>
          <button type="button" class="ee-tab" :class="{ active: activeTab === 'yaml' }" @click="activeTab = 'yaml'">
            YAML 原文<span v-if="yamlLineCount" class="ee-tab-badge">{{ yamlLineCount }}</span>
          </button>
          <span class="ee-tabs-meta">
            来源 <b>{{ contentSource?.label || '—' }}</b> · 读取于 {{ statusReadAtText || '—' }}
          </span>
          <button
            v-if="!isExpert && structure && activeTab === 'form'"
            type="button"
            class="btn btn-secondary btn-sm ee-sections-toggle"
            data-test="edge-collapse-all"
            @click="onToggleAllSections"
          >
            {{ anySectionExpanded ? '全部收起' : '全部展开' }}
          </button>
        </div>

        <div v-if="limitWarning" class="ee-warn-bar" data-test="edge-limit-hint">
          <StrokeIcon name="warning" :size="14" />
          <span>
            {{ limitWarning
            }}<button type="button" class="ee-link ee-align-limit" @click="onAlignLimit">
              按平台对齐 {{ platformLimitMb }}m
            </button>
          </span>
        </div>

        <div class="ee-workspace">
          <div v-if="!activeClusterId" class="ee-empty ee-empty-pad">
            <div class="ee-empty-text">请先选择一个集群</div>
          </div>
          <div v-else-if="noActiveNodes" class="ee-empty ee-empty-pad">
            <div class="ee-empty-text">当前集群无节点，无法管理 edge.env</div>
            <div class="ee-empty-sub">请先在集群管理中为该集群添加节点</div>
          </div>
          <template v-else>
            <div v-if="!editorContent && !readStreaming" class="ee-empty-card">
              <div class="ee-empty-card-title">开始使用</div>
              <div class="ee-guide-line">① 在左侧选择集群与节点</div>
              <div class="ee-guide-line">② 在左侧选中节点后点击「读取配置」载入当前配置</div>
              <div class="ee-guide-line">
                ③ 在{{ isExpert ? '全部参数' : '常用配置' }}或 YAML 原文中修改后点击「发布」
              </div>
            </div>
            <template v-else>
              <template v-if="activeTab === 'form'">
                <EdgeEnvExpertForm
                  v-if="isExpert"
                  ref="expertFormRef"
                  v-model="editorContent"
                  :structure="structure"
                  @go-yaml="activeTab = 'yaml'"
                />
                <div v-else-if="!structure" class="ee-struct-fallback">
                  <div class="ee-struct-fallback-title">无法结构化解析当前配置</div>
                  <div class="ee-struct-fallback-desc">
                    YAML 语法错误或缺少 deploy.http.edge / deploy.http.admin 的 listen 必需结构，请前往 YAML 原文编辑。
                  </div>
                  <button type="button" class="btn btn-secondary btn-sm ee-goto-yaml" @click="activeTab = 'yaml'">
                    前往 YAML 原文
                  </button>
                </div>
                <div v-else class="ee-form ee-structured">
                  <section
                    class="ee-section"
                    data-section="http"
                    :class="{ 'ee-section-flash': highlightSection === 'http', collapsed: isSectionCollapsed('http') }"
                  >
                    <div
                      class="ee-section-head"
                      role="button"
                      tabindex="0"
                      :aria-expanded="!isSectionCollapsed('http')"
                      @click="toggleSection('http')"
                      @keydown.enter.prevent="toggleSection('http')"
                      @keydown.space.prevent="toggleSection('http')"
                    >
                      <div>
                        <h3><span class="ee-chev" aria-hidden="true">▾</span>HTTP 层 <code>deploy.http</code></h3>
                        <p>对外服务（edge）与管理面 API（admin）的监听端口</p>
                      </div>
                      <span class="ee-section-meta"
                        >对外 {{ summaryCounts.httpEdge }} · 管理 {{ summaryCounts.httpAdmin }} · include
                        {{ summaryCounts.customInclude }}</span
                      >
                    </div>
                    <div class="ee-section-body">
                      <div class="ee-subhead">对外监听 <code>edge.listen</code></div>
                      <div class="ee-listen-list">
                        <div v-for="(item, i) in structure.httpEdge" :key="'http-edge-' + i" class="ee-listen-row">
                          <span class="ee-row-no">{{ i + 1 }}</span>
                          <input
                            class="ee-input ee-addr-input"
                            data-target="httpEdge"
                            :data-index="i"
                            :value="item.addr"
                            placeholder="0.0.0.0:16610"
                            aria-label="HTTP 对外监听地址"
                            @change="onListenAddrChange"
                          />
                          <span class="ee-proto-badge" :class="{ https: item.ssl }">{{
                            item.ssl ? 'HTTPS' : 'HTTP'
                          }}</span>
                          <span class="ee-row-spacer"></span>
                          <label class="ee-toggle" :class="{ on: item.ssl }">
                            <span>SSL</span>
                            <input
                              type="checkbox"
                              class="ee-switch ee-flag-input"
                              data-target="httpEdge"
                              data-flag="ssl"
                              :data-index="i"
                              :checked="item.ssl"
                              aria-label="SSL"
                              @change="onListenFlagChange"
                            />
                          </label>
                          <button
                            type="button"
                            class="ee-icon-btn danger ee-remove-listen"
                            data-target="httpEdge"
                            :data-index="i"
                            :disabled="structure.httpEdge.length <= 1"
                            title="移除"
                            aria-label="移除监听"
                            @click="onRemoveListen('httpEdge', i)"
                          >
                            <StrokeIcon name="trash" :size="12" />
                          </button>
                        </div>
                        <div v-if="!structure.httpEdge.length" class="ee-field-hint ee-listen-empty">未配置监听</div>
                      </div>
                      <button
                        type="button"
                        class="ee-add-btn"
                        data-add-listen="httpEdge"
                        @click="onAddListen('httpEdge')"
                      >
                        ＋ 添加对外监听
                      </button>

                      <div class="ee-subhead ee-subhead-spaced">管理面监听 <code>admin.listen</code></div>
                      <div class="ee-listen-list">
                        <div v-for="(item, i) in structure.httpAdmin" :key="'http-admin-' + i" class="ee-listen-row">
                          <span class="ee-row-no">{{ i + 1 }}</span>
                          <input
                            class="ee-input ee-addr-input"
                            data-target="httpAdmin"
                            :data-index="i"
                            :value="item.addr"
                            placeholder="0.0.0.0:16620"
                            aria-label="管理面监听地址"
                            @change="onListenAddrChange"
                          />
                          <span class="ee-proto-badge">HTTP</span>
                          <span class="ee-row-spacer"></span>
                          <button
                            type="button"
                            class="ee-icon-btn danger ee-remove-listen"
                            data-target="httpAdmin"
                            :data-index="i"
                            :disabled="structure.httpAdmin.length <= 1"
                            title="移除"
                            aria-label="移除监听"
                            @click="onRemoveListen('httpAdmin', i)"
                          >
                            <StrokeIcon name="trash" :size="12" />
                          </button>
                        </div>
                        <div v-if="!structure.httpAdmin.length" class="ee-field-hint ee-listen-empty">未配置监听</div>
                      </div>
                      <button
                        type="button"
                        class="ee-add-btn"
                        data-add-listen="httpAdmin"
                        @click="onAddListen('httpAdmin')"
                      >
                        ＋ 添加管理面监听
                      </button>

                      <div class="ee-limit-row">
                        <div>
                          <label for="ee-admin-limit">管理面上传上限 <code>client_max_body_size</code></label>
                          <div class="hint">Edge 上传 zip 走管理面，仅 <code>deploy.http.admin</code> 下的值生效</div>
                        </div>
                        <div class="ee-limit-control">
                          <input
                            id="ee-admin-limit"
                            class="ee-input ee-limit-input"
                            :value="structure.adminLimit ?? ''"
                            placeholder="未配置"
                            aria-label="管理面上传上限"
                            @change="onLimitChange"
                          />
                          <span v-if="limitHint" class="ee-pill" :class="limitHint.sufficient ? 'ok' : 'warn'">
                            {{ limitHint.sufficient ? '已满足平台' : `低于平台 ${platformLimitMb}MB` }}
                          </span>
                        </div>
                      </div>

                      <div class="ee-subhead ee-subhead-spaced">
                        自定义 include <code>deploy.http.custom.include</code>
                      </div>
                      <div v-if="structure.httpCustomInclude.length" class="ee-listen-list">
                        <div
                          v-for="(file, i) in structure.httpCustomInclude"
                          :key="'http-custom-' + i"
                          class="ee-listen-row"
                        >
                          <span class="ee-row-no">{{ i + 1 }}</span>
                          <input
                            class="ee-input ee-custom-include-input"
                            data-target="httpCustomInclude"
                            :data-index="i"
                            :value="file"
                            placeholder="site/nginx_server.conf"
                            aria-label="自定义 include 文件"
                            @change="onCustomIncludeChange"
                          />
                          <span class="ee-proto-badge">CONF</span>
                          <span class="ee-row-spacer"></span>
                          <button
                            type="button"
                            class="ee-icon-btn danger ee-remove-custom-include"
                            :data-index="i"
                            title="移除"
                            aria-label="移除自定义 include"
                            @click="onRemoveCustomInclude(i)"
                          >
                            <StrokeIcon name="trash" :size="12" />
                          </button>
                        </div>
                      </div>
                      <div v-else class="ee-field-hint ee-listen-empty">未配置自定义 include</div>
                      <button type="button" class="ee-add-btn ee-add-custom-include" @click="onAddCustomInclude">
                        ＋ 添加 include 文件
                      </button>
                    </div>
                  </section>

                  <section
                    class="ee-section"
                    data-section="stream"
                    :class="{
                      'ee-section-flash': highlightSection === 'stream',
                      collapsed: isSectionCollapsed('stream'),
                    }"
                  >
                    <div
                      class="ee-section-head"
                      role="button"
                      tabindex="0"
                      :aria-expanded="!isSectionCollapsed('stream')"
                      @click="toggleSection('stream')"
                      @keydown.enter.prevent="toggleSection('stream')"
                      @keydown.space.prevent="toggleSection('stream')"
                    >
                      <div>
                        <h3><span class="ee-chev" aria-hidden="true">▾</span>四层代理 <code>deploy.stream</code></h3>
                        <p>TCP / UDP 监听端口</p>
                      </div>
                      <span class="ee-section-meta">{{ summaryCounts.streamEdge }} 条监听</span>
                    </div>
                    <div class="ee-section-body">
                      <div class="ee-listen-list">
                        <div v-for="(item, i) in structure.streamEdge" :key="'stream-edge-' + i" class="ee-listen-row">
                          <span class="ee-row-no">{{ i + 1 }}</span>
                          <input
                            class="ee-input ee-addr-input"
                            data-target="streamEdge"
                            :data-index="i"
                            :value="item.addr"
                            placeholder="0.0.0.0:53"
                            aria-label="四层监听地址"
                            @change="onListenAddrChange"
                          />
                          <span class="ee-proto-badge" :class="{ udp: item.udp }">{{ item.udp ? 'UDP' : 'TCP' }}</span>
                          <span class="ee-row-spacer"></span>
                          <label class="ee-toggle" :class="{ on: item.udp }">
                            <span>UDP</span>
                            <input
                              type="checkbox"
                              class="ee-switch ee-flag-input"
                              data-target="streamEdge"
                              data-flag="udp"
                              :data-index="i"
                              :checked="item.udp"
                              aria-label="UDP"
                              @change="onListenFlagChange"
                            />
                          </label>
                          <button
                            type="button"
                            class="ee-icon-btn danger ee-remove-listen"
                            data-target="streamEdge"
                            :data-index="i"
                            :disabled="structure.streamEdge.length <= 1"
                            title="移除"
                            aria-label="移除监听"
                            @click="onRemoveListen('streamEdge', i)"
                          >
                            <StrokeIcon name="trash" :size="12" />
                          </button>
                        </div>
                        <div v-if="!structure.streamEdge.length" class="ee-field-hint ee-listen-empty">
                          未配置四层监听
                        </div>
                      </div>
                      <button
                        type="button"
                        class="ee-add-btn"
                        data-add-listen="streamEdge"
                        @click="onAddListen('streamEdge')"
                      >
                        ＋ 添加四层监听
                      </button>
                    </div>
                  </section>

                  <section
                    class="ee-section"
                    data-section="plugins"
                    :class="{
                      'ee-section-flash': highlightSection === 'plugins',
                      collapsed: isSectionCollapsed('plugins'),
                    }"
                  >
                    <div
                      class="ee-section-head"
                      role="button"
                      tabindex="0"
                      :aria-expanded="!isSectionCollapsed('plugins')"
                      @click="toggleSection('plugins')"
                      @keydown.enter.prevent="toggleSection('plugins')"
                      @keydown.space.prevent="toggleSection('plugins')"
                    >
                      <div>
                        <h3><span class="ee-chev" aria-hidden="true">▾</span>插件开关</h3>
                        <p>按模块分组控制 Edge 进程内的插件启用状态</p>
                      </div>
                      <span class="ee-section-meta">{{ pluginCounts.enabled }} 项启用</span>
                    </div>
                    <div class="ee-section-body">
                      <div class="ee-plugin-grid">
                        <div v-for="grp in pluginGroups" :key="grp.key" class="ee-plugin-group">
                          <div class="ee-plugin-title">
                            {{ grp.label }} · <code>{{ grp.key }}</code>
                          </div>
                          <div
                            v-if="!grp.items.length && pendingPluginGroup !== grp.key"
                            class="ee-field-hint ee-plugin-empty"
                          >
                            未配置
                          </div>
                          <div
                            v-for="(p, i) in grp.items"
                            :key="grp.key + '-' + p.name"
                            class="ee-plugin-row"
                            :class="{ 'ee-plugin-row-advanced': p.rawKind !== 'boolean' }"
                          >
                            <span class="ee-row-no">{{ i + 1 }}</span>
                            <input
                              class="ee-input ee-plugin-name-input"
                              :data-plugin-group="grp.key"
                              :data-plugin-old-name="p.name"
                              :value="p.name"
                              :aria-label="`${grp.label}插件名`"
                              @change="onPluginRename(grp.key, p.name, $event)"
                            />
                            <template v-if="p.rawKind === 'boolean'">
                              <span class="ee-plugin-desc">{{ p.enabled ? '启用' : '停用' }}</span>
                              <input
                                type="checkbox"
                                class="ee-switch ee-plugin-switch"
                                :data-plugin-group="grp.key"
                                :data-plugin-name="p.name"
                                :checked="p.enabled"
                                :aria-label="p.name"
                                @change="onPluginSwitchChange"
                              />
                            </template>
                            <template v-else>
                              <div class="ee-plugin-advanced-meta">
                                <span class="ee-pill warn ee-plugin-advanced" :title="String(p.rawDisplay || '')"
                                  >高级写法：{{ p.rawDisplay }}</span
                                >
                                <span class="ee-plugin-desc">请在 YAML 原文中编辑</span>
                              </div>
                            </template>
                            <button
                              type="button"
                              class="ee-icon-btn danger ee-remove-plugin"
                              :data-plugin-group="grp.key"
                              :data-plugin-name="p.name"
                              title="移除"
                              :aria-label="`移除插件 ${p.name}`"
                              @click="onRemovePlugin(grp.key, p.name)"
                            >
                              <StrokeIcon name="trash" :size="12" />
                            </button>
                          </div>
                          <div v-if="pendingPluginGroup === grp.key" class="ee-plugin-row ee-plugin-pending-row">
                            <span class="ee-row-no">{{ grp.items.length + 1 }}</span>
                            <input
                              :ref="setPendingPluginInputRef"
                              v-model="pendingPluginName"
                              class="ee-input ee-plugin-name-input ee-plugin-pending-input"
                              :data-plugin-group="grp.key"
                              placeholder="插件名，如 log_process"
                              aria-label="新插件名"
                              @keydown.enter.prevent="onConfirmPendingPlugin"
                              @keydown.esc.prevent="onCancelPendingPlugin"
                              @blur="onPendingPluginBlur"
                            />
                            <span class="ee-plugin-desc">启用</span>
                            <button
                              type="button"
                              class="ee-icon-btn ee-plugin-confirm"
                              title="确认"
                              aria-label="确认添加插件"
                              @mousedown.prevent
                              @click="onConfirmPendingPlugin"
                            >
                              <StrokeIcon name="check" :size="12" />
                            </button>
                            <button
                              type="button"
                              class="ee-icon-btn danger ee-plugin-cancel"
                              title="取消"
                              aria-label="取消添加插件"
                              @mousedown.prevent
                              @click="onCancelPendingPlugin"
                            >
                              ×
                            </button>
                            <div v-if="pendingPluginError" class="ee-plugin-pending-error">
                              {{ pendingPluginError }}
                            </div>
                          </div>
                          <button
                            type="button"
                            class="ee-add-btn ee-add-plugin"
                            :data-plugin-group="grp.key"
                            @click="onBeginAddPlugin(grp.key)"
                          >
                            ＋ 添加{{ grp.label }}
                          </button>
                        </div>
                      </div>
                    </div>
                  </section>

                  <section
                    class="ee-section"
                    data-section="logrotate"
                    :class="{
                      'ee-section-flash': highlightSection === 'logrotate',
                      collapsed: isSectionCollapsed('logrotate'),
                    }"
                  >
                    <div
                      class="ee-section-head"
                      role="button"
                      tabindex="0"
                      :aria-expanded="!isSectionCollapsed('logrotate')"
                      @click="toggleSection('logrotate')"
                      @keydown.enter.prevent="toggleSection('logrotate')"
                      @keydown.space.prevent="toggleSection('logrotate')"
                    >
                      <div>
                        <h3>
                          <span class="ee-chev" aria-hidden="true">▾</span>日志轮转 <code>plugin_attr.log_rotate</code>
                        </h3>
                        <p>插件日志的轮转周期、保留份数与压缩策略</p>
                      </div>
                      <span class="ee-section-meta">
                        {{ structure.logRotate ? `${structure.logRotate.logs.length} 条按日志覆盖` : '未配置' }}
                      </span>
                    </div>
                    <div class="ee-section-body">
                      <div v-if="!structure.logRotate" class="ee-inline-empty">
                        <span class="ee-field-hint">当前配置未包含日志轮转策略（plugin_attr.log_rotate）</span>
                        <button type="button" class="ee-add-btn ee-enable-logrotate" @click="onEnableLogRotate">
                          ＋ 启用日志轮转配置
                        </button>
                      </div>
                      <template v-else>
                        <div class="ee-kv-grid">
                          <label
                            class="ee-toggle ee-logrotate-enable-toggle"
                            :class="{ on: structure.logRotate.enable }"
                          >
                            <span>启用日志轮转 <code>enable</code></span>
                            <input
                              type="checkbox"
                              class="ee-switch ee-logrotate-enable"
                              data-logrotate-bool="enable"
                              :checked="structure.logRotate.enable"
                              aria-label="启用日志轮转"
                              @change="onLogRotateFieldChange"
                            />
                          </label>
                          <label class="ee-kv-field">
                            轮转周期 <code>interval</code>
                            <input
                              class="ee-input ee-logrotate-interval"
                              data-logrotate-field="interval"
                              :value="structure.logRotate.interval"
                              placeholder="1h"
                              aria-label="轮转周期"
                              @change="onLogRotateFieldChange"
                            />
                          </label>
                          <label class="ee-kv-field">
                            保留份数 <code>rotate</code>
                            <input
                              class="ee-input ee-brief-input ee-logrotate-rotate"
                              data-logrotate-field="rotate"
                              :value="structure.logRotate.rotate"
                              placeholder="6"
                              aria-label="保留份数"
                              @change="onLogRotateFieldChange"
                            />
                          </label>
                          <label class="ee-toggle" :class="{ on: structure.logRotate.compress }">
                            <span>压缩 compress</span>
                            <input
                              type="checkbox"
                              class="ee-switch ee-logrotate-compress"
                              data-logrotate-bool="compress"
                              :checked="structure.logRotate.compress"
                              aria-label="压缩"
                              @change="onLogRotateFieldChange"
                            />
                          </label>
                          <label class="ee-toggle" :class="{ on: structure.logRotate.compressDelay }">
                            <span>延迟压缩 compress_delay</span>
                            <input
                              type="checkbox"
                              class="ee-switch ee-logrotate-compress-delay"
                              data-logrotate-bool="compressDelay"
                              :checked="structure.logRotate.compressDelay"
                              aria-label="延迟压缩"
                              @change="onLogRotateFieldChange"
                            />
                          </label>
                        </div>
                        <div class="ee-subhead ee-subhead-spaced">按日志覆盖 <code>logs</code></div>
                        <div class="ee-listen-list">
                          <div
                            v-for="(lg, i) in structure.logRotate.logs"
                            :key="'logrotate-' + lg.path"
                            class="ee-listen-row"
                          >
                            <span class="ee-row-no">{{ i + 1 }}</span>
                            <input
                              class="ee-input ee-log-path-input"
                              :value="lg.path"
                              :data-path="lg.path"
                              aria-label="日志路径"
                              @change="onRenameLogRotateLog"
                            />
                            <span class="ee-mini-label">interval</span>
                            <input
                              class="ee-input ee-brief-input ee-log-interval-input"
                              :data-path="lg.path"
                              data-logrotate-log-field="interval"
                              :value="lg.interval"
                              placeholder="1d"
                              aria-label="日志轮转周期"
                              @change="onLogRotateLogFieldChange"
                            />
                            <span class="ee-mini-label">rotate</span>
                            <input
                              class="ee-input ee-brief-input ee-log-rotate-input"
                              :data-path="lg.path"
                              data-logrotate-log-field="rotate"
                              :value="lg.rotate"
                              placeholder="30"
                              aria-label="日志保留份数"
                              @change="onLogRotateLogFieldChange"
                            />
                            <label class="ee-toggle" :class="{ on: lg.enable }">
                              <span>启用</span>
                              <input
                                type="checkbox"
                                class="ee-switch ee-log-enable"
                                :data-path="lg.path"
                                data-logrotate-log-field="enable"
                                :checked="lg.enable"
                                aria-label="启用日志覆盖"
                                @change="onLogRotateLogFieldChange"
                              />
                            </label>
                            <label class="ee-toggle" :class="{ on: lg.compress }">
                              <span>压缩</span>
                              <input
                                type="checkbox"
                                class="ee-switch ee-log-compress"
                                :data-path="lg.path"
                                data-logrotate-log-field="compress"
                                :checked="lg.compress"
                                aria-label="日志压缩"
                                @change="onLogRotateLogFieldChange"
                              />
                            </label>
                            <label class="ee-toggle" :class="{ on: lg.compressDelay }">
                              <span>延迟压缩</span>
                              <input
                                type="checkbox"
                                class="ee-switch ee-log-compress-delay"
                                :data-path="lg.path"
                                data-logrotate-log-field="compressDelay"
                                :checked="lg.compressDelay"
                                aria-label="日志延迟压缩"
                                @change="onLogRotateLogFieldChange"
                              />
                            </label>
                            <span class="ee-row-spacer"></span>
                            <button
                              type="button"
                              class="ee-icon-btn danger ee-remove-logrotate-log"
                              :data-path="lg.path"
                              title="移除"
                              aria-label="移除日志覆盖"
                              @click="onRemoveLogRotateLog(lg.path)"
                            >
                              <StrokeIcon name="trash" :size="12" />
                            </button>
                          </div>
                          <div v-if="!structure.logRotate.logs.length" class="ee-field-hint ee-listen-empty">
                            未配置按日志覆盖
                          </div>
                        </div>
                        <button type="button" class="ee-add-btn ee-add-logrotate-log" @click="onAddLogRotateLog">
                          ＋ 添加单日志覆盖
                        </button>
                      </template>
                    </div>
                  </section>

                  <section
                    class="ee-section"
                    data-section="trusted"
                    :class="{
                      'ee-section-flash': highlightSection === 'trusted',
                      collapsed: isSectionCollapsed('trusted'),
                    }"
                  >
                    <div
                      class="ee-section-head"
                      role="button"
                      tabindex="0"
                      :aria-expanded="!isSectionCollapsed('trusted')"
                      @click="toggleSection('trusted')"
                      @keydown.enter.prevent="toggleSection('trusted')"
                      @keydown.space.prevent="toggleSection('trusted')"
                    >
                      <div>
                        <h3>
                          <span class="ee-chev" aria-hidden="true">▾</span>受信地址 <code>edge.trusted.addrs</code>
                        </h3>
                        <p>允许访问 Edge 受信代理接口的来源地址（CIDR）</p>
                      </div>
                      <span class="ee-section-meta">{{ structure.trustedAddrs.length }} 条</span>
                    </div>
                    <div class="ee-section-body">
                      <div v-if="structure.trustedAddrs.length" class="ee-listen-list">
                        <div v-for="(addr, i) in structure.trustedAddrs" :key="'trusted-' + i" class="ee-listen-row">
                          <span class="ee-row-no">{{ i + 1 }}</span>
                          <input
                            class="ee-input ee-trusted-input"
                            :data-index="i"
                            :value="addr"
                            placeholder="0.0.0.0/0"
                            aria-label="受信地址"
                            @change="onTrustedAddrChange"
                          />
                          <span class="ee-proto-badge">CIDR</span>
                          <span class="ee-row-spacer"></span>
                          <button
                            type="button"
                            class="ee-icon-btn danger ee-remove-trusted"
                            :data-index="i"
                            title="移除"
                            aria-label="移除受信地址"
                            @click="onRemoveTrustedAddr(i)"
                          >
                            <StrokeIcon name="trash" :size="12" />
                          </button>
                        </div>
                      </div>
                      <div v-else class="ee-field-hint ee-listen-empty">未配置受信地址</div>
                      <button type="button" class="ee-add-btn ee-add-trusted" @click="onAddTrustedAddr">
                        ＋ 添加受信地址
                      </button>
                    </div>
                  </section>
                </div>
              </template>
              <div v-else class="ee-yaml">
                <MonacoEditor v-model="editorContent" language="yaml" height="590px" />
                <div class="ee-yaml-note">
                  高级模式 · 完整保留注释与未知字段；在此可直接编辑原文，切回结构化配置时按 YAML 校验并同步表单
                </div>
              </div>
            </template>
          </template>
        </div>
      </section>

      <aside class="ee-inspector">
        <div class="ee-inspector-title">检查器</div>
        <div class="ee-insp-card">
          <div class="ee-insp-head">
            <span>发布前检查</span>
            <span class="ee-pill" :class="checksReady ? 'ok' : 'muted'">{{ checksReady ? '4 项通过' : '待检查' }}</span>
          </div>
          <div class="ee-check" data-check="yaml" :class="checks.yaml">
            <span class="ee-check-ico">{{ checks.yaml === 'ok' ? '✓' : '!' }}</span
            ><span>YAML 结构可解析</span>
          </div>
          <div class="ee-check" data-check="required" :class="checks.required">
            <span class="ee-check-ico">{{ checks.required === 'ok' ? '✓' : '!' }}</span>
            <span>必填字段完整<small>deploy · http · edge.listen · admin.listen</small></span>
          </div>
          <div class="ee-check" data-check="ports" :class="checks.ports">
            <span class="ee-check-ico">{{ checks.ports === 'ok' ? '✓' : '!' }}</span>
            <span
              >监听端口范围合法<small>{{ listenCount }} 个监听 · 1–65535</small></span
            >
          </div>
          <div class="ee-check" data-check="limit" :class="checks.limit">
            <span class="ee-check-ico">{{ checks.limit === 'ok' ? '✓' : '!' }}</span>
            <span>
              {{ checks.limit === 'ok' ? '上传上限满足平台' : '上传上限低于平台' }}
              <small v-if="limitHint">
                管理面 <b>{{ structure?.adminLimit || '未配置' }}</b> · 平台 {{ platformLimitMb }}MB
              </small>
            </span>
          </div>
        </div>

        <div class="ee-insp-card">
          <div class="ee-insp-head"><span>配置摘要</span><span class="ee-pill accent">快速定位</span></div>
          <div v-if="!isExpert" class="ee-struct-list">
            <button type="button" class="ee-sum-item" data-section="http" @click="onLocateSection('http')">
              <span class="ee-sum-name">HTTP 对外监听</span><b>{{ summaryCounts.httpEdge }} 项</b>
              <small>{{ httpEdgeDetail || '未配置' }}</small>
            </button>
            <button type="button" class="ee-sum-item" data-section="admin" @click="onLocateSection('admin')">
              <span class="ee-sum-name">HTTP 管理面</span><b>{{ summaryCounts.httpAdmin }} 项</b>
              <small>{{ httpAdminDetail || '未配置' }}</small>
            </button>
            <button type="button" class="ee-sum-item" data-section="http" @click="onLocateSection('http')">
              <span class="ee-sum-name">自定义 include</span><b>{{ summaryCounts.customInclude }} 条</b>
              <small>{{ customIncludeDetail || '未配置' }}</small>
            </button>
            <button type="button" class="ee-sum-item" data-section="stream" @click="onLocateSection('stream')">
              <span class="ee-sum-name">四层监听</span><b>{{ summaryCounts.streamEdge }} 项</b>
              <small>{{ streamDetail || '未配置' }}</small>
            </button>
            <button type="button" class="ee-sum-item" data-section="plugins" @click="onLocateSection('plugins')">
              <span class="ee-sum-name">插件开关</span><b>{{ summaryCounts.plugins }}</b>
              <small>{{ pluginCounts.names || '未启用插件' }}</small>
            </button>
            <button type="button" class="ee-sum-item" data-section="logrotate" @click="onLocateSection('logrotate')">
              <span class="ee-sum-name">日志轮转</span>
              <b>{{ structure?.logRotate ? `${structure.logRotate.logs.length} 覆盖` : '未配置' }}</b>
              <small>{{ logRotateDetail }}</small>
            </button>
            <button type="button" class="ee-sum-item" data-section="trusted" @click="onLocateSection('trusted')">
              <span class="ee-sum-name">受信地址</span>
              <b>{{ structure?.trustedAddrs.length ?? 0 }} 条</b>
              <small>{{ trustedDetail || '未配置' }}</small>
            </button>
          </div>
          <div v-else class="ee-struct-list">
            <button
              type="button"
              class="ee-sum-item"
              data-section="expert-modules"
              @click="onLocateExpertGroup('modules')"
            >
              <span class="ee-sum-name">模块开关</span>
              <b>{{ expertModuleSummary.enabled }} / {{ expertModuleSummary.total }} 启用</b>
              <small>
                {{ expertModuleSummary.disabled ? `禁用 ${expertModuleSummary.disabled} 项` : '无禁用模块' }}
                <template v-if="expertModuleSummary.absent">· 未配置 {{ expertModuleSummary.absent }} 项</template>
              </small>
            </button>
            <button
              v-for="g in expertGroupSummary"
              :key="g.id"
              type="button"
              class="ee-sum-item"
              :data-expert-group="g.id"
              @click="onLocateExpertGroup(g.id)"
            >
              <span class="ee-sum-name">{{ g.title }}</span>
              <b>{{ g.total }} 项</b>
              <small
                ><code>{{ g.code }}</code> · {{ g.configured ? `已配置 ${g.configured} 项` : '未配置' }}</small
              >
            </button>
          </div>
        </div>

        <div class="ee-insp-card">
          <div class="ee-insp-head">
            <span>变更</span>
            <span class="ee-pill" :class="isDirty ? 'warn' : 'muted'">{{ isDirty ? '未发布修改' : '与基线一致' }}</span>
          </div>
          <div class="ee-change-body">
            <div class="ee-change-line">
              与 <b class="ee-change-base">当前节点基线</b> 比较
              <b class="ee-change-stats" data-test="edge-change-summary"
                ><span class="ee-diff-added">+{{ changeStats.added }}</span>
                <span class="ee-diff-removed">−{{ changeStats.removed }}</span></b
              >
            </div>
            <button type="button" class="btn btn-secondary btn-sm ee-diff-insp-btn" @click="onShowDiffFromInspector">
              查看变更 diff
            </button>
          </div>
        </div>

        <div class="ee-insp-card ee-file-info">
          <div class="ee-insp-head"><span>文件信息</span></div>
          <dl class="ee-fileinfo">
            <dt>路径</dt>
            <dd>{{ selectedNodePath ? selectedNodePath + '/edge.env' : 'edge.env' }}</dd>
            <dt>来源节点</dt>
            <dd>{{ selectedNode ? selectedNode.ip : '—' }}</dd>
            <dt>读取时间</dt>
            <dd>{{ statusReadAtText || '—' }}</dd>
          </dl>
        </div>
      </aside>

      <div v-if="statusSourceLabel" class="ee-status-bar">
        <span class="ee-status-source">
          {{ statusSourceLabel }}<template v-if="statusReadAtText"> · 读取于 {{ statusReadAtText }}</template>
        </span>
        <span v-if="isDirty" class="ee-dirty-badge">● 未发布修改</span>
        <span class="ee-status-spacer"></span>
        <span v-if="limitHint" class="ee-limit-chip" :class="{ ok: limitHint.sufficient }" data-test="edge-limit-chip">
          上限 {{ limitHint.effectiveMb }}MB / 平台 {{ limitHint.platformMb }}MB
        </span>
      </div>
    </div>

    <!-- Read Template Progress Modal -->
    <div class="modal-overlay" :style="{ display: readModalVisible ? 'flex' : 'none' }">
      <div ref="readEl" tabindex="-1" role="dialog" aria-modal="true" class="modal modal-wide">
        <div class="modal-header">
          <h2>读取节点配置</h2>
          <button class="modal-close" :title="readStreaming ? '关闭将中止读取' : '关闭'" @click="closeReadModal">
            &times;
          </button>
        </div>
        <div class="modal-body">
          <div v-if="readNode" class="ee-node-card">
            <div class="ee-node-card-header">
              <span class="ee-node-card-ip">{{ readNode.ip }}</span>
              <span class="ee-node-card-status">
                <span class="badge" :class="readBadgeClass(readNode.status)">{{
                  readStatusText(readNode.status)
                }}</span>
                <span v-if="routeTag(readNode)" class="ee-node-route">{{ routeTag(readNode) }}</span>
              </span>
            </div>
          </div>
          <div v-if="readLogs.length === 0" class="ee-deploying">
            <div class="ee-spinner"></div>
            <div>正在连接远程主机...</div>
          </div>
          <div v-if="readLogs.length > 0" class="ee-log-area">
            <div v-for="(log, i) in readLogs" :key="i" class="ee-log-line" v-html="ansiToHtml(log)"></div>
          </div>
          <div v-if="readError" class="ee-node-error" style="margin-top: 8px">{{ readError }}</div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="closeReadModal">关闭</button>
        </div>
      </div>
    </div>

    <!-- Confirm Modal -->
    <div class="modal-overlay" :style="{ display: confirmVisible ? 'flex' : 'none' }">
      <div ref="confirmEl" tabindex="-1" role="dialog" aria-modal="true" class="modal">
        <div class="modal-header">
          <h2>{{ confirmTitle }}</h2>
          <button class="modal-close" @click="onConfirmCancel">&times;</button>
        </div>
        <div class="modal-body">
          <div style="font-size: 14px; padding: 8px 0">{{ confirmContent }}</div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="onConfirmCancel">取消</button>
          <button class="btn btn-primary" @click="onConfirmOk">{{ confirmOkText }}</button>
        </div>
      </div>
    </div>

    <!-- Alert Modal -->
    <div class="modal-overlay" :style="{ display: alertVisible ? 'flex' : 'none' }">
      <div ref="alertEl" tabindex="-1" role="dialog" aria-modal="true" class="modal">
        <div class="modal-header">
          <h2>{{ alertTitle }}</h2>
          <button class="modal-close" @click="alertVisible = false">&times;</button>
        </div>
        <div class="modal-body">
          <div style="font-size: 14px; padding: 8px 0">{{ alertContent }}</div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-primary" @click="alertVisible = false">确定</button>
        </div>
      </div>
    </div>

    <!-- Publish Diff Modal -->
    <div class="modal-overlay" :style="{ display: publishDiffVisible ? 'flex' : 'none' }">
      <div ref="diffEl" tabindex="-1" role="dialog" aria-modal="true" class="modal modal-wide">
        <div class="modal-header">
          <h2>确认变更</h2>
          <span v-if="!diffIdentical" class="ee-diff-summary">
            +{{ diffView.added }} −{{ diffView.removed }} · 基线：{{ diffBaselineLabel }}
          </span>
          <button class="modal-close" @click="publishDiffVisible = false">&times;</button>
        </div>
        <div class="modal-body">
          <div v-if="diffIdentical" class="ee-diff-empty">与基线内容一致，无变更</div>
          <div v-else class="ee-diff">
            <div v-for="(row, i) in diffView.rows" :key="i" class="ee-diff-row" :class="`ee-diff-${row.type}`">
              <template v-if="row.type === 'fold'">{{ row.text }}</template>
              <template v-else>
                <span class="ee-diff-no">{{ row.oldNo ?? '' }}</span>
                <span class="ee-diff-no">{{ row.newNo ?? '' }}</span>
                <span class="ee-diff-sign">{{ row.type === 'add' ? '+' : row.type === 'del' ? '−' : ' ' }}</span>
                <span class="ee-diff-text">{{ row.text }}</span>
              </template>
            </div>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="publishDiffVisible = false">取消</button>
          <button class="btn btn-primary" @click="onShowNodeSelection">继续选择节点</button>
        </div>
      </div>
    </div>

    <!-- Publish Node Selection Modal -->
    <div class="modal-overlay" :style="{ display: publishNodeModalVisible ? 'flex' : 'none' }">
      <div ref="pubNodeEl" tabindex="-1" role="dialog" aria-modal="true" class="modal modal-wide">
        <div class="modal-header">
          <h2>选择发布节点</h2>
          <button class="modal-close" @click="publishNodeModalVisible = false">&times;</button>
        </div>
        <div class="modal-body">
          <div
            style="
              display: flex;
              align-items: center;
              justify-content: space-between;
              margin-bottom: 8px;
              font-size: 12px;
              color: var(--muted);
            "
          >
            <div>
              <a style="cursor: pointer; margin-right: 12px; color: var(--accent)" @click="selectAllPublishNodes"
                >全选</a
              >
              <a style="cursor: pointer; color: var(--accent)" @click="clearAllPublishNodes">取消全选</a>
            </div>
            <span>已选择 {{ selectedPublishNodeIds.length }} / 在线 {{ onlineNodes.length }} 台</span>
          </div>
          <div class="publish-node-list">
            <div
              v-for="n in allNodes"
              :key="n.id"
              class="publish-node-item"
              :class="{ disabled: n.status !== 1 }"
              @click="togglePublishNode(n)"
            >
              <input type="checkbox" :checked="selectedPublishNodeIds.includes(n.id)" :disabled="n.status !== 1" />
              <span class="publish-node-ip">{{ n.ip }}:{{ n.management_port }}</span>
              <span v-if="n.status !== 1" class="badge badge-neutral">离线</span>
              <span v-else class="badge badge-success">在线</span>
            </div>
          </div>
          <div class="ee-consequence-hint">将把上述内容写入所选节点并执行 edge init/reload 生效</div>
          <div v-if="zeroNodeTried" style="color: var(--danger); font-size: 12px; margin-top: 8px">
            请至少选择一个节点
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="publishNodeModalVisible = false">取消</button>
          <button class="btn btn-primary" @click="executePublish" :disabled="publishing">确认发布</button>
        </div>
      </div>
    </div>

    <!-- Publish Progress Modal -->
    <div class="modal-overlay" :style="{ display: publishProgressVisible ? 'flex' : 'none' }">
      <div ref="pubProgressEl" tabindex="-1" role="dialog" aria-modal="true" class="modal modal-wide">
        <div class="modal-header">
          <h2>发布进度{{ publishing ? '（发布中，完成后可关闭）' : '' }}</h2>
          <button class="modal-close" :disabled="publishing" @click="closePublishProgress">&times;</button>
        </div>
        <div class="modal-body">
          <div v-if="nodeResults.length === 0 && publishing && !publishResult" class="ee-deploying">
            <div class="ee-spinner"></div>
            <div>正在连接远程节点...</div>
          </div>
          <div v-for="nodeResult in nodeResults" :key="nodeResult.ip" class="ee-node-card">
            <div class="ee-node-card-header">
              <span class="ee-node-card-ip">{{ nodeResult.ip }}</span>
              <span class="ee-node-card-status">
                <span
                  class="badge"
                  :class="
                    nodeResult.status === 'success'
                      ? 'badge-success'
                      : nodeResult.status === 'failed'
                        ? 'badge-danger'
                        : 'badge-neutral'
                  "
                >
                  {{ nodeResult.status === 'success' ? '成功' : nodeResult.status === 'failed' ? '失败' : '发布中...' }}
                </span>
                <span v-if="routeTag(nodeResult)" class="ee-node-route">{{ routeTag(nodeResult) }}</span>
              </span>
            </div>
            <div v-if="nodeResult.error" class="ee-node-error">{{ nodeResult.error }}</div>
            <div v-if="nodeResult.warning" class="ee-node-warning">⚠ {{ nodeResult.warning }}</div>
          </div>
          <div v-if="publishLogs.length > 0" class="ee-log-area">
            <div v-for="(log, i) in publishLogs" :key="i" class="ee-log-line" v-html="ansiToHtml(log)"></div>
          </div>
          <div v-if="publishResult" class="ee-deploy-result">
            整体状态:
            <strong>{{
              publishResult.status === 'all_success'
                ? '全部成功'
                : publishResult.status === 'all_failed'
                  ? '全部失败'
                  : '部分成功'
            }}</strong>
            <span v-if="deploySummary" style="margin-left: 8px; color: var(--muted)">
              成功 {{ deploySummary.success }} / 失败 {{ deploySummary.failed }}
            </span>
            <button
              v-if="(deploySummary?.failed ?? 0) > 0"
              class="btn btn-secondary"
              style="margin-left: 12px"
              @click="retryFailedNodes"
            >
              重试失败节点
            </button>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" :disabled="publishing" @click="closePublishProgress">关闭</button>
        </div>
      </div>
    </div>

    <!-- Version Management Modal -->
    <VersionManagementModal
      v-model:open="versionModalVisible"
      resource-type="edge_env"
      :resource-id="Number(activeClusterId)"
      :cluster-id="Number(activeClusterId)"
      :resource-name="selectedClusterName"
      @republish="onVersionLoadToEditor"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { parse } from 'yaml'
import ClusterSelect from '@/components/ClusterSelect.vue'
import type { RelayRouteMeta } from '@/types/relay'
import { useRoute, useRouter, onBeforeRouteLeave } from 'vue-router'
import { message } from 'ant-design-vue'
import PageHeader from '@/components/PageHeader.vue'
import StrokeIcon from '@/components/StrokeIcon.vue'
import MonacoEditor from '@/components/MonacoEditor.vue'
import VersionManagementModal from '@/components/VersionManagementModal.vue'
import EdgeEnvExpertForm from '@/components/EdgeEnvExpertForm.vue'
import { fetchAllApiPages } from '@/api/fullList'
import * as edgeEnvApi from '@/api/edgeEnv'
import { useInstallStream } from '@/composables/useInstallStream'
import { fetchAllClusterNodes, routeLabel } from '@/composables/useClusterUtils'
import { renderUnifiedDiff, type UnifiedDiffView } from '@/utils/lineDiff'
import type { Cluster } from '@/types'
import { validateEdgeEnvConfig } from '@/utils/edgeEnvValidate'
import { EDGE_ENV_GROUPS, EDGE_ENV_MODULES } from '@/config/edgeEnvSchema'
import { ansiToHtml } from '@/utils/ansi'
import { formatClock, formatDateTime } from '@/utils/format'
import { describeAdminLimit } from '@/utils/edgeEnvLimits'
import {
  addListenEntry,
  addLogRotateLog,
  addPluginEntry,
  addStringListItem,
  addTrustedAddr,
  alignAdminBodyLimit,
  ensureLogRotate,
  getEdgeEnvModuleState,
  parseEdgeEnvStructure,
  removeListenEntry,
  removeLogRotateLog,
  removePluginEntry,
  removeStringListItem,
  removeTrustedAddr,
  renameLogRotateLog,
  renamePluginEntry,
  setAdminBodyLimit,
  setListenAddr,
  setListenFlag,
  setLogRotateField,
  setLogRotateLogField,
  setPluginEnabled,
  setStringListItem,
  setTrustedAddr,
  validatePluginName as validatePluginNameBase,
  type ListenTarget,
  type PluginGroup,
} from '@/utils/edgeEnvStructure'
import { useFeaturesStore } from '@/stores/features'
import { useModalA11y } from '@/composables/useModalA11y'

const props = withDefaults(defineProps<{ expert?: boolean }>(), { expert: false })
const isExpert = computed(() => props.expert)
const expertFormRef = ref<{
  validateFields: () => string | null
  locateGroup?: (groupId: string) => void | Promise<void>
} | null>(null)

const route = useRoute()
const router = useRouter()

const clusters = ref<Cluster[]>([])
const nodes = ref<any[]>([])
const allNodes = ref<any[]>([])
/** 当前已加载/显示的集群：ClusterSelect 的 :value 受控显示值（取消切换=不动它，结构性回滚） */
const activeClusterId = ref<number | ''>('')
const selectedNodeId = ref<number | string>('')

async function onASelectClusterChange(val: unknown) {
  const next = val === undefined || val === null || val === '' ? '' : Number(val)
  if (isDirty.value) {
    const ok = await showConfirm({
      title: '确认切换集群',
      content: '当前编辑内容尚未发布，切换集群将丢弃编辑内容，是否继续？',
      okText: '确认切换',
    })
    if (!ok) return
  }
  activeClusterId.value = next
  await onClusterChange()
}

const editorContent = ref('')
const savedContent = ref('')
const errorMsg = ref('')

// Version management
const versionModalVisible = ref(false)
const selectedClusterName = ref('')

// Confirm modal
const confirmVisible = ref(false)
const confirmTitle = ref('')
const confirmContent = ref('')
const confirmOkText = ref('确认')
let confirmResolve: ((val: boolean) => void) | null = null

function showConfirm(opts: { title: string; content: string; okText?: string }): Promise<boolean> {
  confirmTitle.value = opts.title
  confirmContent.value = opts.content
  confirmOkText.value = opts.okText || '确认'
  confirmVisible.value = true
  return new Promise((resolve) => {
    confirmResolve = resolve
  })
}
function onConfirmOk() {
  confirmVisible.value = false
  confirmResolve?.(true)
  confirmResolve = null
}
function onConfirmCancel() {
  confirmVisible.value = false
  confirmResolve?.(false)
  confirmResolve = null
}

// Alert modal
const alertVisible = ref(false)
const alertTitle = ref('')
const alertContent = ref('')
function showAlert(title: string, content: string) {
  alertTitle.value = title
  alertContent.value = content
  alertVisible.value = true
}

// Read template
const readModalVisible = ref(false)
const readStreaming = ref(false)
const readLogs = ref<string[]>([])
const readError = ref('')
interface ReadNodeState {
  ip: string
  status: 'reading' | 'success' | 'failed'
  route?: 'relay' | 'direct'
}
const readNode = ref<ReadNodeState | null>(null)
let readAbort: AbortController | null = null

/** 编辑器内容来源（P2-4 状态条）：读取的节点 / 载入的版本 / 手动输入 */
const contentSource = ref<{ label: string; at: string } | null>(null)

// ── edge-env-workbench-redesign：三栏工作台状态 ──
type WorkbenchTab = 'form' | 'yaml'
const activeTab = ref<WorkbenchTab>('form')
/** 本会话各节点上次成功读取时间（HH:mm:ss），仅会话内有效（选项 1，无版本/同步字段） */
const nodeReadTimes = ref<Record<string, string>>({})
type SectionKey = 'http' | 'admin' | 'stream' | 'plugins' | 'logrotate' | 'trusted'
const highlightSection = ref<SectionKey | null>(null)
let highlightTimer: ReturnType<typeof setTimeout> | null = null

// ── 大类卡折叠（edge-env-section-collapse 定稿：方案1 折叠 + 大类卡）──
/** 可折叠的大类节（admin 仅作定位映射用，不渲染为节） */
const COLLAPSIBLE_SECTIONS: SectionKey[] = ['http', 'stream', 'plugins', 'logrotate', 'trusted']
/** 折叠状态：会话内保持（切节点/切 YAML 页签不重置）、不持久化，进页默认全展开 */
const collapsedSections = ref<Record<SectionKey, boolean>>({
  http: false,
  admin: false,
  stream: false,
  plugins: false,
  logrotate: false,
  trusted: false,
})
function isSectionCollapsed(key: SectionKey): boolean {
  return collapsedSections.value[key] ?? false
}
function toggleSection(key: SectionKey) {
  collapsedSections.value = { ...collapsedSections.value, [key]: !isSectionCollapsed(key) }
}
const anySectionExpanded = computed(() => COLLAPSIBLE_SECTIONS.some((k) => !isSectionCollapsed(k)))
function onToggleAllSections() {
  // anySectionExpanded=true（当前有展开）→ 全部收起（collapsed=true）；反之全部展开
  const next = anySectionExpanded.value
  collapsedSections.value = {
    http: next,
    admin: next,
    stream: next,
    plugins: next,
    logrotate: next,
    trusted: next,
  }
}
const selectedNode = computed(() => nodes.value.find((n: any) => String(n.id) === String(selectedNodeId.value)) || null)
const structure = computed(() => parseEdgeEnvStructure(editorContent.value, { tolerantModules: isExpert.value }))
const pluginGroups = computed(() => [
  { key: 'ex_plugins' as PluginGroup, label: '七层插件', items: structure.value?.httpPlugins ?? [] },
  { key: 'ex_stream_plugins' as PluginGroup, label: '四层插件', items: structure.value?.streamPlugins ?? [] },
])

// ── 插件开关增删改名（普通页） ──
const pendingPluginGroup = ref<PluginGroup | null>(null)
const pendingPluginName = ref('')
const pendingPluginError = ref('')
const pendingPluginInput = ref<HTMLInputElement | null>(null)
function setPendingPluginInputRef(el: unknown) {
  pendingPluginInput.value = el instanceof HTMLInputElement ? el : null
}
const yamlLineCount = computed(() => (editorContent.value ? editorContent.value.split(/\r?\n/).length : 0))
const listenCount = computed(() => {
  const s = structure.value
  return s ? s.httpEdge.length + s.httpAdmin.length + s.streamEdge.length : 0
})
const httpEdgeDetail = computed(() =>
  (structure.value?.httpEdge ?? []).map((x) => `${x.addr.split(':').pop()} ${x.ssl ? 'HTTPS' : 'HTTP'}`).join(' · '),
)
const httpAdminDetail = computed(() => {
  const s = structure.value
  if (!s) return ''
  const addr = s.httpAdmin[0]?.addr?.split(':').pop() || ''
  return addr ? `${addr} · 上传上限 ${s.adminLimit ?? '未配置'}` : ''
})
const streamDetail = computed(() =>
  (structure.value?.streamEdge ?? []).map((x) => `${x.addr.split(':').pop()} ${x.udp ? 'UDP' : 'TCP'}`).join(' · '),
)
const logRotateDetail = computed(() => {
  const lr = structure.value?.logRotate
  if (!lr) return '未配置'
  const parts: string[] = []
  if (lr.interval) parts.push(`周期 ${lr.interval}`)
  if (lr.rotate) parts.push(`保留 ${lr.rotate}`)
  if (lr.compress) parts.push('压缩')
  if (lr.compressDelay) parts.push('延迟压缩')
  if (lr.logs.length) parts.push(`${lr.logs.length} 条按日志覆盖`)
  return parts.join(' · ') || '已配置'
})
const trustedDetail = computed(() => (structure.value?.trustedAddrs ?? []).join(' · '))
const customIncludeDetail = computed(() => (structure.value?.httpCustomInclude ?? []).join(' · '))
const pluginCounts = computed(() => {
  const s = structure.value
  const plugins = s ? [...s.httpPlugins, ...s.streamPlugins] : []
  return {
    enabled: plugins.filter((p) => p.enabled).length,
    total: plugins.length,
    names: plugins
      .filter((p) => p.enabled)
      .map((p) => p.name)
      .join(' · '),
  }
})
const summaryCounts = computed(() => {
  const s = structure.value
  return {
    httpEdge: s ? s.httpEdge.length : 0,
    httpAdmin: s ? s.httpAdmin.length : 0,
    streamEdge: s ? s.streamEdge.length : 0,
    customInclude: s ? s.httpCustomInclude.length : 0,
    plugins: pluginCounts.value.total ? `${pluginCounts.value.enabled} / ${pluginCounts.value.total}` : '0',
  }
})

const expertParsedRoot = computed<Record<string, unknown> | null>(() => {
  if (!editorContent.value.trim()) return null
  try {
    const root = parse(editorContent.value)
    return root && typeof root === 'object' && !Array.isArray(root) ? (root as Record<string, unknown>) : null
  } catch {
    return null
  }
})
function expertPathConfigured(root: Record<string, unknown> | null, path: string[]): boolean {
  if (!root) return false
  let cur: unknown = root
  for (const key of path) {
    if (cur === null || typeof cur !== 'object' || Array.isArray(cur) || !(key in (cur as Record<string, unknown>))) {
      return false
    }
    cur = (cur as Record<string, unknown>)[key]
  }
  return cur !== undefined
}
const expertGroupSummary = computed(() => {
  const root = expertParsedRoot.value
  return EDGE_ENV_GROUPS.map((group) => ({
    id: group.id,
    title: group.title,
    code: group.code,
    total: group.fields.length,
    configured: group.fields.filter((f) => expertPathConfigured(root, f.path)).length,
  }))
})
const expertModuleSummary = computed(() => {
  let enabled = 0
  let disabled = 0
  let absent = 0
  for (const m of EDGE_ENV_MODULES) {
    const state = getEdgeEnvModuleState(editorContent.value, m.parentPath, m.key)
    if (state === 'enabled') enabled += 1
    else if (state === 'disabled') disabled += 1
    else absent += 1
  }
  return { enabled, disabled, absent, total: EDGE_ENV_MODULES.length }
})
const changeStats = computed(() => {
  if (!editorContent.value && !savedContent.value) return { added: 0, removed: 0 }
  const view = renderUnifiedDiff(savedContent.value || '', editorContent.value, 3)
  return { added: view.added, removed: view.removed }
})

// Publish
const publishDiffVisible = ref(false)
const diffView = ref<UnifiedDiffView>({ rows: [], added: 0, removed: 0 })
const diffIdentical = ref(false)
const diffBaselineLabel = computed(() =>
  contentSource.value ? `${contentSource.value.label} 的当前配置` : '空（未读取节点配置）',
)
const publishNodeModalVisible = ref(false)
const publishProgressVisible = ref(false)
const selectedPublishNodeIds = ref<number[]>([])
const zeroNodeTried = ref(false)
/** 重试失败节点时预填的节点 id 集；手动点「发布」时清空（回退默认全选在线） */
const retryPrefillIds = ref<number[] | null>(null)
const nodeResults = ref<any[]>([])
const publishResult = ref<any>(null)
const publishLogs = ref<string[]>([])

const onlineNodes = computed(() => allNodes.value.filter((n: any) => n.status === 1))

/** 打开节点选择弹窗：默认全选在线节点；重试入口传预填集（过滤已离线） */
function openNodeSelection(prefillIds?: number[]) {
  publishNodeModalVisible.value = true
  zeroNodeTried.value = false
  if (prefillIds) {
    const onlineIds = new Set(onlineNodes.value.map((n: any) => n.id))
    selectedPublishNodeIds.value = prefillIds.filter((id) => onlineIds.has(id))
  } else {
    selectedPublishNodeIds.value = onlineNodes.value.map((n: any) => n.id)
  }
}

const installStream = useInstallStream()
const publishing = computed(() => installStream.installing.value)

const deploySummary = computed(() => {
  const results = publishResult.value?.node_results || nodeResults.value
  if (!Array.isArray(results) || results.length === 0) return null
  const success = results.filter((r: any) => r.status === 'success').length
  const failed = results.filter((r: any) => r.status === 'failed').length
  return { success, failed }
})

/** 有未发布修改 = 编辑内容与已发布基线不一致 */
const isDirty = computed(() => editorContent.value !== savedContent.value)

const statusSourceLabel = computed(() => {
  if (!editorContent.value) return ''
  if (contentSource.value) return `内容来自 ${contentSource.value.label}`
  return '未读取，手动输入'
})
const statusReadAtText = computed(() => (contentSource.value ? formatDateTime(contentSource.value.at) : ''))

// edge-upload-limit-alignment：Edge 生效上传上限提示（口径与后端 edge_env_limits.py 一致：
// admin 段为准，缺失按 pack 基线 32MB；http 段写更大值不生效）
const featuresStore = useFeaturesStore()
const platformLimitMb = computed(() => featuresStore.limitOf('static_zip_max_mb', 32))
const limitHint = computed(() =>
  editorContent.value ? describeAdminLimit(editorContent.value, platformLimitMb.value) : null,
)

/** 上限不匹配时的整条警示文案（匹配则整条不渲染；文案单点在 describeAdminLimit） */
const limitWarning = computed(() => {
  const hint = limitHint.value
  return hint && !hint.sufficient ? hint.text : null
})

function isValidListenAddr(addr: string): boolean {
  if (addr.startsWith('unix:')) return true
  const idx = addr.lastIndexOf(':')
  if (idx <= 0) return false
  const port = addr.slice(idx + 1)
  if (!/^\d+$/.test(port)) return false
  const n = Number(port)
  return n >= 1 && n <= 65535
}

const yamlParseOk = computed(() => {
  if (!editorContent.value.trim()) return false
  try {
    parse(editorContent.value)
    return true
  } catch {
    return false
  }
})
const requiredFieldsOk = computed(
  () => !!editorContent.value.trim() && validateEdgeEnvConfig(editorContent.value) === null,
)
const portsOk = computed(() => {
  if (!editorContent.value.trim() || !structure.value) return false
  const s = structure.value
  const lists = [
    ...s.httpEdge.map((x) => x.addr),
    ...s.httpAdmin.map((x) => x.addr),
    ...s.streamEdge.map((x) => x.addr),
  ]
  // 必填监听是否存在由 validateEdgeEnvConfig 按模块启用态判定；这里只校验已配置端口合法性
  return lists.every(isValidListenAddr)
})
const limitOk = computed(() => {
  const h = limitHint.value
  return !!h && h.sufficient
})
const checks = computed(() => ({
  yaml: yamlParseOk.value ? 'ok' : 'warn',
  required: requiredFieldsOk.value ? 'ok' : 'warn',
  ports: portsOk.value ? 'ok' : 'warn',
  limit: limitOk.value ? 'ok' : 'warn',
}))
const checksReady = computed(() => Object.values(checks.value).every((v) => v === 'ok'))

function currentEdgeEnv() {
  return editorContent.value
}

/** 结构化表单：监听地址/开关、管理面上限、插件开关均以文本级编辑改 editorContent */
function onListenAddrChange(e: Event) {
  const el = e.target as HTMLInputElement
  const target = el.dataset.target as ListenTarget
  const index = Number(el.dataset.index)
  if (!target || Number.isNaN(index)) return
  const next = setListenAddr(currentEdgeEnv(), target, index, el.value)
  if (next !== currentEdgeEnv()) editorContent.value = next
}
function onListenFlagChange(e: Event) {
  const el = e.target as HTMLInputElement
  const target = el.dataset.target as ListenTarget
  const flag = el.dataset.flag as 'ssl' | 'udp'
  const index = Number(el.dataset.index)
  if (!target || !flag || Number.isNaN(index)) return
  editorContent.value = setListenFlag(currentEdgeEnv(), target, index, flag, el.checked)
}
function onRemoveListen(target: ListenTarget, index: number) {
  const s = structure.value
  if (!s) return
  const list = target === 'httpEdge' ? s.httpEdge : target === 'httpAdmin' ? s.httpAdmin : s.streamEdge
  if (list.length <= 1) {
    message.warning('至少保留一条监听配置')
    return
  }
  editorContent.value = removeListenEntry(currentEdgeEnv(), target, index)
}
const DEFAULT_ADD_ADDR: Record<ListenTarget, string> = {
  httpEdge: '0.0.0.0:8080',
  httpAdmin: '0.0.0.0:16621',
  streamEdge: '0.0.0.0:8881',
  streamAdmin: 'unix:logs/edge_stream_monitor.sock',
}
function onAddListen(target: ListenTarget) {
  editorContent.value = addListenEntry(currentEdgeEnv(), target, DEFAULT_ADD_ADDR[target])
}
function onLimitChange(e: Event) {
  const value = (e.target as HTMLInputElement).value.trim()
  if (!value) return
  editorContent.value = setAdminBodyLimit(currentEdgeEnv(), value)
}
function onAlignLimit() {
  editorContent.value = alignAdminBodyLimit(currentEdgeEnv(), platformLimitMb.value)
}
function pluginItemsOf(group: PluginGroup) {
  return group === 'ex_plugins' ? (structure.value?.httpPlugins ?? []) : (structure.value?.streamPlugins ?? [])
}
function validatePluginName(group: PluginGroup, raw: string, ignoreName?: string): string {
  return validatePluginNameBase(
    raw,
    pluginItemsOf(group).map((p) => p.name),
    ignoreName,
  )
}
function onPluginRename(group: PluginGroup, oldName: string, e: Event) {
  const el = e.target as HTMLInputElement
  if (!pluginItemsOf(group).some((p) => p.name === oldName)) return
  const next = el.value.trim()
  if (next === oldName) {
    el.value = oldName
    return
  }
  const error = validatePluginName(group, next, oldName)
  if (error) {
    message.warning(error)
    el.value = oldName
    return
  }
  const out = renamePluginEntry(currentEdgeEnv(), group, oldName, next)
  if (out === currentEdgeEnv()) {
    message.warning('插件改名失败，已恢复原名')
    el.value = oldName
    return
  }
  editorContent.value = out
}
function onRemovePlugin(group: PluginGroup, name: string) {
  editorContent.value = removePluginEntry(currentEdgeEnv(), group, name)
}
function onBeginAddPlugin(group: PluginGroup) {
  pendingPluginGroup.value = group
  pendingPluginName.value = ''
  pendingPluginError.value = ''
  nextTick(() => pendingPluginInput.value?.focus())
}
function onCancelPendingPlugin() {
  pendingPluginGroup.value = null
  pendingPluginName.value = ''
  pendingPluginError.value = ''
}
function onConfirmPendingPlugin() {
  const group = pendingPluginGroup.value
  if (!group) return
  const error = validatePluginName(group, pendingPluginName.value)
  if (error) {
    pendingPluginError.value = error
    nextTick(() => pendingPluginInput.value?.focus())
    return
  }
  const name = pendingPluginName.value.trim()
  const out = addPluginEntry(currentEdgeEnv(), group, name)
  if (out === currentEdgeEnv()) {
    pendingPluginError.value = '添加失败：当前插件分组写法不支持文本级追加，请到 YAML 原文编辑'
    return
  }
  editorContent.value = out
  onCancelPendingPlugin()
}
function onPendingPluginBlur() {
  if (!pendingPluginGroup.value) return
  if (!pendingPluginName.value.trim()) {
    onCancelPendingPlugin()
    return
  }
  if (!pendingPluginError.value) onConfirmPendingPlugin()
}
function onPluginSwitchChange(e: Event) {
  const el = e.target as HTMLInputElement
  const group = el.dataset.pluginGroup as PluginGroup
  const name = el.dataset.pluginName || ''
  if (!group || !name) return
  const item = (group === 'ex_plugins' ? structure.value?.httpPlugins : structure.value?.streamPlugins)?.find(
    (p) => p.name === name,
  )
  if (item && item.rawKind !== 'boolean') return
  editorContent.value = setPluginEnabled(currentEdgeEnv(), group, name, el.checked)
}

// ── 日志轮转（plugin_attr.log_rotate）与受信地址（edge.trusted.addrs） ──

function onEnableLogRotate() {
  editorContent.value = ensureLogRotate(currentEdgeEnv())
}
function onLogRotateFieldChange(e: Event) {
  const el = e.target as HTMLInputElement
  const textField = el.dataset.logrotateField as 'interval' | 'rotate' | undefined
  if (textField) {
    editorContent.value = setLogRotateField(currentEdgeEnv(), textField, el.value)
    return
  }
  const boolField = el.dataset.logrotateBool as 'enable' | 'compress' | 'compressDelay' | undefined
  if (boolField) {
    editorContent.value = setLogRotateField(currentEdgeEnv(), boolField, el.checked)
  }
}
function onAddLogRotateLog() {
  const existing = new Set((structure.value?.logRotate?.logs ?? []).map((x) => x.path))
  let path = 'logs/app.log'
  let n = 2
  while (existing.has(path)) {
    path = `logs/app-${n}.log`
    n += 1
  }
  editorContent.value = addLogRotateLog(currentEdgeEnv(), path, '1d', '30')
}
function onLogRotateLogFieldChange(e: Event) {
  const el = e.target as HTMLInputElement
  const path = el.dataset.path || ''
  const field = el.dataset.logrotateLogField as
    'interval' | 'rotate' | 'enable' | 'compress' | 'compressDelay' | undefined
  if (!path || !field) return
  const boolField = field === 'enable' || field === 'compress' || field === 'compressDelay'
  const value = boolField ? (el.checked ? 'true' : 'false') : el.value
  editorContent.value = setLogRotateLogField(currentEdgeEnv(), path, field, value)
}
function onRenameLogRotateLog(e: Event) {
  const el = e.target as HTMLInputElement
  const oldPath = el.dataset.path || ''
  const newPath = el.value.trim()
  if (!newPath || newPath === oldPath) {
    el.value = oldPath
    return
  }
  const next = renameLogRotateLog(currentEdgeEnv(), oldPath, newPath)
  if (next === currentEdgeEnv()) {
    message.warning('日志路径已存在或无效，已恢复原路径')
    el.value = oldPath
    return
  }
  editorContent.value = next
}
function onRemoveLogRotateLog(path: string) {
  editorContent.value = removeLogRotateLog(currentEdgeEnv(), path)
}
function onTrustedAddrChange(e: Event) {
  const el = e.target as HTMLInputElement
  const index = Number(el.dataset.index)
  if (Number.isNaN(index)) return
  editorContent.value = setTrustedAddr(currentEdgeEnv(), index, el.value)
}
function onAddTrustedAddr() {
  const existing = new Set(structure.value?.trustedAddrs ?? [])
  const candidates = ['127.0.0.1/32', '10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16']
  const addr = candidates.find((c) => !existing.has(c)) ?? '127.0.0.1/32'
  editorContent.value = addTrustedAddr(currentEdgeEnv(), addr)
}
function onRemoveTrustedAddr(index: number) {
  editorContent.value = removeTrustedAddr(currentEdgeEnv(), index)
}

// ── deploy.http.custom.include ──
const HTTP_CUSTOM_INCLUDE_PATH = ['deploy', 'http', 'custom', 'include']
function onCustomIncludeChange(e: Event) {
  const el = e.target as HTMLInputElement
  const index = Number(el.dataset.index)
  if (Number.isNaN(index)) return
  editorContent.value = setStringListItem(currentEdgeEnv(), HTTP_CUSTOM_INCLUDE_PATH, index, el.value)
}
function onAddCustomInclude() {
  const existing = new Set(structure.value?.httpCustomInclude ?? [])
  let file = 'site/custom.conf'
  let n = 2
  while (existing.has(file)) {
    file = `site/custom-${n}.conf`
    n += 1
  }
  editorContent.value = addStringListItem(currentEdgeEnv(), HTTP_CUSTOM_INCLUDE_PATH, file)
}
function onRemoveCustomInclude(index: number) {
  editorContent.value = removeStringListItem(currentEdgeEnv(), HTTP_CUSTOM_INCLUDE_PATH, index)
}
async function onLocateSection(section: SectionKey) {
  const target: SectionKey = section === 'admin' ? 'http' : section
  if (activeTab.value !== 'form' || !structure.value) {
    activeTab.value = 'form'
    await nextTick()
  }
  if (isSectionCollapsed(target)) {
    collapsedSections.value = { ...collapsedSections.value, [target]: false }
  }
  highlightSection.value = target
  if (highlightTimer) clearTimeout(highlightTimer)
  highlightTimer = setTimeout(() => {
    highlightSection.value = null
    highlightTimer = null
  }, 1600)
  const el = document.querySelector(`.ee-section[data-section="${target}"]`) as HTMLElement | null
  el?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
}
async function onLocateExpertGroup(groupId: string) {
  if (activeTab.value !== 'form' || !structure.value) {
    activeTab.value = 'form'
    await nextTick()
  }
  if (groupId === 'modules') {
    const el = document.querySelector('[data-test="expert-module-toggles"]') as HTMLElement | null
    el?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
    return
  }
  await expertFormRef.value?.locateGroup?.(groupId)
}
function onShowDiffFromInspector() {
  if (!editorContent.value.trim()) {
    showAlert('提示', '编辑器内容为空，请先读取节点配置或输入内容')
    return
  }
  computeDiff()
  retryPrefillIds.value = null
  publishDiffVisible.value = true
}
function onNodeCardClick(n: any) {
  void applyNodeChange(Number(n.id))
}

/** 当前选中节点的落盘路径（工具条右端只读提示） */
const selectedNodePath = computed<string>(() => {
  if (!selectedNodeId.value) return ''
  const node = nodes.value.find((n: any) => String(n.id) === String(selectedNodeId.value))
  return node?.edge_path || ''
})

/** 离开守卫：发布中直接拦（提示等待）；dirty 走确认 */
async function confirmLeaveIfDirty(): Promise<boolean> {
  if (publishing.value) {
    showAlert('发布进行中', '发布尚未完成，离开将中断发布（剩余节点将被跳过），请等待发布完成后操作。')
    return false
  }
  if (isDirty.value) {
    return await showConfirm({
      title: '确认离开',
      content: '当前编辑内容尚未发布，确定要离开吗？',
      okText: '确认离开',
    })
  }
  return true
}

function handleBeforeUnload(e: BeforeUnloadEvent) {
  if (isDirty.value || publishing.value) {
    e.preventDefault()
    e.returnValue = ''
  }
}

onBeforeRouteLeave((_to, _from) => confirmLeaveIfDirty())
onUnmounted(() => {
  installStream.cancel()
  readAbort?.abort()
  if (highlightTimer) clearTimeout(highlightTimer)
  window.removeEventListener('beforeunload', handleBeforeUnload)
})

const noActiveNodes = computed(() => {
  if (!activeClusterId.value) return false
  return nodes.value.length === 0
})

onMounted(async () => {
  window.addEventListener('beforeunload', handleBeforeUnload)
  await loadClusters()
  const clusterId = route.query.cluster_id
  if (clusterId) {
    activeClusterId.value = Number(clusterId)
    await onClusterChange()
  }
})

async function loadClusters() {
  try {
    clusters.value = await fetchAllApiPages('/clusters', {}, { label: '集群清单' })
  } catch (e: any) {
    message.error('加载集群列表失败: ' + (e.response?.data?.detail || e.message))
  }
}

async function loadNodes() {
  if (!activeClusterId.value) return
  try {
    allNodes.value = await fetchAllClusterNodes(activeClusterId.value)
    nodes.value = allNodes.value
  } catch {
    nodes.value = []
    allNodes.value = []
  }
}

async function onClusterChange() {
  editorContent.value = ''
  errorMsg.value = ''
  selectedNodeId.value = ''
  contentSource.value = null
  nodeReadTimes.value = {}
  activeTab.value = 'form'
  highlightSection.value = null
  const cluster = clusters.value.find((c) => c.id === Number(activeClusterId.value))
  selectedClusterName.value = cluster?.display_name || cluster?.name || String(activeClusterId.value)
  await loadNodes()
  if (nodes.value.length > 0) {
    selectedNodeId.value = nodes.value[0].id
  }
  router.replace({ query: { ...route.query, cluster_id: String(activeClusterId.value) } })
}

/** 受控切换节点：同款确认守卫（onNodeChange 仅剩确认后清空职责） */
function onNodeSelectChange(e: Event) {
  const raw = (e.target as HTMLSelectElement).value
  void applyNodeChange(raw === '' ? '' : Number(raw))
}

async function applyNodeChange(newId: number | '') {
  const cur = selectedNodeId.value
  const next = newId === '' ? '' : Number(newId)
  if (next === (cur === '' ? '' : Number(cur))) return
  if (isDirty.value) {
    const ok = await showConfirm({
      title: '确认切换节点',
      content: '当前编辑内容尚未发布，切换节点将丢弃编辑内容，是否继续？',
      okText: '确认切换',
    })
    if (!ok) return
  }
  selectedNodeId.value = newId
  editorContent.value = ''
  errorMsg.value = ''
  contentSource.value = null
  activeTab.value = 'form'
}

// ── Read template ──

async function startReadTemplate() {
  if (!activeClusterId.value || !selectedNodeId.value) return
  const targetNode = nodes.value.find((n) => n.id === Number(selectedNodeId.value))
  if (!targetNode || targetNode.status !== 1) {
    message.warning('当前节点离线，无法读取实时配置')
    return
  }

  // Confirm discard if editor has content
  if (editorContent.value) {
    const ok = await showConfirm({
      title: '确认读取',
      content: '当前编辑内容将被丢弃，确定要读取吗？',
      okText: '确认读取',
    })
    if (!ok) return
  }

  readModalVisible.value = true
  readStreaming.value = true
  readLogs.value = []
  readError.value = ''
  const target = nodes.value.find((n) => n.id === Number(selectedNodeId.value))
  readNode.value = { ip: target?.ip || String(selectedNodeId.value), status: 'reading' }

  readAbort = edgeEnvApi.readEdgeEnvStream(
    Number(activeClusterId.value),
    Number(selectedNodeId.value),
    (data) => {
      if (data.line) readLogs.value.push(data.line)
      if (data.type === 'content') {
        editorContent.value = data.content || ''
        savedContent.value = data.content || ''
        contentSource.value = {
          label: readNode.value?.ip || String(selectedNodeId.value),
          at: new Date().toISOString(),
        }
        nodeReadTimes.value[String(selectedNodeId.value)] = formatClock(new Date())
        activeTab.value = 'form'
        if (readNode.value) {
          if (data.route) readNode.value.route = data.route
          readNode.value.status = 'success'
        }
        readStreaming.value = false
        const via = routeLabel(data.route, data)
        message.success(`已载入 ${readNode.value?.ip ?? ''} 的当前配置${via ? `（${via}）` : ''}`)
        closeReadModal()
      }
      if (data.type === 'error') {
        readError.value = data.message || '读取失败'
        if (readNode.value) readNode.value.status = 'failed'
        readStreaming.value = false
      }
    },
    (err) => {
      readError.value = err
      if (readNode.value) readNode.value.status = 'failed'
      readStreaming.value = false
    },
  )
}

function closeReadModal() {
  readModalVisible.value = false
  readStreaming.value = false
  readNode.value = null
  readAbort?.abort()
  readAbort = null
}

// ── Publish ──

function computeDiff() {
  diffIdentical.value = editorContent.value === savedContent.value
  diffView.value = renderUnifiedDiff(savedContent.value || '', editorContent.value, 3)
}

function onPublishClick() {
  if (!activeClusterId.value) return
  if (!allNodes.value.length) {
    showAlert('提示', '该集群下没有节点')
    return
  }

  // Empty content check
  if (!editorContent.value || !editorContent.value.trim()) {
    showAlert('提示', '编辑器内容为空，请先读取节点配置或输入内容')
    return
  }

  // Expert field catalog validation (edge-env-expert-mode)
  if (isExpert.value) {
    const expertErr = expertFormRef.value?.validateFields?.()
    if (expertErr) {
      showAlert('字段验证', expertErr)
      return
    }
  }

  // Field validation
  const err = validateEdgeEnvConfig(editorContent.value)
  if (err) {
    showAlert('字段验证', err)
    return
  }

  // Show diff comparison
  computeDiff()
  retryPrefillIds.value = null
  publishDiffVisible.value = true
}

function onShowNodeSelection() {
  publishDiffVisible.value = false
  openNodeSelection(retryPrefillIds.value ?? undefined)
}

function togglePublishNode(n: any) {
  if (n.status !== 1) return
  const idx = selectedPublishNodeIds.value.indexOf(n.id)
  if (idx === -1) selectedPublishNodeIds.value.push(n.id)
  else selectedPublishNodeIds.value.splice(idx, 1)
}

function selectAllPublishNodes() {
  selectedPublishNodeIds.value = onlineNodes.value.map((n: any) => n.id)
}

function clearAllPublishNodes() {
  selectedPublishNodeIds.value = []
}

/** 节点行尾的路径标注，如「（经中继）」；无 route 字段时返回空串（不渲染） */
function routeTag(nr: RelayRouteMeta): string {
  const label = routeLabel(nr.route, nr)
  return label ? `（${label}）` : ''
}

function readBadgeClass(status: ReadNodeState['status']): string {
  return status === 'success' ? 'badge-success' : status === 'failed' ? 'badge-danger' : 'badge-neutral'
}

function readStatusText(status: ReadNodeState['status']): string {
  return status === 'success' ? '成功' : status === 'failed' ? '失败' : '读取中...'
}

async function executePublish() {
  if (!activeClusterId.value) return
  if (selectedPublishNodeIds.value.length === 0) {
    zeroNodeTried.value = true
    return
  }
  publishNodeModalVisible.value = false
  publishProgressVisible.value = true
  nodeResults.value = []
  publishLogs.value = []
  publishResult.value = null

  const url = `/clusters/${activeClusterId.value}/edge-env/deploy`
  const body = { content: editorContent.value, node_ids: selectedPublishNodeIds.value }

  await installStream.start(url, body, {
    onLine(line) {
      publishLogs.value.push(line)
      try {
        const data = JSON.parse(line)
        if (data.type === 'node_start') {
          nodeResults.value.push({ ip: data.ip, status: 'deploying', logs: [], route: data.route })
        } else if (data.type === 'node_done') {
          const nr = nodeResults.value.find((n) => n.ip === data.ip)
          if (nr) {
            nr.status = data.status === 'success' ? 'success' : 'failed'
            if (data.route) nr.route = data.route
            if (data.warning) nr.warning = data.warning
          }
        } else if (data.type === 'complete') {
          publishResult.value = data
          const failedCount = deploySummary.value?.failed ?? 0
          if (!('version' in data)) {
            // 全部失败：后端不建版本（complete 不携带 version 键），基线保持不变（diff 继续如实反映未发布修改）
            message.error('发布失败，未产生新版本')
          } else {
            // 至少一个节点成功：节点已实际写入该内容，基线随之更新
            savedContent.value = editorContent.value
            if (failedCount > 0) {
              message.warning(`发布完成，${failedCount} 个节点失败，请查看失败原因`)
            } else {
              message.success('发布完成')
            }
          }
          installStream.forceComplete()
        }
      } catch {
        /* ansible log text */
      }
    },
    onProgress() {
      /* no-op */
    },
    onComplete(rc, _status) {
      // 兜底：仅在流异常结束时（未收到 complete 事件）设置状态。
      // rc==0 的中途节点事件不设 publishResult（整体成败由 complete 事件权威判定），
      // 避免中途节点成功误显"全部成功"。
      if (!publishResult.value && rc !== 0) {
        publishResult.value = { status: rc === 0 ? 'all_success' : 'all_failed' }
      }
    },
    onError(error) {
      nodeResults.value = [{ ip: '-', status: 'failed', error }]
      publishResult.value = { status: 'all_failed' }
      message.error('发布失败: ' + error)
    },
  })
}

/** 完成汇总条：重试失败节点（预填失败集，diff 按 dirty 分流） */
function retryFailedNodes() {
  const results = publishResult.value?.node_results || nodeResults.value
  const failedIps = (Array.isArray(results) ? results : [])
    .filter((r: any) => r.status === 'failed')
    .map((r: any) => r.ip)
  const prefill = allNodes.value.filter((n: any) => failedIps.includes(n.ip)).map((n: any) => n.id)
  retryPrefillIds.value = prefill
  publishProgressVisible.value = false
  if (isDirty.value) {
    computeDiff()
    publishDiffVisible.value = true
  } else {
    openNodeSelection(prefill)
  }
}

function closePublishProgress() {
  if (publishing.value) return
  publishProgressVisible.value = false
  nodeResults.value = []
  publishResult.value = null
  retryPrefillIds.value = null
}

// ── Version management ──

function showVersionManagement() {
  versionModalVisible.value = true
}

function onVersionLoadToEditor(data: { content: string; version: number }) {
  editorContent.value = data.content
  savedContent.value = data.content
  contentSource.value = { label: `版本 v${data.version}`, at: new Date().toISOString() }
}

/** 弹窗可访问性（modal-a11y-shell 批次 2）：Esc 只关最上层 + 焦点进/出 */
const readEl = ref<HTMLElement | null>(null)
useModalA11y(() => readModalVisible.value, closeReadModal, readEl)
const confirmEl = ref<HTMLElement | null>(null)
useModalA11y(() => confirmVisible.value, onConfirmCancel, confirmEl)
const alertEl = ref<HTMLElement | null>(null)
useModalA11y(
  () => alertVisible.value,
  () => {
    alertVisible.value = false
  },
  alertEl,
)
const diffEl = ref<HTMLElement | null>(null)
useModalA11y(
  () => publishDiffVisible.value,
  () => {
    publishDiffVisible.value = false
  },
  diffEl,
)
const pubNodeEl = ref<HTMLElement | null>(null)
useModalA11y(
  () => publishNodeModalVisible.value,
  () => {
    publishNodeModalVisible.value = false
  },
  pubNodeEl,
)
const pubProgressEl = ref<HTMLElement | null>(null)
useModalA11y(() => publishProgressVisible.value, closePublishProgress, pubProgressEl)
</script>

<style scoped>
.ee-editor-area {
  position: relative;
}
.ee-empty-card {
  border: 1px dashed var(--border);
  border-radius: 6px;
  padding: 48px 16px;
  text-align: center;
  color: var(--muted);
  font-size: 13px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.ee-empty-card-title {
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 4px;
}
.ee-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
}
.ee-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--border);
  overflow: hidden;
}
.ee-field-label {
  font-size: 12px;
  color: var(--muted);
  white-space: nowrap;
}
.ee-node-select {
  width: 220px;
}
.ee-path {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  color: var(--muted);
  white-space: nowrap;
}
.ee-path code {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--fg);
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 1px 6px;
  max-width: 210px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.ee-warn-bar {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 9px 16px;
  font-size: 12px;
  line-height: 1.55;
  color: #b45309;
  background: rgba(250, 173, 20, 0.1);
  border-bottom: 1px solid rgba(250, 173, 20, 0.3);
}
.ee-warn-bar :deep(svg) {
  flex-shrink: 0;
  margin-top: 1px;
}
.ee-filter-group {
  display: flex;
  align-items: center;
  gap: 6px;
}
.ee-label {
  font-size: 13px;
  color: var(--muted);
  white-space: nowrap;
}
.ee-select {
  width: 200px;
}
.ee-empty {
  text-align: center;
  padding: 60px 0;
}
.ee-empty-text {
  font-size: 14px;
  color: var(--muted);
}
.ee-empty-sub {
  margin-top: 8px;
  font-size: 13px;
  color: var(--muted);
  opacity: 0.85;
}
.ee-guide-line {
  margin-top: 4px;
}
.ee-guide-line:first-child {
  margin-top: 0;
}
.ee-status-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 9px 16px;
  font-size: 11.5px;
  color: var(--muted);
  background: var(--bg);
  border-top: 1px solid var(--border);
  border-radius: 0 0 var(--radius-lg) var(--radius-lg);
}
.ee-status-spacer {
  flex: 1 1 auto;
}
.ee-dirty-badge {
  display: inline-flex;
  align-items: center;
  height: 20px;
  padding: 0 9px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  color: #b45309;
  background: rgba(250, 173, 20, 0.16);
  border: 1px solid rgba(250, 173, 20, 0.35);
}
.ee-limit-chip {
  display: inline-flex;
  align-items: center;
  height: 20px;
  padding: 0 9px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  font-family: var(--font-mono);
  color: #b45309;
  background: rgba(250, 173, 20, 0.12);
  border: 1px solid rgba(250, 173, 20, 0.3);
  white-space: nowrap;
}
.ee-limit-chip.ok {
  color: #15803d;
  background: rgba(22, 163, 74, 0.1);
  border-color: rgba(22, 163, 74, 0.3);
}
.ee-editor-area {
  margin-top: 0;
}
.ee-diff {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 4px;
  padding: 8px;
  max-height: 400px;
  overflow: auto;
}
.ee-diff-summary {
  font-size: 12px;
  color: var(--muted);
  margin-right: 8px;
}
.ee-diff-row {
  display: flex;
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-all;
}
.ee-diff-no {
  width: 36px;
  flex-shrink: 0;
  text-align: right;
  padding-right: 8px;
  color: var(--muted);
  user-select: none;
}
.ee-diff-sign {
  width: 16px;
  flex-shrink: 0;
  user-select: none;
}
.ee-diff-text {
  flex: 1;
}
.ee-diff-add {
  background: rgba(82, 196, 26, 0.12);
}
.ee-diff-add .ee-diff-sign {
  color: #389e0d;
}
.ee-diff-del {
  background: rgba(255, 77, 79, 0.1);
}
.ee-diff-del .ee-diff-sign {
  color: #cf1322;
}
.ee-diff-fold {
  color: var(--muted);
  text-align: center;
  background: var(--bg);
  font-size: 12px;
  padding: 2px 0;
}
.ee-diff-empty {
  text-align: center;
  padding: 20px;
  color: var(--muted);
}
.ee-deploying {
  text-align: center;
  padding: 40px 0;
  color: var(--muted);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}
.ee-spinner {
  width: 24px;
  height: 24px;
  border: 3px solid var(--border);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}
.ee-node-offline {
  color: var(--danger);
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
.ee-node-card {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 4px;
  padding: 12px;
  margin-bottom: 8px;
}
.ee-node-card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.ee-node-card-ip {
  font-family: var(--font-mono);
  font-weight: 600;
}
.ee-node-card-status {
  display: flex;
  align-items: center;
  gap: 8px;
}
.ee-node-route {
  font-size: 12px;
  color: var(--muted);
}
.ee-node-error {
  margin-top: 8px;
  font-size: 12px;
  color: var(--danger);
  font-family: var(--font-mono);
}
.ee-node-warning {
  margin-top: 4px;
  font-size: 12px;
  color: #d48806;
}
.ee-deploy-result {
  margin-top: 12px;
  padding: 8px;
  text-align: center;
  font-size: 14px;
}
.ee-log-area {
  margin-top: 12px;
  max-height: 300px;
  overflow-y: auto;
  background: #1a1a2e;
  border-radius: 4px;
  padding: 8px;
  font-family: var(--font-mono);
  font-size: 11px;
}
.ee-log-line {
  color: #a0d2ff;
  padding: 1px 0;
  white-space: pre-wrap;
  word-break: break-all;
}
.loading-state {
  text-align: center;
  padding: 60px 0;
  color: var(--muted);
}
.publish-node-list {
  max-height: 400px;
  overflow-y: auto;
}
.publish-node-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 4px;
  cursor: pointer;
  border-bottom: 1px solid var(--border);
}
.publish-node-item:hover {
  background: var(--bg);
}
.publish-node-item.disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.ee-consequence-hint {
  margin-top: 10px;
  font-size: 12px;
  color: var(--muted);
}
.publish-node-ip {
  font-family: var(--font-mono);
  flex: 1;
}

/* ── edge-env-workbench-redesign：三栏工作台（对齐 ab-hybrid 设计页） ── */
.ee-workbench {
  display: grid;
  grid-template-columns: 232px minmax(0, 1fr) 284px;
  grid-template-rows: minmax(0, 1fr) auto;
  min-height: 610px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  overflow: hidden;
}

/* 左侧节点栏 */
.ee-rail {
  min-width: 0;
  border-right: 1px solid var(--border);
  background: oklch(98.5% 0.004 250);
  display: flex;
  flex-direction: column;
}
.ee-rail-head {
  padding: 11px 12px 10px;
  border-bottom: 1px solid var(--border);
}
.ee-rail-label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  font-size: 11.5px;
  color: var(--muted);
  margin-bottom: 5px;
}
.ee-rail-body {
  padding: 10px;
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
}
.ee-node-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.ee-rail .ee-node-card {
  display: block;
  width: 100%;
  text-align: left;
  position: relative;
  margin: 0;
  padding: 8px 9px 8px 10px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  color: var(--fg);
  font: inherit;
  transition:
    border-color 0.15s,
    box-shadow 0.15s;
}
.ee-node-select {
  display: block;
  width: 100%;
  padding: 0;
  border: 0;
  border-radius: 3px;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}
.ee-node-select:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
.ee-node-read {
  width: 100%;
  justify-content: center;
  gap: 4px;
  margin-top: 7px;
  height: 26px;
  padding: 0 8px;
  font-size: 11px;
}
.ee-rail .ee-node-card:hover {
  border-color: oklch(56% 0.16 210 / 45%);
}
.ee-rail .ee-node-card.active {
  border-color: var(--accent);
  box-shadow: 0 0 0 2px var(--accent-bg);
  background: oklch(56% 0.16 210 / 4%);
}
.ee-rail .ee-node-card.active::before {
  content: '';
  position: absolute;
  left: -4px;
  top: 9px;
  bottom: 9px;
  width: 3px;
  border-radius: 2px;
  background: var(--accent);
}
.ee-rail .ee-node-card.offline {
  opacity: 0.72;
}
.ee-node-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 5px;
}
.ee-node-ip {
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.ee-node-sub {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 10.5px;
  color: var(--muted);
  margin-top: 5px;
}
.ee-node-path {
  display: block;
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--muted);
  margin-top: 4px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.ee-rail-empty {
  font-size: 11.5px;
  color: var(--muted);
  padding: 8px 0;
}
.ee-rail-foot {
  padding: 9px 12px;
  border-top: 1px solid var(--border);
  font-size: 10.5px;
  color: var(--muted);
  line-height: 1.55;
}
.ee-rail-foot code {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--fg);
}

/* 胶囊 / 状态点 */
.ee-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 18px;
  padding: 0 6px;
  border-radius: 999px;
  font-size: 10px;
  font-weight: 500;
  line-height: 1;
  white-space: nowrap;
  border: 1px solid transparent;
}
.ee-pill.ok {
  color: var(--success);
  background: oklch(55% 0.15 145 / 10%);
  border-color: oklch(55% 0.15 145 / 25%);
}
.ee-pill.warn {
  color: var(--warning);
  background: oklch(65% 0.15 85 / 12%);
  border-color: oklch(65% 0.15 85 / 30%);
}
.ee-pill.muted {
  color: var(--muted);
  background: oklch(50% 0.018 240 / 7%);
  border-color: var(--border);
}
.ee-pill.accent {
  color: var(--accent);
  background: var(--accent-bg);
  border-color: oklch(56% 0.16 210 / 25%);
}
.ee-dot {
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  flex-shrink: 0;
}
.ee-dot.ok {
  background: var(--success);
}
.ee-dot.warn {
  background: var(--warning);
}
.ee-dot.idle {
  background: var(--muted);
  opacity: 0.45;
}

/* 中间编辑区 */
.ee-center {
  min-width: 0;
  display: flex;
  flex-direction: column;
  background: var(--surface);
}
/* 桌面三栏：中间栏不参与网格行高 intrinsic 计算，高度由节点栏/检查器决定，
   内容超过可用高度时才在栏内滚动（避免写死 max-height 留空白/假滚动条） */
@media (min-width: 1121px) {
  .ee-center {
    contain: size;
  }
}
.ee-tabs {
  display: flex;
  align-items: stretch;
  min-height: 40px;
  border-bottom: 1px solid var(--border);
  background: oklch(98.5% 0.004 250);
  flex-shrink: 0;
}
.ee-tab {
  position: relative;
  height: 40px;
  padding: 0 14px;
  border: none;
  background: transparent;
  color: var(--muted);
  font-size: 12.5px;
  font-family: var(--font-body);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
}
.ee-tab:hover {
  color: var(--fg);
}
.ee-tab.active {
  color: var(--accent);
  font-weight: 600;
  background: var(--surface);
  border-right: 1px solid var(--border);
}
.ee-tab.active::after {
  content: '';
  position: absolute;
  left: 10px;
  right: 10px;
  bottom: -1px;
  height: 2px;
  background: var(--accent);
  border-radius: 2px 2px 0 0;
}
.ee-tab-badge {
  display: inline-flex;
  align-items: center;
  height: 16px;
  padding: 0 5px;
  border-radius: 999px;
  background: var(--accent-bg);
  color: var(--accent);
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 600;
}
.ee-tabs-meta {
  margin-left: auto;
  padding-right: 12px;
  align-self: center;
  font-size: 11px;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.ee-tabs-meta b {
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 500;
  color: var(--fg);
}

.ee-warn-bar {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 8px 13px;
  font-size: 11.5px;
  line-height: 1.5;
  color: oklch(42% 0.11 75);
  background: oklch(65% 0.15 85 / 12%);
  border-bottom: 1px solid oklch(65% 0.15 85 / 30%);
  flex-shrink: 0;
}
.ee-warn-bar :deep(svg) {
  flex-shrink: 0;
  margin-top: 2px;
}
.ee-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: none;
  background: transparent;
  padding: 0;
  margin-left: 4px;
  color: var(--accent);
  font-size: 11.5px;
  cursor: pointer;
  text-decoration: none;
  font-family: var(--font-body);
}
.ee-link:hover {
  text-decoration: underline;
}

.ee-workspace {
  flex: 1 1 auto;
  min-height: 0;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.ee-empty-pad {
  padding: 60px 0;
}
.ee-empty-card {
  margin: 12px 14px;
  min-height: 500px;
  justify-content: center;
  padding: 48px 16px;
  border: 1px dashed var(--border);
  border-radius: var(--radius-md);
  background: var(--surface);
  text-align: center;
  color: var(--muted);
  font-size: 13px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.ee-empty-card-title {
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 4px;
  color: var(--fg);
}
.ee-guide-line {
  margin-top: 4px;
}
.ee-guide-line:first-child {
  margin-top: 0;
}

/* 结构化配置表单 */
.ee-form {
  flex: 1 1 auto;
  min-height: 0;
  padding: 0 14px 8px;
  overflow-y: auto;
}
.ee-section {
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface);
  overflow: hidden;
  transition: background 0.2s;
}
.ee-section:first-child {
  margin-top: 0;
}
.ee-section + .ee-section {
  margin-top: 10px;
}
.ee-section-flash {
  box-shadow: none;
  animation: eeSectionFlash 1.2s ease;
}
@keyframes eeSectionFlash {
  0% {
    background: oklch(65% 0.15 85 / 16%);
  }
  100% {
    background: transparent;
  }
}
.ee-section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  padding: 7px 12px 8px;
  background: var(--bg);
  border-bottom: 1px solid var(--border);
  cursor: pointer;
  user-select: none;
}
.ee-section-head:hover h3 {
  color: var(--accent);
}
.ee-chev {
  display: inline-block;
  width: 14px;
  margin-left: -3px;
  font-size: 11px;
  color: var(--muted);
  transition: transform 0.15s ease;
}
.ee-section.collapsed .ee-chev {
  transform: rotate(-90deg);
}
.ee-section-body {
  padding: 10px 12px 12px;
}
.ee-section.collapsed .ee-section-body {
  display: none;
}
.ee-sections-toggle {
  align-self: center;
  margin-left: 10px;
  margin-right: 12px;
  flex-shrink: 0;
}
.ee-section-head h3 {
  font-size: 13px;
  font-weight: 600;
  color: var(--fg);
  line-height: 1.4;
}
.ee-section-head h3 code {
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--muted);
  font-weight: 400;
  border: 1px solid var(--border);
  background: var(--bg);
  padding: 0 4px;
  border-radius: 3px;
  margin-left: 4px;
}
.ee-section-head p {
  font-size: 11px;
  color: var(--muted);
  margin-top: 1px;
}
.ee-section-meta {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--muted);
  white-space: nowrap;
}
.ee-subhead {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 14px 0 3px;
  font-size: 11.5px;
  font-weight: 500;
  color: var(--fg);
}
.ee-section-body > .ee-subhead:not(:first-child) {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--border);
}
.ee-subhead-spaced {
  margin-top: 14px;
}
.ee-subhead code {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--muted);
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 3px;
  padding: 0 4px;
  font-weight: 400;
}

.ee-listen-list {
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  overflow: hidden;
  background: var(--surface);
}
.ee-listen-row {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 32px;
  margin: 0;
  padding: 2px 8px 2px 10px;
  border-bottom: 1px solid var(--border);
}
.ee-listen-row:last-child {
  border-bottom: none;
}
.ee-listen-row:focus-within {
  background: oklch(56% 0.16 210 / 3%);
}
.ee-row-no {
  width: 14px;
  text-align: right;
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--muted);
  flex-shrink: 0;
}
.ee-input {
  height: 26px;
  padding: 0 7px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  color: var(--fg);
  font-family: var(--font-mono);
  font-size: 11.5px;
  outline: none;
  min-width: 0;
}
.ee-input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 2px var(--accent-bg);
}
.ee-addr-input {
  width: 172px;
  flex-shrink: 0;
}
.ee-row-spacer {
  flex: 1 1 auto;
}
.ee-proto-badge {
  display: inline-flex;
  align-items: center;
  height: 18px;
  padding: 0 6px;
  border-radius: 4px;
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--muted);
  background: var(--bg);
  border: 1px solid var(--border);
  white-space: nowrap;
}
.ee-proto-badge.https {
  color: oklch(48% 0.13 145);
  background: oklch(55% 0.15 145 / 8%);
  border-color: oklch(55% 0.15 145 / 22%);
}
.ee-proto-badge.udp {
  color: oklch(50% 0.12 75);
  background: oklch(65% 0.15 85 / 10%);
  border-color: oklch(65% 0.15 85 / 25%);
}
.ee-toggle {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  color: var(--muted);
  white-space: nowrap;
  cursor: pointer;
}
.ee-toggle.on {
  color: var(--accent);
  font-weight: 600;
}
.ee-switch {
  appearance: none;
  -webkit-appearance: none;
  position: relative;
  width: 30px;
  height: 17px;
  margin: 0;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--bg);
  cursor: pointer;
  flex-shrink: 0;
  transition:
    background 0.15s,
    border-color 0.15s;
  vertical-align: middle;
}
.ee-switch::after {
  content: '';
  position: absolute;
  top: 1px;
  left: 1px;
  width: 13px;
  height: 13px;
  border-radius: 50%;
  background: var(--surface);
  box-shadow: 0 1px 2px oklch(0% 0 0 / 18%);
  transition: transform 0.15s;
}
.ee-switch:checked {
  background: var(--accent);
  border-color: var(--accent);
}
.ee-switch:checked::after {
  transform: translateX(13px);
}
.ee-icon-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  flex-shrink: 0;
  padding: 0;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--muted);
  cursor: pointer;
}
.ee-icon-btn:hover {
  background: var(--bg);
  color: var(--fg);
}
.ee-icon-btn.danger:hover {
  color: var(--danger);
  background: var(--danger-bg, oklch(55% 0.18 28 / 10%));
}
.ee-icon-btn:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}
.ee-add-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 23px;
  padding: 0 8px;
  margin-top: 6px;
  border: 1px dashed oklch(56% 0.16 210 / 45%);
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--accent);
  font-size: 11.5px;
  cursor: pointer;
  font-family: var(--font-body);
}
.ee-add-btn:hover {
  background: var(--accent-bg);
  border-style: solid;
}
.ee-listen-empty {
  padding: 8px 10px;
}

.ee-limit-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-top: 12px;
  padding: 6px 9px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: oklch(98.5% 0.004 250);
}
.ee-limit-row label {
  font-size: 11.5px;
  font-weight: 500;
  color: var(--fg);
}
.ee-limit-row label code {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--muted);
  font-weight: 400;
  border: 1px solid var(--border);
  background: var(--bg);
  border-radius: 3px;
  padding: 0 3px;
}
.ee-limit-row .hint {
  font-size: 10.5px;
  color: var(--muted);
  margin-top: 2px;
  line-height: 1.45;
}
.ee-limit-control {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}
.ee-limit-input {
  width: 64px;
  text-align: right;
}
.ee-field-hint {
  font-size: 11px;
  color: var(--muted);
}

/* 插件开关双列 */
.ee-plugin-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  margin-top: 0;
}
.ee-plugin-group {
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface);
  overflow: hidden;
}
.ee-plugin-title {
  padding: 4px 8px;
  font-size: 10.5px;
  color: var(--muted);
  background: var(--bg);
  border-bottom: 1px solid var(--border);
}
.ee-plugin-title code {
  font-family: var(--font-mono);
  font-size: 10px;
}
.ee-plugin-row {
  display: flex;
  align-items: center;
  gap: 5px;
  min-height: 32px;
  padding: 2px 8px;
}
.ee-plugin-row + .ee-plugin-row {
  border-top: 1px dashed oklch(88% 0.008 240 / 70%);
}
.ee-plugin-name-input {
  flex: 1 1 120px;
  min-width: 80px;
  max-width: 240px;
}
.ee-plugin-desc {
  font-size: 10px;
  color: var(--muted);
  margin-left: auto;
  white-space: nowrap;
  flex-shrink: 0;
}
.ee-plugin-row .ee-switch {
  flex-shrink: 0;
}
.ee-plugin-row .ee-pill {
  flex-shrink: 0;
}
.ee-plugin-row .ee-icon-btn {
  flex-shrink: 0;
}
.ee-plugin-row-advanced {
  flex-wrap: wrap;
  row-gap: 2px;
}
.ee-plugin-row-advanced .ee-plugin-name-input {
  max-width: none;
}
.ee-plugin-advanced-meta {
  flex: 1 1 100%;
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  order: 4;
  padding-bottom: 2px;
}
.ee-plugin-row-advanced .ee-row-no {
  order: 1;
}
.ee-plugin-row-advanced .ee-plugin-name-input {
  order: 2;
}
.ee-plugin-row-advanced .ee-remove-plugin {
  order: 3;
}
.ee-plugin-advanced-meta .ee-plugin-advanced {
  display: inline-block;
  max-width: 170px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.ee-plugin-advanced-meta .ee-plugin-desc {
  margin-left: 0;
}
.ee-plugin-empty {
  padding: 8px;
}
.ee-plugin-pending-row {
  flex-wrap: wrap;
  background: oklch(65% 0.15 85 / 6%);
}
.ee-plugin-pending-error {
  flex: 1 1 100%;
  font-size: 10px;
  color: var(--danger);
  line-height: 1.4;
}

/* YAML 原文 */
.ee-yaml {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.ee-yaml-note {
  padding: 6px 12px;
  border-top: 1px solid var(--border);
  font-size: 10.5px;
  color: var(--muted);
  background: oklch(98.5% 0.004 250);
}
.ee-yaml :deep(.monaco-container) {
  border: none;
  border-radius: 0;
}

.ee-struct-fallback {
  margin: 12px 14px;
  border: 1px dashed var(--border);
  border-radius: var(--radius-md);
  padding: 20px;
  text-align: center;
  color: var(--muted);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}
.ee-struct-fallback-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--fg);
}
.ee-struct-fallback-desc {
  font-size: 12px;
  max-width: 420px;
}

/* 右侧检查器 */
.ee-inspector {
  min-width: 0;
  border-left: 1px solid var(--border);
  background: oklch(98.5% 0.004 250);
  padding: 11px 12px 12px;
  display: flex;
  flex-direction: column;
  gap: 9px;
  overflow-y: auto;
}
.ee-inspector-title {
  font-size: 11px;
  font-weight: 600;
  color: var(--muted);
  letter-spacing: 0.02em;
  padding: 0 1px;
  margin-bottom: -3px;
}
.ee-insp-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  overflow: hidden;
}
.ee-insp-head {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 7px 10px;
  background: oklch(98.5% 0.004 250);
  border-bottom: 1px solid var(--border);
  font-size: 12px;
  font-weight: 600;
  color: var(--fg);
}
.ee-insp-head .ee-pill {
  margin-left: auto;
}
.ee-check {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  padding: 5px 10px;
  font-size: 11px;
  line-height: 1.45;
  color: var(--muted);
  border-bottom: 1px dashed oklch(88% 0.008 240 / 70%);
}
.ee-check:last-child {
  border-bottom: none;
}
.ee-check-ico {
  width: 13px;
  height: 13px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 1px;
  font-size: 10px;
  font-weight: 700;
  background: oklch(50% 0.018 240 / 10%);
  color: var(--muted);
}
.ee-check.ok .ee-check-ico {
  color: var(--success);
  background: oklch(55% 0.15 145 / 12%);
}
.ee-check.warn {
  color: oklch(48% 0.11 75);
}
.ee-check.warn .ee-check-ico {
  color: oklch(48% 0.11 75);
  background: oklch(65% 0.15 85 / 18%);
}
.ee-check small {
  display: block;
  color: var(--muted);
  font-size: 10px;
  margin-top: 1px;
}
.ee-check b {
  font-family: var(--font-mono);
  font-weight: 600;
}

.ee-struct-list {
  display: flex;
  flex-direction: column;
}
.ee-sum-item {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 0 5px;
  width: 100%;
  text-align: left;
  border: none;
  border-bottom: 1px dashed oklch(88% 0.008 240 / 70%);
  border-radius: 0;
  background: transparent;
  padding: 5px 10px;
  cursor: pointer;
  font-family: var(--font-body);
  color: var(--fg);
}
.ee-sum-item:last-child {
  border-bottom: none;
}
.ee-sum-item:hover {
  background: var(--accent-bg);
}
.ee-sum-name {
  font-size: 11px;
  font-weight: 500;
}
.ee-sum-item b {
  margin-left: auto;
  color: var(--accent);
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 600;
}
.ee-sum-item small {
  flex: 1 1 100%;
  color: var(--muted);
  font-size: 10px;
  line-height: 1.45;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ee-change-body {
  padding: 7px 10px 8px;
  font-size: 11px;
  color: var(--muted);
  line-height: 1.55;
}
.ee-change-stats {
  font-family: var(--font-mono);
  font-weight: 600;
  margin-left: 3px;
}
.ee-change-base {
  color: var(--fg);
  font-weight: 500;
}
.ee-diff-added {
  color: var(--success);
}
.ee-diff-removed {
  color: var(--danger);
}
.ee-diff-insp-btn {
  width: 100%;
  justify-content: center;
  margin-top: 7px;
  font-size: 11.5px;
}

.ee-file-info {
  padding-bottom: 4px;
}
.ee-fileinfo {
  padding: 2px 10px 8px;
  display: grid;
  grid-template-columns: 64px 1fr;
  row-gap: 4px;
  column-gap: 5px;
  font-size: 10.5px;
}
.ee-fileinfo dt {
  color: var(--muted);
}
.ee-fileinfo dd {
  color: var(--fg);
  font-family: var(--font-mono);
  font-size: 10px;
  margin: 0;
  overflow-wrap: anywhere;
}

.ee-workbench .ee-status-bar {
  grid-column: 1 / -1;
  border-radius: 0;
  border-top: 1px solid var(--border);
}

@media (max-width: 1280px) {
  .ee-workbench {
    grid-template-columns: 208px minmax(0, 1fr) 254px;
  }
}
@media (max-width: 1120px) {
  .ee-workbench {
    grid-template-columns: 1fr;
    grid-template-rows: auto;
  }
  .ee-rail {
    border-right: none;
    border-bottom: 1px solid var(--border);
  }
  .ee-inspector {
    border-left: none;
    border-top: 1px solid var(--border);
  }
  .ee-plugin-grid {
    grid-template-columns: 1fr;
  }
  .ee-workbench .ee-status-bar {
    grid-column: 1;
  }
}

/* 日志轮转与受信地址 */
.ee-kv-grid {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  margin-top: 0;
}
.ee-kv-field {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  color: var(--muted);
  white-space: nowrap;
}
.ee-kv-field code,
.ee-mini-label {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--muted);
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 3px;
  padding: 0 4px;
  font-weight: 400;
}
.ee-kv-field .ee-input {
  width: 68px;
}
.ee-brief-input {
  width: 56px;
  text-align: center;
}
.ee-log-path-input {
  width: 200px;
  flex-shrink: 0;
}
.ee-trusted-input {
  width: 200px;
  flex-shrink: 0;
}
.ee-custom-include-input {
  width: 260px;
  flex: 1 1 260px;
  min-width: 0;
}
.ee-inline-empty {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 8px 10px;
  border: 1px dashed var(--border);
  border-radius: var(--radius-md);
  background: var(--bg);
}
.ee-inline-empty .ee-add-btn {
  margin-top: 0;
}
</style>
